"""Boosty author unsubscribe-reasons CSV. No network, no raw email retention."""
from __future__ import annotations
import csv, ctypes, hashlib, hmac, io, json, os, re, secrets, time
from pathlib import Path
from urllib.parse import quote
from core import now
from boosty_report import display_text, MAX_ROWS, MAX_CHANNELS, MAX_RECEIPTS, MAX_EVENTS
from obs_dock import DockError, checked_path, read_checked

HEADER=('index','name','email','price','total','start_date','end_date','reason','level_name')
FIELDS={'name','email','start_date','end_date','reason','level_name'}
MAX_BYTES=2*1024*1024; WATCH_SECONDS=15; STABLE_SECONDS=3; MAX_WATCH_FILES=128
SCHEMA='''CREATE TABLE IF NOT EXISTS boosty_unsub_key(id INTEGER PRIMARY KEY CHECK(id=1), secret BLOB NOT NULL);
CREATE TABLE IF NOT EXISTS boosty_unsub_receipts(source TEXT NOT NULL,digest TEXT NOT NULL,rows INTEGER NOT NULL,PRIMARY KEY(source,digest));
CREATE TABLE IF NOT EXISTS boosty_unsub_latest(source TEXT PRIMARY KEY, digest TEXT NOT NULL, imported TEXT NOT NULL, row_count INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS boosty_unsub_events(source TEXT NOT NULL,event_key TEXT NOT NULL,name TEXT NOT NULL,start_date TEXT NOT NULL,end_date TEXT NOT NULL,reason TEXT NOT NULL,level_name TEXT NOT NULL,imported TEXT NOT NULL,PRIMARY KEY(source,event_key));'''
EMAIL=re.compile(r'[^\s@<>]+@[^\s@<>]+')
SAFE_FILE=re.compile(r'stat-unsubscribe_reasons(?:[ _().-][A-Za-z0-9 _().-]{0,80})?\.csv',re.I)

def valid_slug(v):
    if not isinstance(v,str) or not re.fullmatch(r'[A-Za-z0-9_-][A-Za-z0-9_.-]{0,63}',v) or '..' in v or v.endswith('.'):raise ValueError('invalid channel slug')
    return v

def channel_key(slug):return 'channel:'+valid_slug(slug)
def statistics_url(slug):return 'https://boosty.to/'+quote(valid_slug(slug),safe='')+'/blog/statistics'
def report_url(slug):return statistics_url(slug)+'/unsubscribes/export?dataType=unsubscribe_reasons'

def clean_literal(v,limit,*,name=False,date=False):
    if not isinstance(v,str) or len(v)>limit:raise ValueError('invalid unsubscribe report field')
    v=v.strip()
    if re.search(r'[\x00-\x1f\x7f]',v):raise ValueError('invalid report text')
    # Never retain private contacts even if mis-entered in a display field.
    if name and (EMAIL.search(v) or '://' in v or re.fullmatch(r'\+?[\d\s().-]{7,}',v)):return ''
    v=EMAIL.sub('[redacted]',v)
    v=re.sub(r'https?://\S+','[redacted]',v,flags=re.I)
    if not date:v=re.sub(r'(?<!\w)\+?\d[\d ()-]{8,}\d(?!\w)','[redacted]',v)
    # Date values are intentionally literal; no timezone or precision is added.
    return v

def csv_rows(raw):
    if not isinstance(raw,bytes) or not raw or len(raw)>MAX_BYTES:raise ValueError('invalid CSV size')
    try:text=raw.decode('utf-8-sig','strict')
    except UnicodeError:text=raw.decode('cp1251','strict')
    if '\x00' in text:raise ValueError('invalid CSV encoding')
    for delimiter in (',',';','\t'):
        reader=csv.reader(io.StringIO(text,newline=''),delimiter=delimiter,strict=True)
        try:head=next(reader)
        except (StopIteration,csv.Error):continue
        if tuple(x.strip().casefold() for x in head)!=HEADER:continue
        out=[]
        for row in reader:
            if not row or not any(x.strip() for x in row):continue
            if len(row)!=len(HEADER) or len(out)>=MAX_ROWS or any(len(x)>4096 for x in row):raise ValueError('invalid unsubscribe report shape or size')
            record=dict(zip(HEADER,row));out.append({k:record[k] for k in FIELDS})
        return out # valid empty header, no fabricated events
    raise ValueError('not the supported unsubscribe-reasons report')

