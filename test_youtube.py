import datetime as dt, hashlib,base64,json,sqlite3,tempfile,time,threading,unittest,urllib.parse,urllib.request,urllib.error
from pathlib import Path
from unittest.mock import patch
from core import APIError,History,youtube_snapshot,YOUTUBE_SCOPES,UTC
from app import Service,LocalServer,YT_CALLBACK
from test_monitor import Mock,TS,T2,T3

DATE=dt.date(2026,12,23)
def channel(hidden=False,id='UC-own',title='Own channel'):
    return {'items':[{'id':id,'snippet':{'title':title},'statistics':{'hiddenSubscriberCount':hidden,**({} if hidden else {'subscriberCount':'1230'})}}]}
def row(i):return {'snippet':{'publishedAt':'2026-12-22T12:00:00Z'},'subscriberSnippet':{'channelId':'UC'+str(i),'title':'Viewer '+str(i)}}
def page(rows,cursor=None):return {'items':rows,**({'nextPageToken':cursor} if cursor else {})}
def daily(rows=None):return {'columnHeaders':[{'name':'day'},{'name':'subscribersGained'},{'name':'subscribersLost'}],**({'rows':rows} if rows is not None else {})}
def aggregate(rows=None):return {'columnHeaders':[{'name':'subscribersGained'},{'name':'subscribersLost'}],**({'rows':rows} if rows is not None else {})}
def snapshot(id='UC-own',name='own',followers=None):return {'key':id,'account':name,'total':1230,'count_hidden':False,'public_count':len(followers or []),'capped':False,'followers':followers or [],'analytics_days':[{'date':'2026-12-22','gained':2,'lost':1}],'window_start':'2026-11-23','window_end':'2026-12-22','gained':2,'lost':1}

class YouTubeProvider(unittest.TestCase):
    def test_paginated_public_names_and_official_aggregate(self):
        m=Mock(channel(),page([row(i) for i in range(50)],'next'),page([row(50)]),daily([['2026-12-21',2,3],['2026-12-22',4,1]]),aggregate([[7,6]]));s=youtube_snapshot(m,'yt-access',DATE)
        self.assertEqual(len(s['followers']),51);self.assertEqual((s['total'],s['gained'],s['lost']),(1230,7,6));self.assertEqual(s['followers'][0]['followed_at'],'2026-12-22T12:00:00Z');self.assertEqual(len(s['analytics_days']),2);self.assertNotEqual(s['gained'],sum(r['gained'] for r in s['analytics_days']))
        self.assertIn('mySubscribers=true',m.calls[1][0]);self.assertIn('pageToken=next',m.calls[2][0]);self.assertEqual(urllib.parse.parse_qs(urllib.parse.urlsplit(m.calls[3][0]).query)['dimensions'],['day']);self.assertNotIn('dimensions=',m.calls[4][0]);self.assertTrue(all('yt-access' not in x[0] for x in m.calls))
    def test_public_cap(self):
        pages=[page([row(i) for i in range(50*n,50*(n+1))],str(n)) for n in range(20)]
        s=youtube_snapshot(Mock(channel(),*pages,daily(),aggregate()),'secret',DATE);self.assertEqual(len(s['followers']),1000);self.assertTrue(s['capped']);self.assertIsNone(s['gained']);self.assertEqual(s['analytics_days'],[])
    def test_hidden_not_zero_missing_days(self):
        s=youtube_snapshot(Mock(channel(True),page([]),daily([['2026-12-21',0,0]]),aggregate()),'token',DATE);self.assertIsNone(s['total']);self.assertTrue(s['count_hidden']);self.assertEqual(len(s['analytics_days']),1);self.assertIsNone(s['lost'])
    def test_api_errors_and_duplicates(self):
        for responses in [(channel(),page([row(1)],'x'),page([row(1)]),),(channel(),page([row(1)],'x'),APIError('quota',3600)),(channel(),page([]),daily([['2026-12-22',-1,2]])),(channel(),page([]),daily(),aggregate([[True,1]])),({'items':[]},)]:
            with self.subTest(responses=responses),self.assertRaises(APIError):youtube_snapshot(Mock(*responses),'secret',DATE)

