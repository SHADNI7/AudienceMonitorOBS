"""Bounded local port preference and single-instance service lock."""
import json,os,stat,tempfile
from pathlib import Path
from contextlib import contextmanager
LIVE_PORT=18765
DEMO_PORT=18766
CANDIDATES=(LIVE_PORT,*range(18767,18797))
def valid_port(p):return type(p) is int and p in CANDIDATES
def data_dir(demo=False):return Path(os.environ.get('LOCALAPPDATA',str(Path.home()/'.local/share')))/('AudienceMonitorOBS-Demo' if demo else 'AudienceMonitorOBS')
def safe_local(path):
    for p in (path,*path.parents):
        try:s=p.lstat()
        except FileNotFoundError:continue
        if stat.S_ISLNK(s.st_mode) or getattr(s,'st_file_attributes',0)&0x400:raise ValueError('reparse path')
    return path
def read_port(directory):
    p=safe_local(Path(directory)/'port.json')
    try:
        if p.stat().st_size>256:return LIVE_PORT
        d=json.loads(p.read_bytes());v=d.get('port')
        return v if valid_port(v) else LIVE_PORT
    except (OSError,ValueError,TypeError,AttributeError):return LIVE_PORT
def write_port(directory,port):
    if not valid_port(port):raise ValueError('invalid port')
    directory=safe_local(Path(directory));directory.mkdir(parents=True,exist_ok=True);p=safe_local(directory/'port.json')
    fd,tmp=tempfile.mkstemp(prefix='.port-',suffix='.tmp',dir=directory)
    try:
        with os.fdopen(fd,'w',encoding='utf-8') as f:json.dump({'port':port},f);f.flush();os.fsync(f.fileno())
        os.replace(tmp,p)
    finally:
        if os.path.exists(tmp):os.unlink(tmp)
def candidates(preferred,exclude=None):
    ordered=(preferred,*CANDIDATES) if valid_port(preferred) else CANDIDATES
    return tuple(dict.fromkeys(p for p in ordered if p!=exclude))
@contextmanager
def service_lock(directory):
    d=safe_local(Path(directory));d.mkdir(parents=True,exist_ok=True);p=safe_local(d/'service.lock')
    with open(p,'a+b') as f:
        f.seek(0,2)
        if f.tell()==0:f.write(b'0');f.flush()
        f.seek(0)
        if os.name=='nt':
            import msvcrt
            msvcrt.locking(f.fileno(),msvcrt.LK_NBLCK,1)
        else:
            import fcntl
            fcntl.flock(f.fileno(),fcntl.LOCK_EX|fcntl.LOCK_NB)
        try:yield
        finally:
            f.seek(0)
            if os.name=='nt':msvcrt.locking(f.fileno(),msvcrt.LK_UNLCK,1)
            else:fcntl.flock(f.fileno(),fcntl.LOCK_UN)