def normalize_rows(rows,key):
    if not isinstance(rows,list) or len(rows)>MAX_ROWS:raise ValueError('invalid report rows')
    result=[];occurrences={}
    for row in rows:
        if not isinstance(row,dict) or set(row)!=FIELDS:raise ValueError('unexpected unsubscribe fields')
        name=clean_literal(row['name'],180,name=True);email=row['email']
        if not isinstance(email,str) or len(email)>320:raise ValueError('invalid identity field')
        email=email.strip().casefold();identity=hmac.new(key,email.encode(),hashlib.sha256).hexdigest() if EMAIL.fullmatch(email) else ''
        values={k:clean_literal(row[k],80 if k.endswith('_date') else 250,date=k.endswith('_date')) for k in ('start_date','end_date','reason','level_name')}
        if not name and not identity and not any(values.values()):raise ValueError('empty unsubscribe row')
        # Index is export row position, never a stable person ID. The salted
        # email identity is only used inside a one-way event key, not stored
        # or displayed by itself. Without it, identical rows are indistinguishable.
        basis=[identity or name,values['start_date'],values['end_date'],values['reason'],values['level_name']]
        key_base=hashlib.sha256(json.dumps(basis,ensure_ascii=False,separators=(',',':')).encode()).hexdigest()
        occurrence=occurrences.get(key_base,0);occurrences[key_base]=occurrence+1
        event_key=key_base if identity else hashlib.sha256(f'{key_base}:{occurrence}'.encode()).hexdigest()
        result.append({'event_key':event_key,'name':name,**values})
    return result

def safe_source(value):return display_text(value,80,True)

class UnsubscribeReports:
    def __init__(self,history):
        self.history=history
        with history.db() as d:
            d.executescript(SCHEMA);d.execute('INSERT OR IGNORE INTO boosty_unsub_key VALUES(1,?)',(secrets.token_bytes(32),))
    def import_report(self,source,rows,*,update_duplicate=True):
        source=safe_source(source);ts=now()
        with self.history.db() as d:
            key=bytes(d.execute('SELECT secret FROM boosty_unsub_key WHERE id=1').fetchone()[0]);norm=normalize_rows(rows,key)
            digest=hashlib.sha256(json.dumps(sorted(x['event_key'] for x in norm),separators=(',',':')).encode()).hexdigest()
            duplicate=bool(d.execute('SELECT 1 FROM boosty_unsub_receipts WHERE source=? AND digest=?',(source,digest)).fetchone())
            if not d.execute('SELECT 1 FROM boosty_unsub_latest WHERE source=?',(source,)).fetchone() and d.execute('SELECT COUNT(*) FROM boosty_unsub_latest').fetchone()[0]>=MAX_CHANNELS:raise ValueError('unsubscribe source limit')
            added=0
            if not duplicate:
                if d.execute('SELECT COUNT(*) FROM boosty_unsub_receipts').fetchone()[0]>=MAX_RECEIPTS:raise ValueError('unsubscribe report limit')
                for r in norm:
                    cur=d.execute('INSERT OR IGNORE INTO boosty_unsub_events VALUES(?,?,?,?,?,?,?,?)',(source,r['event_key'],r['name'],r['start_date'],r['end_date'],r['reason'],r['level_name'],ts));added+=cur.rowcount
                if d.execute('SELECT COUNT(*) FROM boosty_unsub_events').fetchone()[0]>MAX_EVENTS:raise ValueError('unsubscribe history limit')
                d.execute('INSERT INTO boosty_unsub_receipts VALUES(?,?,?)',(source,digest,len(norm)))
            # Header-only is an explicit zero-row last import, never erase history.
            previous=d.execute('SELECT digest FROM boosty_unsub_latest WHERE source=?',(source,)).fetchone()
            if (not duplicate or update_duplicate) and (not previous or previous['digest']!=digest):d.execute('INSERT OR REPLACE INTO boosty_unsub_latest VALUES(?,?,?,?)',(source,digest,ts,len(norm)))
        return {'duplicate':duplicate,'source':source,'rows':len(norm),'added':added}
    def view(self,source,*,full=False):
        with self.history.db() as d:
            sources=[r['source'] for r in d.execute('SELECT source FROM boosty_unsub_latest ORDER BY imported DESC,source')]
            current=d.execute('SELECT imported,row_count FROM boosty_unsub_latest WHERE source=?',(source,)).fetchone() if source else None
            if not current:return {'sources':sources,'source':'','imported':None,'latest_count':None,'history_count':0,'rows':[],'reasons':[]}
            count=d.execute('SELECT COUNT(*) FROM boosty_unsub_events WHERE source=?',(source,)).fetchone()[0]
            rows=[dict(r) for r in d.execute('SELECT name,start_date,end_date,reason,level_name,imported FROM boosty_unsub_events WHERE source=? ORDER BY imported DESC,rowid DESC LIMIT ?',(source,MAX_EVENTS if full else 1000))]
            reasons=[dict(r) for r in d.execute('SELECT reason,COUNT(*) AS count FROM boosty_unsub_events WHERE source=? GROUP BY reason ORDER BY count DESC,reason LIMIT 200',(source,))]
            return {'sources':sources,'source':source,'imported':current['imported'],'latest_count':current['row_count'],'history_count':count,'rows':rows,'reasons':reasons}

