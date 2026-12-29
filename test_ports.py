import json, tempfile, socket, unittest, urllib.request, threading, time, subprocess, sys, os
from pathlib import Path
from unittest.mock import patch
from port_state import read_port,write_port,candidates,valid_port,service_lock,LIVE_PORT
from app import LocalServer,Service,PortController
class TestPorts(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.dir=Path(self.temp.name)
    def tearDown(self):self.temp.cleanup()
    def test_persistence_validation_lock(self):
        self.assertEqual(read_port(self.dir),LIVE_PORT);write_port(self.dir,18770);self.assertEqual(read_port(self.dir),18770)
        for p in (False,0,8765,18766,65536):
            with self.assertRaises(ValueError):write_port(self.dir,p)
        self.assertEqual(read_port(self.dir),18770)
        with service_lock(self.dir):
            with self.assertRaises(OSError):
                with service_lock(self.dir):pass
    def test_live_switch_and_failed_save(self):
        old=LocalServer(('127.0.0.1',0),None);svc=Service(self.dir,start=False);old.service=svc;ctl=PortController(self.dir,old,svc);ctl.start()
        self.addCleanup(ctl.close);self.addCleanup(svc.close)
        oldport=old.server_port
        with patch('app.write_port',side_effect=OSError('disk')),self.assertRaises(OSError):ctl.switch()
        self.assertIs(ctl.server,old);self.assertEqual(svc.callback_port,oldport)
        svc.youtube_oauth={'status':'pending'}
        with self.assertRaises(ValueError):ctl.switch()
        svc.youtube_oauth={'status':'idle'}
        u=f'http://127.0.0.1:{oldport}';headers={'Content-Type':'application/json','X-Audience-CSRF':svc.csrf,'Origin':u}
        req=urllib.request.Request(u+'/api/port/switch',data=b'{"confirm":true}',headers=headers)
        with urllib.request.urlopen(req,timeout=4) as r:out=json.load(r)
        self.assertTrue(valid_port(out['port']));self.assertNotEqual(out['port'],oldport);self.assertEqual(read_port(self.dir),out['port']);self.assertEqual(svc.callback_port,out['port'])
        with urllib.request.urlopen(out['url']+'api/health') as r:self.assertEqual(json.load(r)['port'],out['port'])
    def test_actual_collision_restart_and_single_instance(self):
        with socket.socket() as foreign:
            foreign.bind(('127.0.0.1',LIVE_PORT));foreign.listen()
            env={**os.environ,'LOCALAPPDATA':str(self.dir)}
            p=subprocess.Popen([sys.executable,'app.py','--data-dir',str(self.dir/'AudienceMonitorOBS')],env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
            try:
                for i in range(60):
                    port=read_port(self.dir/'AudienceMonitorOBS')
                    if port!=LIVE_PORT:
                        try:
                            with urllib.request.urlopen(f'http://127.0.0.1:{port}/api/health',timeout=.25) as r:h=json.load(r)
                            if h.get('version')=='0.2.9':break
                        except OSError:pass
                    time.sleep(.1)
                else:self.fail('automatic fallback failed')
                self.assertNotEqual(port,LIVE_PORT);self.assertTrue(valid_port(port))
                q=subprocess.run([sys.executable,'app.py','--data-dir',str(self.dir/'AudienceMonitorOBS')],env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=5);self.assertNotEqual(q.returncode,0)
                url=f'http://127.0.0.1:{port}';from launcher import call
                csrf=call(url,'/api/callback-state')['csrf'];call(url,'/api/stop',{},csrf);p.wait(timeout=5)
                r=subprocess.Popen([sys.executable,'app.py','--data-dir',str(self.dir/'AudienceMonitorOBS')],env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
                try:
                    for _ in range(30):
                        try:
                            if call(url,'/api/health')['port']==port:break
                        except Exception:time.sleep(.1)
                    else:self.fail('saved port not reused')
                    call(url,'/api/stop',{},call(url,'/api/callback-state')['csrf']);r.wait(timeout=5)
                finally:
                    if r.poll() is None:r.terminate();r.wait(timeout=5)
            finally:
                if p.poll() is None:p.terminate();p.wait(timeout=5)
if __name__=='__main__':unittest.main()
