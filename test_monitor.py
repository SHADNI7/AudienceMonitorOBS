import json, tempfile, threading, time, unittest, urllib.request, urllib.error, urllib.parse
from pathlib import Path
from unittest.mock import patch
from core import APIError,History,twitch_snapshot,vk_snapshot
from app import Service,LocalServer,Secrets,PORT,CALLBACK

TS='2026-12-23T12:00:00Z'; T2='2026-12-23T12:05:00Z'; T3='2026-12-23T12:10:00Z'; T4='2026-12-23T12:15:00Z'
def follower(i,name=None,followed=TS):return {'user_id':str(i),'user_name':name or 'User'+str(i),'user_login':(name or 'User'+str(i)).lower(),'followed_at':followed}
def validated():return {'client_id':'client','scopes':['moderator:read:followers'],'user_id':'42','login':'owner'}
def page(rows,total,cursor=''):return {'data':rows,'total':total,'pagination':{'cursor':cursor} if cursor else {}}
class Mock:
    def __init__(self,*responses):self.responses=list(responses);self.calls=[]
    def request(self,url,headers=None,form=None):
        self.calls.append((url,headers,form))
        if not self.responses:raise AssertionError('unexpected request')
        r=self.responses.pop(0)
        if isinstance(r,Exception):raise r
        return r
class ProviderTests(unittest.TestCase):
    def test_pagination(self):
        m=Mock(validated(),page([follower(i) for i in range(100)],101,'next'),page([follower(100)],101))
        snap=twitch_snapshot(m,'client','token','owner'); self.assertEqual(len(snap['followers']),101);self.assertEqual(snap['key'],'42');self.assertIn('after=next',m.calls[2][0]);self.assertIn('first=100',m.calls[1][0]);self.assertTrue(all('token' not in x[0] for x in m.calls))
    def test_bad_scope(self):
        for auth in ({**validated(),'scopes':[]},{**validated(),'client_id':'other'},{**validated(),'user_id':None}):
            with self.assertRaises(APIError):twitch_snapshot(Mock(auth),'client','token','owner')
    def test_wrong_owner(self):
        with self.assertRaisesRegex(APIError,'owner_mismatch'):twitch_snapshot(Mock(validated()),'client','token','someoneelse')
    def test_incomplete(self):
        for cases in [(page([],1),),(page([follower(1)],2,'x'),page([],3)),(page([follower(1)],2,'x'),page([follower(1)],2)),(page([follower(1)],3,'x'),page([follower(2)],3,'x')),(page([follower(1)],2,'x'),APIError('network'))]:
            with self.subTest(cases=cases), self.assertRaises(APIError):twitch_snapshot(Mock(validated(),*cases),'client','token')
    def test_valid_zero(self):self.assertEqual(twitch_snapshot(Mock(validated(),page([],0)),'client','token')['total'],0)
    def test_vk_count_only(self):
        m=Mock({'data':{'channel':{'counters':{'subscribers':77}}}}); s=vk_snapshot(m,'secret','my_channel');self.assertEqual(s,{'key':'my_channel','account':'my_channel','total':77});self.assertTrue(m.calls[0][0].endswith('/v1/channel?channel_url=my_channel'));self.assertEqual(m.calls[0][1]['Authorization'],'Bearer secret')
        for invalid in [True,-1,'77',None]:
            with self.assertRaises(APIError):vk_snapshot(Mock({'data':{'channel':{'counters':{'subscribers':invalid}}}}),'secret','c')

