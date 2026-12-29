"""Opt-in single-key OBS 33 custom browser dock installer. Never launches OBS."""
from __future__ import annotations
import argparse, ctypes, hashlib, json, os, re, stat, sys, uuid
from contextlib import contextmanager
from pathlib import Path
from dataclasses import dataclass
from port_state import read_port,valid_port,data_dir,LIVE_PORT

TITLE='Audience Monitor'; URL='http://127.0.0.1:18765/'; LEGACY_URL='http://127.0.0.1:8765/'
LIMIT=8*1024*1024; OWNER_LIMIT=4096
class DockError(Exception): pass
class Running(DockError): pass
class Conflict(DockError): pass

def sha(data): return hashlib.sha256(data).hexdigest()
def unique_object(items):
    out={}
    for k,v in items:
        if k in out: raise DockError('Повторяющийся ключ JSON.')
        out[k]=v
    return out

def ini_unescape(v):
    # OBS libobs/util/config-file.c recognizes \\, \r, \n only.
    return re.sub(r'\\([\\rn])',lambda m:{'\\':'\\','r':'\r','n':'\n'}[m[1]],v)
def ini_escape(v): return v.replace('\\','\\\\').replace('\r','\\r').replace('\n','\\n')

def decode_ini(raw):
    if not raw or len(raw)>LIMIT or b'\x00' in raw: raise DockError('Неподдерживаемый или пустой INI.')
    bom=b'\xef\xbb\xbf' if raw.startswith(b'\xef\xbb\xbf') else b''
    try: text=raw[len(bom):].decode('utf-8','strict')
    except UnicodeError: raise DockError('Не UTF-8; изменять конфигурацию небезопасно.') from None
    if '\ufeff' in text or re.search(r'\r(?!\n)',text): raise DockError('Неоднозначная кодировка или окончания строк.')
    return bom,text.splitlines(keepends=True)

@dataclass
class Ini:
    bom:bytes; lines:list[str]; sections:dict; keys:dict
    @classmethod
    def parse(cls,raw):
        bom,lines=decode_ini(raw);sections={};keys={};section=None
        # Preserve text verbatim. Validate structure and case ambiguity; OBS
        # writes simple [section] / key=value UTF-8, no continuations.
        for i,line in enumerate(lines):
            v=line.rstrip('\r\n')
            if not v.strip() or v.lstrip().startswith((';','#')): continue
            if v.startswith('['):
                m=re.fullmatch(r'\[([^\[\]\r\n]+)\][ \t]*',v)
                if not m: raise DockError('Нераспознанный раздел INI.')
                name=m[1];low=name.casefold()
                if low in sections: raise DockError('Повторяющийся раздел INI.')
                sections[low]=(name,i);section=low;continue
            if section is None or '=' not in v: raise DockError('Нераспознанная строка INI.')
            k,val=v.split('=',1)
            if not k or k.strip()!=k: raise DockError('Неоднозначный ключ INI.')
            key=(section,k.casefold())
            if key in keys: raise DockError('Повторяющийся ключ INI.')
            keys[key]=(k,i,val)
        return cls(bom,lines,sections,keys)
    def get(self,section,key):
        item=self.keys.get((section.casefold(),key.casefold()))
        if item and (self.sections[section.casefold()][0]!=section or item[0]!=key): raise DockError('Нераспознанный регистр ключа OBS.')
        return ini_unescape(item[2]) if item else None
    def replace(self,section,key,value):
        info=self.sections.get(section.casefold())
        if not info or info[0]!=section: raise DockError('Отсутствует ожидаемый раздел OBS.')
        item=self.keys.get((section.casefold(),key.casefold()));line=f'{key}={ini_escape(value)}'
        if item:
            if item[0]!=key: raise DockError('Неоднозначный ключ OBS.')
            i=item[1];end='\r\n' if self.lines[i].endswith('\r\n') else '\n' if self.lines[i].endswith('\n') else ''
            self.lines[i]=line+end
        else:
            # Insert after existing section header, which already terminates;
            # an unterminated header at EOF is not a usable OBS config.
            i=info[1]+1;header=self.lines[i-1]
            end='\r\n' if header.endswith('\r\n') else '\n' if header.endswith('\n') else ''
            if not end: raise DockError('Неполный раздел OBS.')
            self.lines.insert(i,line+end)
        return self.bom+''.join(self.lines).encode('utf-8')

