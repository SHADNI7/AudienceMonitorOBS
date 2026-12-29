import tempfile,unittest,json
from pathlib import Path
from unittest.mock import patch
from app import Service,CHECK_INTERVALS,check_interval
from core import APIError
from test_youtube import snapshot
class TestIntervals(unittest.TestCase):
 def setUp(self):
  self.temp=tempfile.TemporaryDirectory();self.dir=Path(self.temp.name);self.s=Service(self.dir,start=False)
 def tearDown(self):self.s.close();self.temp.cleanup()
 def configure(self,p):
  self.s.settings[p]['enabled']=True;self.s.settings[p]['client_id']='client';self.s.settings[p]['channel']='owner'
  self.s.tokens.set(p,{'token':'synthetic-token'})
 def test_validation_and_restart(self):
  self.assertEqual(CHECK_INTERVALS,(120,300,600,900,1800,3600,7200))
  for value in CHECK_INTERVALS:
   self.s.apply_settings({'interval':value});r=Service(self.dir,start=False)
   try:self.assertEqual(r.settings['interval'],value);self.assertEqual(json.loads(r.path.read_text())['interval'],value)
   finally:r.close()
  for v in (0,-1,1801,1800.0,7201,'3600',True,None):
   with self.assertRaises(ValueError):self.s.apply_settings({'interval':v})
  self.assertEqual(self.s.settings['interval'],7200)
 def test_actual_scheduled_twitch_youtube(self):
  for p,fn,snap in [('twitch','app.twitch_snapshot',{'key':'42','account':'owner','total':0,'followers':{}}),('youtube','app.youtube_snapshot',snapshot())]:
   self.configure(p)
   for interval in (1800,3600,7200):
    self.s.apply_settings({'interval':interval});self.s.last_completed[p]=None;self.s.not_before[p]=0
    with patch(fn,return_value=snap) as provider,patch('app.time.monotonic',return_value=10000) as clock:
     self.assertEqual(self.s.poll(p,scheduled=True),interval)
     self.assertEqual(provider.call_count,1)
     clock.return_value=10000+interval-1
     self.assertEqual(self.s.poll(p,scheduled=True),1)
     self.assertEqual(provider.call_count,1)
     clock.return_value=10000+interval
     self.assertEqual(self.s.poll(p,scheduled=True),interval)
     self.assertEqual(provider.call_count,2)
 def test_interval_change_no_extra_request_and_manual(self):
  self.configure('twitch');self.s.apply_settings({'interval':120});self.s.watch_wake.clear()
  snap={'key':'42','account':'owner','total':0,'followers':{}}
  with patch('app.twitch_snapshot',return_value=snap) as provider,patch('app.time.monotonic',return_value=10000) as clock:
   self.assertEqual(self.s.poll('twitch',scheduled=True),120)
   clock.return_value=10060;self.s.apply_settings({'interval':3600})
   self.assertEqual(self.s.poll('twitch',scheduled=True),3540);self.assertEqual(provider.call_count,1)
   self.assertFalse(self.s.watch_wake.is_set())
   self.s.refresh('twitch');self.assertEqual(self.s.poll('twitch',scheduled=True),3600);self.assertEqual(provider.call_count,2)
   clock.return_value=10070;self.s.refresh('twitch');self.assertEqual(self.s.poll('twitch',scheduled=True),20);self.assertEqual(provider.call_count,2)
   clock.return_value=10090;self.assertEqual(self.s.poll('twitch',scheduled=True),3600);self.assertEqual(provider.call_count,3)
 def test_youtube_minimum_and_api_retry(self):
  self.configure('youtube');self.s.apply_settings({'interval':120})
  with patch('app.youtube_snapshot',return_value=snapshot()) as provider,patch('app.time.monotonic',return_value=10000) as clock:
   self.assertEqual(self.s.poll('youtube',scheduled=True),900);clock.return_value=10030;self.s.refresh('youtube')
   self.assertEqual(self.s.poll('youtube',scheduled=True),870);self.assertEqual(provider.call_count,1)
  self.configure('twitch');self.s.apply_settings({'interval':1800});self.s.not_before['twitch']=0
  with patch('app.twitch_snapshot',side_effect=APIError('rate_limit',5000)) as provider,patch('app.time.monotonic',return_value=10000) as clock:
   self.assertEqual(self.s.poll('twitch',scheduled=True),5000);clock.return_value=11000;self.s.refresh('twitch')
   self.assertEqual(self.s.poll('twitch',scheduled=True),4000);self.assertEqual(provider.call_count,1)
if __name__=='__main__':unittest.main()
