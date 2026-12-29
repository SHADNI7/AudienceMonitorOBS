import json,tempfile,unittest,urllib.request,urllib.error,threading
from pathlib import Path
from unittest.mock import patch
from core import History
from boosty_report import BoostyReports,validate_report,csv_safe,report_date
from app import Service,LocalServer

def row(id='fixture-1',**kw):return {'id':id,'name':'PublicAlias','status':'autorenew_off','plan':'paid','started':'2026-01-02','cancelled':'03.02.2026 10:30','expired':'',**kw}
class ReportTests(unittest.TestCase):
 def setUp(self):self.tmp=tempfile.TemporaryDirectory();self.path=Path(self.tmp.name);self.store=BoostyReports(History(self.path/'history.sqlite3'))
 def tearDown(self):self.tmp.cleanup()
 def test_report_and_dedup(self):
  x={'source':'author','rows':[row(),row('fixture-2')]};self.assertFalse(self.store.import_report(x)['duplicate']);v=self.store.view('author');self.assertEqual(v['counts']['autorenew_off'],2);self.assertEqual(len(v['events']),4);self.assertTrue(self.store.import_report({'source':'author','rows':list(reversed(x['rows']))})['duplicate']);self.assertEqual(self.store.view('author'),v)
 def test_missing_not_unsubscribe(self):
  self.store.import_report({'source':'author','rows':[row(),row('fixture-2')]});self.store.import_report({'source':'author','rows':[row()]});v=self.store.view('author');self.assertEqual(len(v['rows']),1);self.assertEqual(len(v['events']),4);self.assertFalse(any(e['kind']=='expired' for e in v['events']))
 def test_name_only_and_explicit_expiry(self):
  x=row('');x['status']='expired';x['expired']='2026-03-04';self.store.import_report({'source':'author','rows':[x]});v=self.store.view('author');self.assertEqual(v['rows'][0]['expired'],'2026-03-04');self.assertEqual(v['events'],[])
 def test_dates_and_status(self):
  x=row();x['status']='expired';x['expired']='2026-03-04T11:22:00+05:00';self.store.import_report({'source':'author','rows':[x]});self.assertTrue(any(e['kind']=='expired' and e['reported']==x['expired'] for e in self.store.view('author')['events']));self.assertEqual(report_date('29.02.2024'),'29.02.2024');
  for bad in ['29.02.2023','2026-01-02T99:30','2026-02-31','yesterday']:
   with self.assertRaises(ValueError):report_date(bad)
 def test_anonymous_report(self):
  self.store.import_report({'source':'anonymous','rows':[{'status':'expired','expired':'2026-03-04'}]});v=self.store.view('anonymous');self.assertEqual(v['counts']['expired'],1);self.assertEqual(v['rows'][0]['name'],'');self.assertEqual(v['events'],[])
 def test_no_private_and_limits(self):
  for key,val in [('name','x@example.invalid'),('id','4111111111111111'),('email','x@y'),('status','guessed'),('plan','guess')]:
   x=row();x[key]=val
   with self.assertRaises(ValueError):validate_report({'source':'author','rows':[x]})
  with self.assertRaises(ValueError):validate_report({'source':'x@y','rows':[row()]})
  with self.assertRaises(ValueError):validate_report({'source':'author','rows':[row()]*2001})
  self.assertEqual(csv_safe('  =1+1'),"'  =1+1")
 def test_source_isolated_and_restart(self):
  for src in ('a','b'):self.store.import_report({'source':src,'rows':[row()]})
  store=BoostyReports(History(self.path/'history.sqlite3'));self.assertEqual(set(store.view('a')['sources']),{'a','b'});self.assertEqual(len(store.view('b')['events']),2)
 def test_migration_and_http(self):
  cfg=self.path/'settings.json';cfg.write_text(json.dumps({'vk':{'enabled':True,'client_id':'old','channel':'legacy','active_key':'old'}}));s=Service(self.path,start=False);self.assertFalse(s.settings['vk']['enabled']);self.assertEqual(s.settings['vk']['client_id'],'old');s.history.commit('vk',{'key':'old','account':'legacy','total':123});self.assertNotIn('vk',s.active());self.assertNotIn('old',str(s.state()['events']));self.assertEqual(s.history.view({'vk':'old'})[0]['vk']['total'],123)
  server=LocalServer(('127.0.0.1',0),s);thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start();base=f'http://127.0.0.1:{server.server_port}'
  def post(p,body):return json.load(urllib.request.urlopen(urllib.request.Request(base+p,data=json.dumps(body).encode(),headers={'Content-Type':'application/json','X-Audience-CSRF':s.csrf}),timeout=2))
  try:
   self.assertTrue(post('/api/boosty/import',{'source':'author','rows':[row()]})['ok']);self.assertEqual(s.state()['boosty_report']['rows'][0]['name'],'PublicAlias');self.assertTrue(s.settings['boosty']['enabled'])
   with self.assertRaises(urllib.error.HTTPError):post('/api/vk/connect',{})
   with patch('app.webbrowser.open',return_value=True) as opened:
    self.assertTrue(post('/api/open-registration',{'platform':'boosty','url':'https://evil.invalid'})['ok']);opened.assert_called_once_with('https://boosty.to/',new=2)
   self.assertIn('PublicAlias',urllib.request.urlopen(base+'/api/boosty.csv').read().decode('utf-8-sig'))
  finally:server.shutdown();server.server_close();thread.join(2);s.close()
if __name__=='__main__':unittest.main()