class HistoryTests(unittest.TestCase):
    def setUp(self):self.d=tempfile.TemporaryDirectory();self.path=Path(self.d.name)/'history.db';self.h=History(self.path)
    def tearDown(self):self.d.cleanup()
    def commit(self,ids,ts,rename=False,followed=TS):
        rows={str(i):{'id':str(i),'name':'Renamed' if i==1 and rename else 'User'+str(i),'login':'renamed' if i==1 and rename else 'u'+str(i),'followed_at':followed if i==1 else TS} for i in ids};return self.h.commit('twitch',{'key':'42','account':'owner','total':len(rows),'followers':rows},ts)
    def view(self):return self.h.view({'twitch':'42'})
    def test_baseline(self):self.commit([1,2],TS);s,e,f=self.view();self.assertEqual((s['twitch']['total'],len(e),len(f)),(2,0,2))
    def test_confirm_after_restart(self):
        self.commit([1,2],TS);self.commit([1],T2);self.assertEqual(self.view()[0]['twitch']['pending'],1);self.assertFalse(self.view()[1]);self.h=History(self.path);self.commit([1],T3);e=self.view()[1];self.assertEqual(len(e),1);self.assertEqual((e[0]['kind'],e[0]['name'],e[0]['detected_at'],e[0]['previous_seen'],e[0]['detail']),('unfollow','User2',T3,TS,T2));self.commit([1],T4);self.assertEqual(len(self.view()[1]),1)
    def test_transient(self):self.commit([1,2],TS);self.commit([1],T2);self.commit([1,2],T3);self.assertFalse(self.view()[1]);self.assertEqual(self.view()[0]['twitch']['pending'],0)
    def test_rename(self):self.commit([1],TS);self.commit([1],T2,True);e=self.view()[1];self.assertEqual(len(e),1);self.assertEqual(e[0]['kind'],'rename');self.assertEqual(e[0]['name'],'Renamed');self.assertEqual(self.view()[0]['twitch']['gained'],0)
    def test_follow_refollow(self):self.commit([1],TS);self.commit([],T2);self.commit([],T3);self.commit([1,3],T4,followed=T4);s,e,f=self.view();self.assertEqual((s['twitch']['gained'],s['twitch']['lost']),(2,1));self.assertEqual(e[0]['detected_at'],T4)
    def test_followed_at_changed(self):self.commit([1],TS);self.commit([1],T2,followed=T2);e=self.view()[1];self.assertEqual(len(e),1);self.assertEqual((e[0]['kind'],e[0]['followed_at']),('follow',T2))
    def test_vk_net_only(self):
        for n,t in [(100,TS),(104,T2),(104,T3),(102,T4)]:self.h.commit('vk',{'key':'vk','account':'vk','total':n},t)
        s,e,f=self.h.view({'vk':'vk'}); self.assertEqual((s['vk']['gained'],s['vk']['lost'],len(e)),(4,2,2));self.assertTrue(all(r['name']=='' and r['kind']=='delta' for r in e))
    def test_accounts_isolated(self):self.commit([1],TS);self.h.commit('twitch',{'key':'other','account':'other','total':0,'followers':{}},T2);self.assertFalse(self.h.view({'twitch':'other'})[1]);self.assertEqual(len(self.view()[2]),1)

