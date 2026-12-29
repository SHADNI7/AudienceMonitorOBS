import contextlib,io,json,threading,unittest,socketserver
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from unittest.mock import patch
import launcher as l
class Empty(socketserver.BaseRequestHandler):
    def handle(self):pass
class Valid(BaseHTTPRequestHandler):
    server_version='AudienceMonitor';sys_version=''
    body={'product':'Audience Monitor OBS','version':l.VERSION,'demo':False}
    posts=[]
    def do_GET(self):
        b=json.dumps(self.body).encode();self.send_response(200);self.send_header('Content-Length',str(len(b)));self.end_headers();self.wfile.write(b)
    def do_POST(self):self.posts.append(self.path);self.send_response(200);self.end_headers()
    def log_message(self,*a):pass
class Foreign(Valid):server_version='DifferentApp'
class Older(Valid):body={**Valid.body,'version':'0.2.6'}
class TestLauncher(unittest.TestCase):
    def fixture(self,handler,http=True):
        s=(ThreadingHTTPServer if http else socketserver.ThreadingTCPServer)(('127.0.0.1',0),handler)
        t=threading.Thread(target=s.serve_forever,daemon=True);t.start();self.addCleanup(s.server_close);self.addCleanup(s.shutdown)
        return s.server_address[1]
    def test_empty_and_foreign(self):
        for p in (self.fixture(Empty,False),self.fixture(Foreign)):
            self.assertEqual(l.probe(p,False),'conflict')
            with patch('launcher.read_port',return_value=p),patch('launcher.subprocess.Popen') as spawn,contextlib.redirect_stdout(io.StringIO()) as out:
                self.assertEqual(l.main(['stop']),0);spawn.assert_not_called();self.assertIn(str(p),out.getvalue())
        self.assertFalse(Valid.posts)
    def test_own_and_old(self):
        p=self.fixture(Valid);self.assertEqual(l.probe(p,False),'own');self.assertEqual(l.probe(p,True),'conflict')
        with patch('launcher.read_port',return_value=p),patch('launcher.subprocess.Popen') as spawn,contextlib.redirect_stdout(io.StringIO()):self.assertEqual(l.main(['background']),0);spawn.assert_not_called()
        self.assertEqual(l.probe(self.fixture(Older),False),'older')
    def test_free(self):
        import socket
        with socket.socket() as s:s.bind(('127.0.0.1',0));port=s.getsockname()[1]
        self.assertEqual(l.probe(port,False),'free')
if __name__=='__main__':unittest.main()