class YouTubeService(unittest.TestCase):
    def setUp(self):self.tmp=tempfile.TemporaryDirectory();self.dir=Path(self.tmp.name);self.s=Service(self.dir,http=Mock(),start=False)
    def tearDown(self):self.s.close();self.tmp.cleanup()
    def setup_credentials(self):
        self.s.apply_settings({'youtube':{'client_id':'123.apps.googleusercontent.com','client_secret':'GOCSPX-test-secret','enabled':True}})
        self.s.tokens.set('youtube',{'token':'yt-fake-token','refresh':'yt-fake-refresh','client_secret':'GOCSPX-test-secret','expires':time.time()+600})
    def test_old_settings_and_db_migration(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);(p/'settings.json').write_text(json.dumps({'language':'en','theme':'ocean','interval':600,'twitch':{'enabled':True,'client_id':'abc','channel':'old','active_key':'42'},'vk':{'enabled':False,'channel':'vk','client_id':'vk','active_key':'vk'}}));db=sqlite3.connect(p/'history.sqlite3');db.execute('CREATE TABLE snapshots(platform TEXT,key TEXT,account TEXT,total INTEGER,checked TEXT,PRIMARY KEY(platform,key))');db.execute('INSERT INTO snapshots VALUES(?,?,?,?,?)',('twitch','42','old',9,TS));db.commit();db.close();r=Service(p,http=Mock(),start=False);st=r.state();self.assertEqual(st['platforms']['twitch']['total'],9);self.assertEqual(st['settings']['theme'],'ocean');self.assertFalse(st['settings']['youtube']['enabled']);self.assertEqual((st['settings']['font_family'],st['settings']['font_scale']),('system',100));r.close()
    def test_fonts_persist_validate_demo(self):
        self.s.apply_settings({'font_family':'verdana','font_scale':140});r=Service(self.dir,http=Mock(),start=False);self.assertEqual((r.state()['settings']['font_family'],r.state()['settings']['font_scale']),('verdana',140));r.close()
        for data in ({'font_scale':500},{'font_family':'https://font.example'},{'font_family':'serif; url(evil)' }):
            with self.assertRaises(ValueError):self.s.apply_settings(data)
    def test_pkce_query_and_one_use(self):
        self.setup_credentials();u=self.s.youtube_connect();q=dict(urllib.parse.parse_qsl(urllib.parse.urlsplit(u).query));saved=self.s.youtube_state.copy();self.assertEqual(q['redirect_uri'],YT_CALLBACK);self.assertEqual(q['code_challenge_method'],'S256');self.assertEqual(q['code_challenge'],base64.urlsafe_b64encode(hashlib.sha256(saved['verifier'].encode()).digest()).decode().rstrip('='));self.assertEqual(set(q['scope'].split()),set(YOUTUBE_SCOPES));self.assertEqual(q['access_type'],'offline');self.assertNotIn(saved['verifier'],u);self.assertNotIn('GOCSPX-test-secret',u)
        with self.assertRaises(ValueError):self.s.youtube_callback({'state':'bad','code':'code-test'})
        with patch('threading.Thread') as thread:
            self.assertTrue(self.s.youtube_callback({'state':q['state'],'code':'code-test'}));thread.assert_called_once()
        with self.assertRaises(ValueError):self.s.youtube_callback({'state':q['state'],'code':'code-test'})
    def test_exchange_clears_previous_and_secret_not_readable(self):
        self.setup_credentials();self.s.history.commit_youtube(snapshot('UC-old',followers=[{'name':'Previous account','id':'P','followed_at':TS}]));self.s.settings['youtube']['active_key']='UC-old';self.s.youtube_connect();saved=self.s.youtube_state.copy();m=Mock({'access_token':'new-access','refresh_token':'new-refresh','scope':' '.join(YOUTUBE_SCOPES),'expires_in':3600});self.s.http=m;self.s._youtube_exchange(saved,'auth-code','GOCSPX-test-secret');st=self.s.state();self.assertEqual(st['youtube_oauth']['status'],'success');self.assertEqual(st['youtube_followers'],[]);self.assertIsNone(self.s.history.view_youtube('UC-old'));self.assertNotIn('new-access',json.dumps(st));self.assertNotIn('GOCSPX-test-secret',json.dumps(st));self.assertNotIn('GOCSPX-test-secret',self.s.path.read_text());self.assertEqual(m.calls[0][2]['code_verifier'],saved['verifier']);self.assertEqual(m.calls[0][2]['redirect_uri'],YT_CALLBACK)
    def test_old_oauth_attempt_ignored(self):
        self.setup_credentials();self.s.youtube_connect();old=self.s.youtube_state.copy();self.s.youtube_connect();self.s.http=Mock({'access_token':'wrong','refresh_token':'wrong-refresh','scope':' '.join(YOUTUBE_SCOPES),'expires_in':3600});self.s._youtube_exchange(old,'code','GOCSPX-test-secret');self.assertEqual(self.s.tokens.get('youtube')['token'],'yt-fake-token')
    def test_independent_disable_no_requests_and_clear(self):
        self.setup_credentials();self.s.history.commit_youtube(snapshot());self.s.settings['youtube']['active_key']='UC-own';self.s.apply_settings({'youtube':{'enabled':False}});self.s.poll('youtube');self.assertFalse(self.s.http.calls);self.assertIsNone(self.s.history.view_youtube('UC-own'));self.assertEqual(self.s.state()['platforms']['youtube']['status'],'disabled');self.assertFalse(self.s.state()['settings']['twitch']['enabled'])
    def test_poll_cooldown_and_no_identity_unfollow(self):
        self.setup_credentials();m=Mock(channel(),page([row(1),row(2)]),daily(),aggregate(),channel(),page([row(2)]),daily(),aggregate());self.s.http=m;self.assertEqual(self.s.poll('youtube'),900);self.s.poll('youtube');self.assertEqual(len(m.calls),4);self.s.not_before['youtube']=0;self.s.poll('youtube');st=self.s.state();self.assertEqual(len(st['youtube_followers']),1);self.assertFalse(any(e['platform']=='youtube' for e in st['events']));self.assertEqual(st['platforms']['youtube']['public_count'],1)
    def test_quota_and_partial_no_replace(self):
        self.setup_credentials();self.s.history.commit_youtube(snapshot(followers=[{'name':'Visible public','id':'P','followed_at':TS}]));self.s.settings['youtube']['active_key']='UC-own';m=Mock(channel(),APIError('quota',3600));self.s.http=m;self.assertEqual(self.s.poll('youtube'),3600);self.assertGreater(self.s.poll('youtube'),3500);self.assertEqual(len(m.calls),2);self.assertEqual(len(self.s.state()['youtube_followers']),1);self.assertEqual(self.s.state()['platforms']['youtube']['status'],'error')
    def test_refresh_and_revoked_token_purge(self):
        self.setup_credentials();self.s.tokens.set('youtube',{'token':'expired','refresh':'old-refresh','client_secret':'GOCSPX-test-secret','expires':1});m=Mock({'access_token':'new','expires_in':3600},channel(),page([]),daily(),aggregate());self.s.http=m;self.s.poll('youtube');self.assertEqual(self.s.tokens.get('youtube')['token'],'new');self.assertEqual(m.calls[0][2]['refresh_token'],'old-refresh');self.s.not_before['youtube']=0;self.s.http=Mock(APIError('authorization'),APIError('authorization'));self.s.poll('youtube');self.assertIsNone(self.s.history.view_youtube('UC-own'));self.assertFalse(self.s.state()['settings']['youtube']['has_token'])
    def test_revoke_local_delete_even_network_error(self):
        for fail in (False,True):
            self.setup_credentials();self.s.history.commit_youtube(snapshot());self.s.settings['youtube']['active_key']='UC-own'
            class Revoke(Mock):
                def revoke_google(inner,token):
                    inner.calls.append(token)
                    if fail:raise APIError('network')
            m=Revoke();self.s.http=m;self.s.logout('youtube');self.assertEqual(m.calls,['yt-fake-refresh']);self.assertFalse(self.s.state()['settings']['youtube']['has_token']);self.assertIsNone(self.s.history.view_youtube('UC-own'));self.assertEqual(self.s.state()['youtube_oauth']['status'],'error' if fail else 'success')
    def test_expired_cache_purge_on_startup_and_view(self):
        expired=(dt.datetime.now(UTC)-dt.timedelta(days=31)).isoformat();self.s.history.commit_youtube(snapshot(),expired);self.s.settings['youtube']['active_key']='UC-own';self.s.save();r=Service(self.dir,http=Mock(),start=False);self.assertEqual(r.state()['youtube_followers'],[]);self.assertIsNone(r.history.view_youtube('UC-own'));r.close()
        self.s.history.commit_youtube(snapshot(),expired);self.assertIsNone(self.s.history.view_youtube('UC-own'))
    def test_secret_change_clears_data(self):
        self.setup_credentials();self.s.history.commit_youtube(snapshot());self.s.settings['youtube']['active_key']='UC-own';self.s.apply_settings({'youtube':{'client_secret':'GOCSPX-new-secret'}});self.assertIsNone(self.s.history.view_youtube('UC-own'));self.assertFalse(self.s.state()['settings']['youtube']['has_token']);self.assertTrue(self.s.state()['settings']['youtube']['has_secret'])
    def test_callback_and_csv_http(self):
        self.setup_credentials();self.s.history.commit_youtube(snapshot(followers=[{'name':'=unsafe formula','id':'P','followed_at':TS}]));self.s.settings['youtube']['active_key']='UC-own';self.s.youtube_connect();saved=self.s.youtube_state.copy();server=LocalServer(('127.0.0.1',0),self.s);t=threading.Thread(target=server.serve_forever,daemon=True);t.start();url=f'http://127.0.0.1:{server.server_port}'
        try:
            self.assertIn(b"'=unsafe formula",urllib.request.urlopen(url+'/api/youtube-followers.csv').read());self.assertIn(b'2026-12-22,2,1',urllib.request.urlopen(url+'/api/youtube-analytics.csv').read());self.assertIn(b'Google security permissions',urllib.request.urlopen(url+'/privacy').read())
            with patch.object(self.s,'_youtube_exchange') as ex:
                resp=urllib.request.urlopen(url+'/oauth/youtube/callback?'+urllib.parse.urlencode({'state':saved['state'],'code':'example-code'}));self.assertTrue(resp.url.endswith('/oauth/youtube/result?ok=1'));self.assertNotIn('example-code',resp.url);self.assertIn(b'Authorization is being checked',resp.read());time.sleep(.03);ex.assert_called_once()
            resp=urllib.request.urlopen(url+'/oauth/youtube/callback?state=bad&code=example-code');self.assertTrue(resp.url.endswith('/oauth/youtube/result?ok=0'))
        finally:server.shutdown();server.server_close();t.join()
if __name__=='__main__':unittest.main(verbosity=2)
