"""Start/stop the dedicated local service without administrator privileges."""
import argparse,json,os,socket,subprocess,sys,time,urllib.request,webbrowser
from pathlib import Path
from port_state import LIVE_PORT,DEMO_PORT,read_port,data_dir
BASE=Path(__file__).resolve().parent
VERSION='0.2.9'
class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):return None
DIRECT=urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect())
def call(url,path,body=None,csrf=None):
    hdr={'Content-Type':'application/json','X-Audience-CSRF':csrf} if body is not None else {}
    with DIRECT.open(urllib.request.Request(url+path,data=json.dumps(body).encode() if body is not None else None,headers=hdr),timeout=1.5) as r:
        if not (r.headers.get('Server','').strip().split(' ')[0]=='AudienceMonitor'):raise ValueError('not Audience Monitor')
        raw=r.read(4097)
        if len(raw)>4096:raise ValueError('unexpected response')
        return json.loads(raw)
def service_ready(url,demo,version=None):
    try:
        h=call(url,'/api/health');return h.get('product')=='Audience Monitor OBS' and h.get('demo') is demo and isinstance(h.get('version'),str) and (not version or h.get('version')==version)
    except Exception:return False
def port_occupied(port):
    try:
        with socket.create_connection(('127.0.0.1',port),timeout=.6):return True
    except OSError:return False
def probe(port,demo):
    url=f'http://127.0.0.1:{port}'
    if not port_occupied(port):return 'free'
    if service_ready(url,demo,VERSION):return 'own'
    if service_ready(url,demo):return 'older'
    return 'conflict'
def conflict(port):
    print(f'Port 127.0.0.1:{port} is occupied by a different or unresponsive application. No other process was stopped. / Порт {port} занят другой программой или не отвечает. Никакие чужие процессы не остановлены. Закройте только конфликтующее приложение, если хотите; иначе обратитесь за другим портом.');return 2
def main(argv=None):
    ap=argparse.ArgumentParser();ap.add_argument('action',choices=['start','background','stop','demo','stop-demo','probe','repair']);ap.add_argument('--no-browser',action='store_true');args=ap.parse_args(argv);demo=args.action in ('demo','stop-demo');port=DEMO_PORT if demo else read_port(data_dir());url=f'http://127.0.0.1:{port}'
    state=probe(port,demo)
    if args.action=='probe':
        print(state);return 2 if state=='conflict' else 0
    if args.action.startswith('stop'):
        if state=='free':print('Audience Monitor is not running.');return 0
        if state=='conflict':print(f'Port {port} belongs to an unverified process; nothing stopped.');return 0
        if not service_ready(url,demo):return conflict(port)
        csrf=call(url,'/api/callback-state')['csrf'];call(url,'/api/stop',{},csrf)
        for _ in range(40):
            if not service_ready(url,demo):time.sleep(.4);print('Audience Monitor stopped.');return 0
            time.sleep(.15)
        print('Could not confirm service stopped.');return 1
    if state=='conflict':print(f'Port {port} busy, looking for another free local port / Порт {port} занят, ищем свободный.')
    if state=='older':
        print('An older Audience Monitor is running. Use Stop Audience Monitor.cmd, then start this version.');return 1
    if state in ('free','conflict'):
        exe=str(Path(sys.executable).with_name('pythonw.exe')) if os.name=='nt' else sys.executable
        cmd=[exe,str(BASE/'app.py')]+(['--demo','--port',str(DEMO_PORT)] if demo else [])
        flags={'creationflags':subprocess.CREATE_NO_WINDOW|subprocess.DETACHED_PROCESS} if os.name=='nt' else {'start_new_session':True}
        p=subprocess.Popen(cmd,cwd=BASE,stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,**flags)
        for _ in range(75):
            if not demo:
                port=read_port(data_dir());url=f'http://127.0.0.1:{port}'
            if service_ready(url,demo,VERSION):break
            if p.poll() is not None:break
            time.sleep(.15)
        if not service_ready(url,demo,VERSION):
            if port_occupied(port):return conflict(port)
            print('Could not start Audience Monitor. Run Diagnostics.cmd. / Не удалось запустить Audience Monitor. Откройте Diagnostics.cmd.');return 1
    print('Audience Monitor: '+url)
    if not demo:
        try:
            csrf=call(url,'/api/callback-state')['csrf'];info=call(url,'/api/port/repair',{'confirm':True},csrf)
            if info.get('dock')!='updated':print('OBS dock may need URL update: '+url+'/ / При необходимости измените адрес панели OBS вручную.')
        except Exception:print('Check OBS dock URL: '+url+'/')

    if args.action!='background' and not args.no_browser:webbrowser.open(url,new=2)
    return 0
if __name__=='__main__':raise SystemExit(main())