def parse_docks(raw):
    ini=Ini.parse(raw)
    if ini.sections.get('basicwindow',('',''))[0]!='BasicWindow': raise DockError('Нет раздела BasicWindow.')
    val=ini.get('BasicWindow','ExtraBrowserDocks')
    try: entries=[] if val is None else json.loads(val,object_pairs_hook=unique_object,parse_constant=lambda _:(_ for _ in ()).throw(DockError('Некорректный JSON.')))
    except (ValueError,TypeError): raise DockError('Повреждён список браузерных панелей.') from None
    if not isinstance(entries,list) or len(entries)>512: raise DockError('Нераспознанный список панелей.')
    seen=set()
    for obj in entries:
        if not isinstance(obj,dict) or not all(isinstance(obj.get(k),str) for k in ('title','url','uuid')) or not re.fullmatch(r'[0-9a-fA-F]{32}',obj['uuid']): raise DockError('Нераспознанная запись панели.')
        u=obj['uuid'].lower()
        if u in seen: raise DockError('Повторяющийся UUID панели.')
        seen.add(u)
    return ini,entries

def encode_docks(ini,entries):
    return ini.replace('BasicWindow','ExtraBrowserDocks',json.dumps(entries,ensure_ascii=False,separators=(',',':'),allow_nan=False))

def dock_url(port):
    if not valid_port(port):raise ValueError('invalid port')
    return f'http://127.0.0.1:{port}/'

def valid_dock_url(url):
    return isinstance(url,str) and (url==LEGACY_URL or any(url==dock_url(p) for p in range(18765,18797) if valid_port(p)))

def plan_add(raw,owned_uuid=None,target=URL,known_urls=None):
    if not valid_dock_url(target) or target==LEGACY_URL:raise ValueError('invalid target')
    known_urls=set(known_urls or (URL,LEGACY_URL))
    ini,entries=parse_docks(raw)
    # Only the durable ownership record grants migration permission. Preserve UUID
    # (OBS geometry), arbitrary future fields and every other dock entry.
    if owned_uuid:
        owned=[e for e in entries if e['uuid'].casefold()==owned_uuid.casefold()]
        if owned:
            e=owned[0]
            if e['uuid']!=owned_uuid or e['title']!=TITLE or e['url'] not in known_urls:raise Conflict('Ранее добавленная панель была изменена; не изменяем её автоматически.')
            if any(x is not e and (x['title'].casefold()==TITLE.casefold() or x['url']==target) for x in entries):raise Conflict('Обнаружена другая одноимённая панель или новый URL; не изменяем записи.')
            if e['url']!=target:
                e['url']=target
                return encode_docks(ini,entries),'migrated'
            return raw,'owned'
    same=[e for e in entries if e['title'].casefold()==TITLE.casefold()]
    if any(e['url']!=target for e in same): raise Conflict('Панель с таким именем уже ведёт на другой URL.')
    matches=[e for e in entries if e['url']==target]
    if matches:
        if owned_uuid and any(e['uuid']==owned_uuid and e['title']==TITLE for e in matches): return raw,'owned'
        return raw,'existing' # never claim a user's existing panel
    if owned_uuid and any(e['uuid'].casefold()==owned_uuid.casefold() for e in entries): raise Conflict('UUID уже занят другой панелью.')
    if len(entries)>=512: raise DockError('Достигнут предел списка панелей.')
    u=owned_uuid or uuid.uuid4().hex;entries.append({'title':TITLE,'url':target,'uuid':u})
    return encode_docks(ini,entries),u

def plan_remove(raw,u,known_urls=None):
    known_urls=set(known_urls or (URL,LEGACY_URL))
    ini,entries=parse_docks(raw);matched=[e for e in entries if e['uuid'].casefold()==u.casefold()]
    if not matched:return raw,'absent'
    if len(matched)!=1 or matched[0]['uuid']!=u or matched[0]['title']!=TITLE or matched[0]['url'] not in known_urls:raise Conflict('Ранее добавленная панель была изменена; не удаляем её автоматически.')
    return encode_docks(ini,[e for e in entries if e is not matched[0]]),'removed'

