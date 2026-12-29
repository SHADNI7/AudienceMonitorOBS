import json,tempfile,unittest,os,time,threading,urllib.request,urllib.error
from pathlib import Path
from unittest.mock import patch
from core import History
from boosty_unsubscribe import UnsubscribeReports,UnsubscribeWatch,csv_rows,report_url,statistics_url,HEADER,channel_key
from app import Service,LocalServer
HEADER_RAW=(','.join(HEADER)+'\n').encode()
def csv(data='1,SameName,one@example.invalid,99,99,2026-01-02,2026-02-02,reported reason,Gold\n'):
 return HEADER_RAW+data.encode()
class UnsubTests(unittest.TestCase):
 def setUp(self):self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name);self.store=UnsubscribeReports(History(self.root/'history.sqlite3'))
 def tearDown(self):self.tmp.cleanup()
 def test_header_only_preserves(self):
  self.assertEqual(csv_rows(HEADER_RAW),[]);self.store.import_report('a',csv_rows(csv()));self.store.import_report('a',[]);v=self.store.view('a');self.assertEqual(v['latest_count'],0);self.assertEqual(v['history_count'],1)
 def test_distinct_names_dedup_privacy(self):
  first=csv_rows(csv('1,Same,one@example.invalid,0,0,2026-01-02,2026-03-04T12:30:00+05:00,Reason,Gold\n2,Same,two@example.invalid,0,0,2026-01-02,2026-03-04T12:30:00+05:00,Reason,Gold\n'))
  self.assertEqual(self.store.import_report('a',first)['added'],2);self.assertTrue(self.store.import_report('a',list(reversed(first)))['duplicate']);self.store.import_report('a',first[:1]);v=self.store.view('a');self.assertEqual(v['history_count'],2);self.assertEqual(v['latest_count'],1);self.assertEqual(v['rows'][0]['end_date'],'2026-03-04T12:30:00+05:00');self.assertNotIn('@',json.dumps(v));self.assertEqual(v['reasons'][0]['count'],2)
  for p in self.root.glob('history.sqlite3*'):self.assertNotIn(b'example.invalid',p.read_bytes())
 def test_header_delimiters_and_unknown_reason(self):
  raw=('\ufeff'+';'.join(HEADER)+'\r\n1;N;;0;0;01.02.26;2026-03-04;неизвестно;уровень\r\n').encode();r=csv_rows(raw);self.store.import_report('a',r);v=self.store.view('a');self.assertEqual(v['rows'][0]['start_date'],'01.02.26');self.assertEqual(v['rows'][0]['reason'],'неизвестно');self.assertEqual(csv_rows(('\t'.join(HEADER)+'\n').encode()),[])
  with self.assertRaises(ValueError):csv_rows(b'index,name\n1,N\n')
 def test_slug_url(self):
  self.assertEqual(report_url('other_channel-1'),'https://boosty.to/other_channel-1/blog/statistics/unsubscribes/export?dataType=unsubscribe_reasons');self.assertEqual(statistics_url('other_channel-1'),'https://boosty.to/other_channel-1/blog/statistics')
  for bad in ['https://evil','a/b','a?x','a%2f','..','a..b',' a','a#x','a\\b','a\n']:
   with self.assertRaises(ValueError):report_url(bad)
 def test_watch_stable_and_restart(self):
  folder=self.root/'downloads';folder.mkdir();(folder/'private.csv').write_bytes(csv());old=folder/'stat-unsubscribe_reasons-old.csv';old.write_bytes(csv());cutoff=time.time_ns();time.sleep(.002);p=folder/'stat-unsubscribe_reasons (1).csv';p.write_bytes(csv());tmp=folder/'stat-unsubscribe_reasons.csv.crdownload';tmp.write_bytes(csv());clock=[0.];w=UnsubscribeWatch();fn=lambda source,rows:self.store.import_report(source,rows,update_duplicate=False)
  self.assertEqual(w.poll(folder,'a',fn,clock=lambda:clock[0],since_ns=cutoff)['imports'],0);clock[0]=4;self.assertEqual(w.poll(folder,'a',fn,clock=lambda:clock[0],since_ns=cutoff)['added'],1);self.assertEqual(self.store.view('a')['history_count'],1);self.assertEqual(w.poll(folder,'a',fn,clock=lambda:clock[0],since_ns=cutoff)['imports'],0)
  new=UnsubscribeWatch();new.poll(folder,'a',fn,clock=lambda:clock[0],since_ns=cutoff);clock[0]=8;self.assertEqual(new.poll(folder,'a',fn,clock=lambda:clock[0],since_ns=cutoff)['added'],0);self.assertEqual(self.store.view('a')['history_count'],1)
 def test_binding_switch_isolation_and_http_confirmation(self):
  s=Service(self.root/'service',start=False);folder=self.root/'downloads';folder.mkdir();s.bind_boosty_channel('first');s.import_unsubscribe('first',csv_rows(csv()));s.configure_watch({'enabled':True,'folder':str(folder),'source':'first'});self.assertTrue(s.settings['boosty_watch']['enabled']);s.bind_boosty_channel('second');self.assertFalse(s.settings['boosty_watch']['enabled']);self.assertEqual(s.settings['boosty_watch']['folder'],'');self.assertIsNone(s.state()['boosty_bound']['unsubscribe']['latest_count']);self.assertEqual(s.unsubs.view(channel_key('first'))['history_count'],1)
  with self.assertRaises(ValueError):s.import_unsubscribe('first',csv_rows(csv()))
  with self.assertRaises(ValueError):s.configure_watch({'enabled':True,'folder':str(folder),'source':'first'})
  server=LocalServer(('127.0.0.1',0),s);thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start();base=f'http://127.0.0.1:{server.server_port}'
  def post(p,body):return json.load(urllib.request.urlopen(urllib.request.Request(base+p,data=json.dumps(body).encode(),headers={'Content-Type':'application/json','X-Audience-CSRF':s.csrf}),timeout=2))
  try:
   with patch('app.webbrowser.open',return_value=True) as opened:
    with self.assertRaises(urllib.error.HTTPError):post('/api/boosty/unsubscribe/download',{'slug':'evil','confirm':False})
    with self.assertRaises(urllib.error.HTTPError):post('/api/boosty/unsubscribe/download',{'slug':'a/b','confirm':True})
    opened.assert_not_called();self.assertTrue(post('/api/boosty/unsubscribe/download',{'slug':'third','confirm':True})['ok']);opened.assert_called_with(report_url('third'),new=2);post('/api/boosty/statistics',{});opened.assert_called_with(statistics_url('third'),new=2)
   post('/api/boosty/unsubscribe/import',{'source':'third','rows':csv_rows(csv())});self.assertEqual(s.state()['boosty_bound']['unsubscribe']['history_count'],1);export=urllib.request.urlopen(base+'/api/boosty-unsubscribe.csv').read().decode('utf-8-sig');self.assertIn('SameName',export);self.assertNotIn('@',export);self.assertNotIn('event_key',export)
  finally:server.shutdown();server.server_close();thread.join(2);s.close()
if __name__=='__main__':unittest.main()