class UnsubscribeWatch:
    """Poll only selected folder, exact filename family, stable signatures twice."""
    def __init__(self):self.folder=None;self.source=None;self.pending={};self.done={}
    def reset(self):self.folder=self.source=None;self.pending.clear();self.done.clear()
    @staticmethod
    def signature(path):
        path=checked_path(path);s=path.stat();return (s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
    def poll(self,folder,source,importer,*,clock=time.monotonic,since_ns=0):
        folder=checked_path(folder,regular=False);source=safe_source(source)
        if (folder,source)!=(self.folder,self.source):self.reset();self.folder=folder;self.source=source
        found=[];errors=0;added=0;imports=0;pending=0;matched=0
        with os.scandir(folder) as entries:
            for entry in entries:
                if not SAFE_FILE.fullmatch(entry.name):continue # never stat/read unrelated files
                matched+=1
                if matched>MAX_WATCH_FILES:raise ValueError('too many matching reports')
                try:
                    p=folder/entry.name;sig=self.signature(p)
                    if max(sig[3],sig[4])<since_ns:continue
                    if not 0<sig[2]<=MAX_BYTES:errors+=1;continue
                    found.append((sig[3],entry.name,p,sig))
                except (OSError,ValueError,RuntimeError,DockError):errors+=1
        seen={x[1] for x in found};self.pending={k:v for k,v in self.pending.items() if k in seen};self.done={k:v for k,v in self.done.items() if k in seen}
        for _,name,path,sig in sorted(found):
            if self.done.get(name)==sig:continue
            prior=self.pending.get(name)
            if not prior or prior[0]!=sig:self.pending[name]=(sig,clock());pending+=1;continue
            if clock()-prior[1]<STABLE_SECONDS:pending+=1;continue
            try:
                raw=read_checked(path,MAX_BYTES)
                if self.signature(path)!=sig:pending+=1;self.pending.pop(name,None);continue
                rows=csv_rows(raw);result=importer(source,rows)
                if result is None:return {'status':'paused','pending':0,'imports':0,'added':0,'errors':0,'checked':now()}
                imports+=1;added+=result['added'];self.done[name]=sig
            except (OSError,ValueError,RuntimeError,DockError,csv.Error):errors+=1;self.done[name]=sig
        return {'status':'error' if errors else 'waiting' if pending else 'ready','pending':pending,'imports':imports,'added':added,'errors':errors,'checked':now()}

def choose_folder():
    if os.name!='nt':raise ValueError('folder picker only on Windows; enter local path')
    from ctypes import wintypes as w
    shell=ctypes.WinDLL('shell32',use_last_error=True);ole=ctypes.WinDLL('ole32',use_last_error=True)
    class BrowseInfo(ctypes.Structure):_fields_=[('hwndOwner',w.HWND),('pidlRoot',w.LPVOID),('pszDisplayName',w.LPWSTR),('lpszTitle',w.LPCWSTR),('ulFlags',w.UINT),('lpfn',w.LPVOID),('lParam',ctypes.c_ssize_t),('iImage',ctypes.c_int)]
    ole.CoInitializeEx.argtypes=[w.LPVOID,w.DWORD];ole.CoInitializeEx.restype=ctypes.c_long;ole.CoTaskMemFree.argtypes=[w.LPVOID]
    result=ole.CoInitializeEx(None,2)
    if result not in (0,1):raise ValueError('folder picker unavailable')
    try:
        display=ctypes.create_unicode_buffer(260);info=BrowseInfo(None,None,ctypes.cast(display,w.LPWSTR),'Choose the Boosty report download folder',0x41,None,0,0)
        shell.SHBrowseForFolderW.argtypes=[ctypes.POINTER(BrowseInfo)];shell.SHBrowseForFolderW.restype=w.LPVOID
        pidl=shell.SHBrowseForFolderW(ctypes.byref(info))
        if not pidl:return None
        try:
            path=ctypes.create_unicode_buffer(260);shell.SHGetPathFromIDListW.argtypes=[w.LPVOID,w.LPWSTR];shell.SHGetPathFromIDListW.restype=w.BOOL
            if not shell.SHGetPathFromIDListW(pidl,path):raise ValueError('folder path unavailable')
            return str(checked_path(path.value,regular=False))
        finally:ole.CoTaskMemFree(pidl)
    finally:ole.CoUninitialize()