def checked_path(p,*,regular=True):
    p=Path(os.path.abspath(p))
    if os.name=='nt' and (str(p).startswith(('\\\\','//')) or ':' in str(p)[2:]): raise DockError('Нужен обычный локальный путь, без UNC и потоков NTFS.')
    for part in reversed((p,*p.parents)):
        try: st=part.lstat()
        except OSError: raise DockError('Путь не существует или недоступен.') from None
        if stat.S_ISLNK(st.st_mode) or getattr(st,'st_file_attributes',0)&0x400:raise DockError('Ссылка/точка повторной обработки запрещена.')
        if part!=p and not stat.S_ISDIR(st.st_mode):raise DockError('Некорректная папка.')
    st=p.lstat()
    if regular and (not stat.S_ISREG(st.st_mode) or st.st_nlink!=1):raise DockError('Ожидался обычный файл без жёстких ссылок.')
    if not regular and not stat.S_ISDIR(st.st_mode):raise DockError('Ожидалась папка.')
    return p

def read_checked(p,limit=LIMIT):
    p=checked_path(p)
    with p.open('rb') as f:
        before=os.fstat(f.fileno()); data=f.read(limit+1); after=os.fstat(f.fileno())
    if len(data)>limit or before.st_size!=len(data) or before.st_mtime_ns!=after.st_mtime_ns:raise DockError('Файл изменился или слишком велик.')
    st=p.lstat()
    if (st.st_dev,st.st_ino,st.st_mtime_ns)!=(after.st_dev,after.st_ino,after.st_mtime_ns):raise DockError('Файл изменился во время чтения.')
    return data

def validate_config(path,default_path=None):
    path=checked_path(path)
    if path.name.casefold()!='user.ini' or path.parent.name.casefold()!='obs-studio':raise DockError('Выберите существующий obs-studio/user.ini.')
    global_ini=Ini.parse(read_checked(path.with_name('global.ini')))
    ver=global_ini.get('General','LastVersion')
    if not ver or len(ver)>10 or not ver.isascii() or not ver.isdecimal() or not (33<<24)<=int(ver)<(34<<24):raise DockError('Поддерживается проверенный формат OBS 33.x; используйте ручное добавление.')
    # Standard installed config may be stale when OBS points elsewhere.
    if default_path is not None and os.path.normcase(str(path))==os.path.normcase(str(default_path)):
        location=global_ini.get('Locations','Configuration')
        if location:
            configured=Path(location)/'obs-studio'/'user.ini'
            if os.path.normcase(os.path.abspath(configured))!=os.path.normcase(str(path)):raise DockError('OBS использует другую папку конфигурации. Выберите её явно.')
    raw=read_checked(path);parse_docks(raw);return path,raw

def obs_running():
    if os.name!='nt':raise DockError('Проверка процессов поддерживается только в Windows.')
    from ctypes import wintypes as w
    k=ctypes.WinDLL('kernel32',use_last_error=True)
    class PE(ctypes.Structure):
        _fields_=[('dwSize',w.DWORD),('cntUsage',w.DWORD),('th32ProcessID',w.DWORD),('th32DefaultHeapID',ctypes.c_size_t),('th32ModuleID',w.DWORD),('cntThreads',w.DWORD),('th32ParentProcessID',w.DWORD),('pcPriClassBase',w.LONG),('dwFlags',w.DWORD),('szExeFile',w.WCHAR*260)]
    k.CreateToolhelp32Snapshot.argtypes=[w.DWORD,w.DWORD];k.CreateToolhelp32Snapshot.restype=w.HANDLE
    k.Process32FirstW.argtypes=[w.HANDLE,ctypes.POINTER(PE)];k.Process32FirstW.restype=w.BOOL
    k.Process32NextW.argtypes=k.Process32FirstW.argtypes;k.Process32NextW.restype=w.BOOL
    k.CloseHandle.argtypes=[w.HANDLE];k.CloseHandle.restype=w.BOOL
    h=k.CreateToolhelp32Snapshot(2,0)
    if h in (None,ctypes.c_void_p(-1).value):raise DockError('Не удалось проверить процессы OBS; изменений нет.')
    try:
        item=PE();item.dwSize=ctypes.sizeof(item)
        if not k.Process32FirstW(h,ctypes.byref(item)):raise DockError('Не удалось проверить процессы OBS.')
        while True:
            if item.szExeFile.casefold() in ('obs64.exe','obs32.exe','obs.exe'):return True
            if not k.Process32NextW(h,ctypes.byref(item)):
                if ctypes.get_last_error()!=18:raise DockError('Не удалось завершить проверку процессов OBS.')
                return False
    finally:k.CloseHandle(h)