class ServiceTests(unittest.TestCase):
    def setUp(self):self.d=tempfile.TemporaryDirectory();self.s=Service(Path(self.d.name),http=Mock(),start=False)
    def tearDown(self):self.s.close();self.d.cleanup()
    def configure(self):self.s.apply_settings({'twitch':{'enabled':True,'client_id':'client','channel':'owner','token':'tokentokentoken'}})
    def test_disabled_no_api(self):self.s.poll('twitch');self.assertEqual(self.s.http.calls,[]);self.assertEqual(self.s.state()['platforms']['twitch']['status'],'disabled')
    def test_private_secret(self):self.configure();state=json.dumps(self.s.state());self.assertNotIn('tokentokentoken',state);self.assertNotIn('tokentokentoken',self.s.path.read_text());self.assertTrue(self.s.state()['settings']['twitch']['has_token'])
    def test_error_no_mutation(self):
        self.configure();self.s.http=Mock(validated(),page([follower(1)],1));self.s.poll('twitch');self.s.not_before['twitch']=0;self.s.http=Mock(validated(),page([],3));self.s.poll('twitch');st=self.s.state();self.assertEqual(st['platforms']['twitch']['status'],'error');self.assertEqual(st['platforms']['twitch']['total'],1);self.assertEqual(st['events'],[])
    def test_rate_limit_backoff(self):
        self.configure();m=Mock(APIError('rate_limit',600));self.s.http=m;self.assertEqual(self.s.poll('twitch'),600);self.assertGreaterEqual(self.s.poll('twitch'),590);self.assertEqual(len(m.calls),1)
    def test_manual_refresh_debounce(self):
        self.configure();m=Mock(validated(),page([],0));self.s.http=m;self.s.poll('twitch');self.s.poll('twitch');self.assertEqual(len(m.calls),2)
    def test_disable_mid_request(self):
        self.configure();s=self.s
        class Disable(Mock):
            def request(self,*a,**k):
                out=super().request(*a,**k)
                if len(self.calls)==2:s.apply_settings({'twitch':{'enabled':False}})
                return out
        self.s.http=Disable(validated(),page([follower(1)],1));s.poll('twitch');self.assertIsNone(s.state()['platforms']['twitch']['total']);self.assertEqual(s.state()['platforms']['twitch']['status'],'disabled')
    def test_settings_locale_theme_persist(self):
        self.s.apply_settings({'language':'en','theme':'ocean','interval':600});r=Service(Path(self.d.name),http=Mock(),start=False);st=r.state();self.assertEqual((st['settings']['language'],st['settings']['theme'],st['settings']['interval']),('en','ocean',600));self.assertEqual(st['platforms']['vk']['detail'],'Disabled');r.close()
    def test_vk_oauth_state_rejected_and_one_use(self):
        self.s.apply_settings({'vk':{'client_id':'123','channel':'vkuser'}});url=self.s.vk_connect();q=dict(urllib.parse.parse_qsl(urllib.parse.urlsplit(url).query));self.assertEqual(q['redirect_uri'],CALLBACK);self.assertEqual(q['response_type'],'token');self.assertNotIn('secret',url)
        with self.assertRaises(ValueError):self.s.vk_callback({'state':'bad','access_token':'123456789'})
        self.s.vk_callback({'state':q['state'],'access_token':'tokentokentoken','expire_time':str(int(time.time()+600)),'token_type':'bearer'});self.assertTrue(self.s.state()['settings']['vk']['has_token']);self.assertEqual(self.s.state()['vk_oauth']['status'],'success')
        with self.assertRaises(ValueError):self.s.vk_callback({'state':q['state'],'access_token':'123456789'})
    def test_vk_expired_no_api(self):
        self.s.apply_settings({'vk':{'enabled':True,'client_id':'123','channel':'vkuser'}});self.s.tokens.set('vk',{'token':'token','expires':1});self.s.poll('vk');self.assertFalse(self.s.http.calls);self.assertEqual(self.s.state()['platforms']['vk']['status'],'error')
    def test_device_flow(self):
        self.s.apply_settings({'twitch':{'client_id':'client','channel':'owner'}});m=Mock({'device_code':'secret-code','user_code':'ABCD','verification_uri':'https://www.twitch.tv/activate','expires_in':300,'interval':5},APIError('authorization_pending'),{'access_token':'access-value','refresh_token':'refresh-value'},validated());self.s.http=m
        with patch.object(self.s.stop,'wait',return_value=False):self.s._device(self.s.settings['twitch'],self.s.gen['twitch'])
        self.assertEqual(self.s.state()['oauth']['status'],'success');self.assertTrue(self.s.state()['settings']['twitch']['enabled']);self.assertEqual(self.s.tokens.get('twitch')['refresh'],'refresh-value');self.assertNotIn('refresh-value',json.dumps(self.s.state()));self.assertEqual(m.calls[1][2]['grant_type'],'urn:ietf:params:oauth:grant-type:device_code')
    def test_device_refresh_rotation(self):
        self.configure();self.s.tokens.set('twitch',{'token':'old-token','refresh':'old-refresh'});m=Mock(APIError('authorization'),{'access_token':'new-token','refresh_token':'new-refresh'},validated(),page([],0));self.s.http=m;self.s.poll('twitch');self.assertEqual(self.s.tokens.get('twitch'),{'token':'new-token','refresh':'new-refresh'});self.assertEqual(m.calls[1][2]['grant_type'],'refresh_token');self.assertEqual(self.s.state()['platforms']['twitch']['status'],'ok')
    def test_compact_preferences_independent_persisted(self):
        self.s.apply_settings({'twitch':{'enabled':True},'boosty':{'enabled':True},'youtube':{'enabled':False}})
        for event in self.s.wake.values():event.clear()
        generations=dict(self.s.gen);before={p:self.s.settings[p]['enabled'] for p in ('twitch','boosty','youtube')}
        self.s.apply_settings({'compact_mode':True,'compact_cards':['boosty','twitch']})
        self.assertEqual(self.s.settings['compact_cards'],['twitch','boosty']);self.assertTrue(self.s.settings['compact_mode']);self.assertEqual({p:self.s.settings[p]['enabled'] for p in before},before);self.assertEqual(self.s.gen,generations);self.assertFalse(any(e.is_set() for e in self.s.wake.values()))
        self.s.apply_settings({'compact_cards':[]});self.assertEqual(self.s.state()['settings']['compact_cards'],[])
        other=Service(self.s.dir,start=False)
        try:self.assertTrue(other.settings['compact_mode']);self.assertEqual(other.settings['compact_cards'],[]);self.assertTrue(other.settings['twitch']['enabled']);self.assertTrue(other.settings['boosty']['enabled'])
        finally:other.close()
        for bad in ('twitch',['vk'],['twitch','twitch'],[1]):
            with self.assertRaises(ValueError):self.s.apply_settings({'compact_cards':bad})
        with self.assertRaises(ValueError):self.s.apply_settings({'compact_mode':1})
        self.assertEqual(self.s.settings['compact_cards'],[])
    def test_compact_migration_defaults(self):
        self.s.path.write_text(json.dumps({'compact_mode':'invalid','compact_cards':['unknown']}))
        other=Service(self.s.dir,start=False)
        try:self.assertFalse(other.settings['compact_mode']);self.assertEqual(other.settings['compact_cards'],['twitch','boosty','youtube'])
        finally:other.close()
    def test_registration_browser_fixed_allowlist(self):
        server=LocalServer(('127.0.0.1',0),self.s);thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start();url=f'http://127.0.0.1:{server.server_port}'
        def post(body,csrf=True):
            headers={'Content-Type':'application/json','X-Audience-CSRF':self.s.csrf if csrf else 'wrong'}
            return urllib.request.urlopen(urllib.request.Request(url+'/api/open-registration',data=json.dumps(body).encode(),headers=headers),timeout=2)
        try:
            with patch('app.webbrowser.open',return_value=True) as opened:
                for platform,expected in [('twitch','https://dev.twitch.tv/console/apps'),('boosty','https://boosty.to/'),('youtube','https://console.cloud.google.com/apis/library')]:
                    with post({'platform':platform,'url':'https://evil.invalid'}) as response:self.assertTrue(json.load(response)['ok'])
                    opened.assert_called_with(expected,new=2)
                with self.assertRaises(urllib.error.HTTPError):post({'platform':'https://evil.invalid'})
                with self.assertRaises(urllib.error.HTTPError):post({'platform':'twitch'},False)
                self.assertEqual(opened.call_count,3)
                self.s.demo=True
                with self.assertRaises(urllib.error.HTTPError):post({'platform':'twitch'})
                self.assertEqual(opened.call_count,3)
        finally:server.shutdown();server.server_close();thread.join(2)
    def test_local_http_csrf_host_origin(self):
        server=LocalServer(('127.0.0.1',0),self.s);t=threading.Thread(target=server.serve_forever,daemon=True);t.start();url=f'http://127.0.0.1:{server.server_port}'
        def req(path,data=None,headers=None):
            return urllib.request.urlopen(urllib.request.Request(url+path,data=json.dumps(data).encode() if data is not None else None,headers=headers or {}),timeout=3)
        try:
            with req('/api/state') as r:st=json.load(r);self.assertEqual(r.headers['Cache-Control'],'no-store')
            with self.assertRaises(urllib.error.HTTPError) as e:req('/api/state',headers={'Host':'evil.test'});self.assertEqual(e.exception.code,403)
            with self.assertRaises(urllib.error.HTTPError):req('/api/settings',{'language':'en'},{'Content-Type':'application/json'})
            with self.assertRaises(urllib.error.HTTPError):req('/api/settings',{'language':'en'},{'Content-Type':'application/json','X-Audience-CSRF':st['csrf'],'Origin':'http://evil.test'})
            with req('/api/settings',{'language':'en'},{'Content-Type':'application/json','X-Audience-CSRF':st['csrf'],'Origin':url}) as r:self.assertTrue(json.load(r)['ok'])
            with req('/api/export.csv') as r:self.assertEqual(r.read()[:3],b'\xef\xbb\xbf')
            with self.assertRaises(urllib.error.HTTPError) as gone:req('/oauth/vk/callback')
            self.assertEqual(gone.exception.code,410);gone.exception.close()
        finally:server.shutdown();server.server_close();t.join()
if __name__=='__main__':unittest.main(verbosity=2)
