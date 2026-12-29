"""Local, explicitly mapped Boosty author-report data; no network or raw CSV storage."""
from __future__ import annotations
import datetime as dt, hashlib, json, re
from core import now

MAX_ROWS=2000; MAX_RECEIPTS=1000; MAX_CHANNELS=10; MAX_EVENTS=10000
STATUSES={'unknown','active','autorenew_off','cancelled','expired'}
PLANS={'unknown','paid','free'}
FIELDS={'id','name','status','plan','started','cancelled','expired'}
SCHEMA='''CREATE TABLE IF NOT EXISTS boosty_receipts(digest TEXT PRIMARY KEY, source TEXT NOT NULL, imported TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS boosty_current(source TEXT PRIMARY KEY, imported TEXT NOT NULL, payload TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS boosty_report_events(source TEXT NOT NULL, evidence TEXT NOT NULL, uid TEXT NOT NULL, name TEXT NOT NULL, kind TEXT NOT NULL, reported TEXT NOT NULL, plan TEXT NOT NULL, imported TEXT NOT NULL, PRIMARY KEY(source,evidence));'''

def display_text(v,limit=120,required=False):
    if not isinstance(v,str) or len(v)>limit:raise ValueError('invalid report display field')
    v=v.strip()
    # Selected field must be a display name/label, not email, URL, phone,
    # password or another private export column. Nothing else is accepted.
    if (required and not v) or re.search(r'[\x00-\x1f\x7f@]|://',v) or re.fullmatch(r'\+?[\d\s().-]{7,}',v):raise ValueError('private or invalid report field')
    return v

def report_date(v):
    if not isinstance(v,str) or len(v)>40:raise ValueError('invalid date')
    v=v.strip()
    if not v:return ''
    # Exact supplied precision; no conversion, no guessed timezone.
    m=re.fullmatch(r'(\d{4})-(\d{2})-(\d{2})(?:[ T](\d{2}):(\d{2})(?::(\d{2})(\.\d{1,6})?)?(Z|[+-]\d{2}:\d{2})?)?',v)
    eu=re.fullmatch(r'(\d{2})\.(\d{2})\.(\d{4})(?: (\d{2}):(\d{2})(?::(\d{2}))?)?',v)
    if m:
        y,mo,d,hh,mm,ss,_,zone=m.groups()
        if zone and zone!='Z' and (int(zone[1:3])>23 or int(zone[4:6])>59):raise ValueError('invalid date offset')
    elif eu:y,mo,d,hh,mm,ss=eu[3],eu[2],eu[1],eu[4],eu[5],eu[6]
    else:raise ValueError('unsupported date; use ISO or DD.MM.YYYY')
    dt.datetime(int(y),int(mo),int(d),int(hh or 0),int(mm or 0),int(ss or 0))
    return v

def validate_report(payload):
    if not isinstance(payload,dict) or set(payload)!={'source','rows'}:raise ValueError('invalid report')
    source=display_text(payload['source'],80,True);rows=payload['rows']
    if not isinstance(rows,list) or not 1<=len(rows)<=MAX_ROWS:raise ValueError('invalid report size')
    out=[]
    for r in rows:
        if not isinstance(r,dict) or not set(r)<=FIELDS:raise ValueError('unexpected report fields')
        name=display_text(r.get('name',''));uid=r.get('id','')
        if not isinstance(uid,str) or len(uid)>128 or (uid and (not re.fullmatch(r'[A-Za-z0-9_.-]+',uid) or re.fullmatch(r'(?:\d{11}|\d{13,19})',uid))):raise ValueError('invalid public subscriber ID')
        status=r.get('status','unknown');plan=r.get('plan','unknown')
        if status not in STATUSES or plan not in PLANS:raise ValueError('unmapped status/type')
        dates={k:report_date(r.get(k,'')) for k in ('started','cancelled','expired')}
        if not name and not uid and status=='unknown' and plan=='unknown' and not any(dates.values()):raise ValueError('no mapped report evidence')
        out.append({'id':uid,'name':name,'status':status,'plan':plan,**dates})
    return source,out

def digest_report(source,rows):
    canonical=sorted(json.dumps(r,sort_keys=True,ensure_ascii=False,separators=(',',':')) for r in rows)
    return hashlib.sha256(json.dumps([source,canonical],ensure_ascii=False,separators=(',',':')).encode()).hexdigest()

def csv_safe(v):
    if isinstance(v,str) and v.lstrip().startswith(('=','+','-','@','\t','\r','\n')):return "'"+v
    return v

class BoostyReports:
    def __init__(self,history):
        self.history=history
        with history.db() as d:d.executescript(SCHEMA)
    def import_report(self,payload):
        source,rows=validate_report(payload);digest=digest_report(source,rows);ts=now()
        with self.history.db() as d:
            if d.execute('SELECT 1 FROM boosty_receipts WHERE digest=?',(digest,)).fetchone():return {'duplicate':True,'source':source,'rows':len(rows)}
            if d.execute('SELECT COUNT(*) FROM boosty_receipts').fetchone()[0]>=MAX_RECEIPTS:raise ValueError('report history limit')
            if not d.execute('SELECT 1 FROM boosty_current WHERE source=?',(source,)).fetchone() and d.execute('SELECT COUNT(*) FROM boosty_current').fetchone()[0]>=MAX_CHANNELS:raise ValueError('report source limit')
            # Only explicitly mapped report dates are evidence. A row absent in
            # a later report is NOT an event. No historical name-matching.
            for row in rows:
                if not row['id']:continue # name-only rows are current report, not durable identity
                for field,kind in [('started','started'),('cancelled','cancelled'),('expired','expired')]:
                    date=row[field]
                    if not date:continue
                    k=hashlib.sha256(json.dumps([row['id'],kind,date],separators=(',',':')).encode()).hexdigest()
                    d.execute('INSERT OR IGNORE INTO boosty_report_events VALUES(?,?,?,?,?,?,?,?)',(source,k,row['id'],row['name'],kind,date,row['plan'],ts))
            if d.execute('SELECT COUNT(*) FROM boosty_report_events').fetchone()[0]>MAX_EVENTS:raise ValueError('report evidence limit')
            d.execute('INSERT INTO boosty_receipts VALUES(?,?,?)',(digest,source,ts));d.execute('INSERT OR REPLACE INTO boosty_current VALUES(?,?,?)',(source,ts,json.dumps(rows,ensure_ascii=False,separators=(',',':'))))
        return {'duplicate':False,'source':source,'rows':len(rows)}
    def view(self,source):
        with self.history.db() as d:
            sources=[r['source'] for r in d.execute('SELECT source FROM boosty_current ORDER BY imported DESC,source')]
            current=d.execute('SELECT imported,payload FROM boosty_current WHERE source=?',(source,)).fetchone() if source else None
            if not current:return {'sources':sources,'source':'','imported':None,'rows':[],'events':[],'counts':{}}
            rows=json.loads(current['payload']);counts={k:sum(r['status']==k for r in rows) for k in STATUSES}
            events=[dict(r) for r in d.execute('SELECT uid,name,kind,reported,plan,imported FROM boosty_report_events WHERE source=? ORDER BY imported DESC,reported DESC LIMIT 1000',(source,))]
            return {'sources':sources,'source':source,'imported':current['imported'],'rows':rows,'events':events,'counts':counts}