def require_stopped(check):
    if check():raise Running('OBS открыт. Закройте его самостоятельно и повторите; изменений нет.')

def private_temp(target,new):
    tmp=target.with_name('.AudienceMonitor-'+uuid.uuid4().hex+'.tmp')
    if os.name=='nt':
        from ctypes import wintypes as w
        k=ctypes.WinDLL('kernel32',use_last_error=True);a=ctypes.WinDLL('advapi32',use_last_error=True)
        a.GetFileSecurityW.argtypes=[w.LPCWSTR,w.DWORD,w.LPVOID,w.DWORD,ctypes.POINTER(w.DWORD)];a.GetFileSecurityW.restype=w.BOOL
        size=w.DWORD();a.GetFileSecurityW(str(target),4,None,0,ctypes.byref(size))
        if not size.value or size.value>65536:raise DockError('Невозможно сохранить права доступа файла.')
        sd=ctypes.create_string_buffer(size.value)
        if not a.GetFileSecurityW(str(target),4,sd,size,ctypes.byref(size)):raise DockError('Невозможно прочитать права доступа файла.')
        class SA(ctypes.Structure):_fields_=[('nLength',w.DWORD),('lpSecurityDescriptor',w.LPVOID),('bInheritHandle',w.BOOL)]
        attr=SA(ctypes.sizeof(SA),ctypes.cast(sd,w.LPVOID),False)
        k.CreateFileW.argtypes=[w.LPCWSTR,w.DWORD,w.DWORD,ctypes.POINTER(SA),w.DWORD,w.DWORD,w.HANDLE];k.CreateFileW.restype=w.HANDLE
        k.WriteFile.argtypes=[w.HANDLE,w.LPCVOID,w.DWORD,ctypes.POINTER(w.DWORD),w.LPVOID];k.WriteFile.restype=w.BOOL
        k.FlushFileBuffers.argtypes=[w.HANDLE];k.FlushFileBuffers.restype=w.BOOL;k.CloseHandle.argtypes=[w.HANDLE]
        h=k.CreateFileW(str(tmp),0x40000000,0,ctypes.byref(attr),1,0x80,None)
        if h in (None,ctypes.c_void_p(-1).value):raise DockError('Не удалось создать защищённый временный файл.')
        ok=False
        try:
            sent=w.DWORD();buf=ctypes.create_string_buffer(new)
            ok=bool(k.WriteFile(h,buf,len(new),ctypes.byref(sent),None) and sent.value==len(new) and k.FlushFileBuffers(h))
        finally:k.CloseHandle(h)
        if not ok:
            tmp.unlink(missing_ok=True);raise DockError('Не удалось записать временный файл.')
    else:
        fd=os.open(tmp,os.O_WRONLY|os.O_CREAT|os.O_EXCL,stat.S_IMODE(target.stat().st_mode))
        with os.fdopen(fd,'wb') as f:f.write(new);f.flush();os.fsync(f.fileno())
    return tmp

@contextmanager
def deny_inplace_writes(path):
    if os.name!='nt':
        yield;return
    from ctypes import wintypes as w
    k=ctypes.WinDLL('kernel32',use_last_error=True)
    k.CreateFileW.argtypes=[w.LPCWSTR,w.DWORD,w.DWORD,w.LPVOID,w.DWORD,w.DWORD,w.HANDLE];k.CreateFileW.restype=w.HANDLE
    k.CloseHandle.argtypes=[w.HANDLE];k.CloseHandle.restype=w.BOOL
    # Deny in-place writers while allowing the atomic ReplaceFile rename.
    # A competing rename cannot be excluded globally, hence the immediate
    # identity/content checks and post-commit verification remain necessary.
    h=k.CreateFileW(str(path),0x80000000,0x1|0x4,None,3,0x00200000,None)
    if h in (None,ctypes.c_void_p(-1).value):raise Conflict('Файл открыт для записи либо недоступен. Повторите после закрытия OBS.')
    try:yield
    finally:k.CloseHandle(h)

def atomic_replace(path,old,new,check):
    if old==new:return None
    require_stopped(check);path=checked_path(path)
    tmp=private_temp(path,new);backup=path.with_name('user.ini.AudienceMonitor-'+uuid.uuid4().hex+'.bak')
    try:
        with deny_inplace_writes(path):
            require_stopped(check)
            # Re-read identity, contents and process state just before replacement.
            if sha(read_checked(path))!=sha(old):raise Conflict('OBS-конфигурация изменилась. Повторите операцию.')
            if os.name=='nt':
                from ctypes import wintypes as w
                k=ctypes.WinDLL('kernel32',use_last_error=True)
                k.ReplaceFileW.argtypes=[w.LPCWSTR,w.LPCWSTR,w.LPCWSTR,w.DWORD,w.LPVOID,w.LPVOID];k.ReplaceFileW.restype=w.BOOL
                # ReplaceFile preserves original security metadata and atomically
                # places the original at the backup path. Never ignore ACL errors.
                if not k.ReplaceFileW(str(path),str(tmp),str(backup),0,None,None):raise DockError('Windows не подтвердила замену. Не перезаписываем конфигурацию повторно.')
            else: # fixture backend only, not a Linux OBS installer
                fd=os.open(backup,os.O_WRONLY|os.O_CREAT|os.O_EXCL,stat.S_IMODE(path.stat().st_mode))
                with os.fdopen(fd,'wb') as f:f.write(old);f.flush();os.fsync(f.fileno())
                if sha(read_checked(path))!=sha(old):raise Conflict('Конфигурация изменилась.')
                os.replace(tmp,path)
        if sha(read_checked(path))!=sha(new) or sha(read_checked(backup))!=sha(old):raise Conflict('Проверка замены не совпала. Резервную копию сохранили; лишних действий нет.')
        return backup
    finally:
        if tmp.exists():tmp.unlink()

def owner_read(owner):
    if not owner.exists():return None
    try: data=json.loads(read_checked(owner,OWNER_LIMIT),object_pairs_hook=unique_object)
    except (ValueError,TypeError):raise DockError('Повреждена запись принадлежности панели.') from None
    if not isinstance(data,dict) or data.get('version') not in (1,2) or not isinstance(data.get('config'),str) or not isinstance(data.get('uuid'),str) or not re.fullmatch(r'[0-9a-f]{32}',data['uuid']):raise DockError('Нераспознанная запись принадлежности панели.')
    if data['version']==1 and set(data)!={'version','config','uuid'}:raise DockError('Нераспознанная запись принадлежности панели.')
    if data['version']==2 and (set(data)!={'version','config','uuid','urls'} or not isinstance(data['urls'],list) or not 1<=len(data['urls'])<=32 or any(not valid_dock_url(u) for u in data['urls'])):raise DockError('Нераспознанная запись принадлежности панели.')
    return data

def owner_claim(owner,path,u,target=URL):
    checked_path(owner.parent.parent,regular=False)
    try:owner.parent.mkdir(mode=0o700,exist_ok=True)
    except OSError:raise DockError('Не удалось создать запись принадлежности.') from None
    checked_path(owner.parent,regular=False)
    data=json.dumps({'version':2,'config':str(path),'uuid':u,'urls':[target]},ensure_ascii=False).encode('utf-8')
    fd=os.open(owner,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    with os.fdopen(fd,'wb') as f:f.write(data);f.flush();os.fsync(f.fileno())

def owner_urls(prior):return prior.get("urls",[URL,LEGACY_URL]) if prior else [URL,LEGACY_URL]

def approve_target(owner,prior,target):
    if target in owner_urls(prior):return
    data={"version":2,"config":prior["config"],"uuid":prior["uuid"],"urls":list(dict.fromkeys([*owner_urls(prior),target]))}
    if owner_read(owner)!=prior:raise Conflict("Запись принадлежности изменилась.")
    tmp=private_temp(owner,json.dumps(data,ensure_ascii=False).encode("utf-8"))
    try:
        if owner_read(owner)!=prior:raise Conflict("Запись принадлежности изменилась.")
        os.replace(tmp,owner)
    finally:
        if tmp.exists():tmp.unlink()

def install_dock(path,owner,check=obs_running,default_path=None,port=LIVE_PORT):
    require_stopped(check);path,raw=validate_config(path,default_path);prior=owner_read(owner)
    if prior and os.path.normcase(prior['config'])!=os.path.normcase(str(path)):raise Conflict('Программа уже добавляла панель в другой конфигурации; сначала удалите её там.')
    target=dock_url(port);new,result=plan_add(raw,prior['uuid'] if prior else None,target,owner_urls(prior))
    if result in ('existing','owned'):return result,None
    if result=='migrated':
        approve_target(owner,prior,target)
        return 'migrated',atomic_replace(path,raw,new,check)
    if not prior:owner_claim(owner,path,result,target)
    else:approve_target(owner,prior,target) # durable before any config changes, safe pending recovery
    return 'added',atomic_replace(path,raw,new,check)

def repair_owned_dock(owner,check=obs_running,port=LIVE_PORT):
    prior=owner_read(owner)
    if not prior:return 'none',None
    require_stopped(check);path,raw=validate_config(prior['config'])
    _,entries=parse_docks(raw)
    if not any(e['uuid']==prior['uuid'] for e in entries):return 'absent',None
    return install_dock(path,owner,check,port=port)

def uninstall_dock(owner,check=obs_running):
    prior=owner_read(owner)
    if not prior:return 'none',None
    require_stopped(check);path,raw=validate_config(prior['config']);new,result=plan_remove(raw,prior['uuid'],owner_urls(prior))
    backup=atomic_replace(path,raw,new,check) if new!=raw else None
    if owner_read(owner)!=prior:raise Conflict('Запись принадлежности изменилась; сохранена для ручной проверки.')
    owner.unlink();return result,backup

def main(argv=None):
    ap=argparse.ArgumentParser();ap.add_argument('action',choices=['add','remove']);ap.add_argument('--config',type=Path);ap.add_argument('--gui',action='store_true');ap.add_argument('--always-message',action='store_true');args=ap.parse_args(argv)
    def message(text,warning=False):
        if sys.stdout is not None:print(text)
        if args.gui and os.name=='nt':ctypes.windll.user32.MessageBoxW(None,text,'Audience Monitor OBS',0x30 if warning else 0x40)
    if os.name!='nt': message('Automatic dock setup is Windows only.');return 2
    default=Path(os.environ['APPDATA'])/'obs-studio'/'user.ini';owner=Path(os.environ['LOCALAPPDATA'])/'AudienceMonitorOBS-Dock'/'ownership.json'
    try:
        result,backup=install_dock(args.config or default,owner,default_path=default,port=read_port(data_dir())) if args.action=='add' else uninstall_dock(owner)
        text={'added':'Панель добавлена.','migrated':'URL панели обновлён на '+dock_url(read_port(data_dir()))+'; её UUID и положение сохранены.','owned':'Панель уже была добавлена программой.','existing':'Панель уже существует; оставлена без изменений.','removed':'Удалена только панель, созданная установщиком.','absent':'Панель уже отсутствует.','none':'Автоматически созданных панелей нет.'}[result]
        if backup:text+='\n\nРезервная копия: '+str(backup)
        if args.always_message or args.action=='add' or result not in ('none','absent'):message(text)
        return 0
    except Running as e:
        if sys.stdout is not None:print(str(e))
        return 3 # installer owns retry/skip dialog, never kills OBS
    except (DockError,OSError,ValueError,RecursionError) as e:
        text=str(e) if isinstance(e,DockError) else 'Не удалось безопасно выполнить операцию с файлами.'
        text+='\n\nРучной вариант: OBS → Док-панели → Пользовательские док-панели браузера → '+dock_url(read_port(data_dir()))
        message(text,True);return 2
if __name__=='__main__':raise SystemExit(main())
