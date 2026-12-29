"""Local-only OBS browser dock. Standard library; Windows tokens encrypted with DPAPI."""
from __future__ import annotations
import argparse, base64, copy, csv, ctypes, datetime as dt, hashlib, html, io, json, os, re, secrets, sqlite3, socket, sys, threading, time, urllib.parse, webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
sys.dont_write_bytecode=True
from boosty_report import BoostyReports,csv_safe
from boosty_unsubscribe import UnsubscribeReports,UnsubscribeWatch,WATCH_SECONDS,report_url,statistics_url,channel_key,valid_slug,safe_source,choose_folder
from obs_dock import checked_path,DockError
from core import APIError, HTTP, History, now, twitch_snapshot, vk_snapshot, youtube_snapshot, YOUTUBE_SCOPES

BASE=Path(__file__).resolve().parent
from port_state import LIVE_PORT,DEMO_PORT,candidates,valid_port,read_port,write_port,data_dir,service_lock
PORT=18765
CALLBACK=f'http://127.0.0.1:{PORT}/oauth/vk/callback'
YT_CALLBACK=f'http://127.0.0.1:{PORT}/oauth/youtube/callback'
PLATFORMS=('twitch','vk','youtube')
CHECK_INTERVALS=(120,300,600,900,1800,3600,7200)
def check_interval(seconds,platform):return max(seconds,900) if platform=='youtube' else seconds
FONT_FAMILIES=('system','segoe','arial','verdana','tahoma','trebuchet','mono')
FONT_SCALES=(85,90,100,110,120,130,140)
COMPACT_CARDS=('twitch','boosty','youtube')
def normalize_compact_cards(value):
    if not isinstance(value,list) or len(value)>len(COMPACT_CARDS) or any(not isinstance(p,str) or p not in COMPACT_CARDS for p in value) or len(value)!=len(set(value)):raise ValueError('invalid compact card selection')
    return [p for p in COMPACT_CARDS if p in value]
DEFAULT={'language':'ru','theme':'midnight','interval':300,'font_family':'system','font_scale':100,'compact_mode':False,'compact_cards':list(COMPACT_CARDS),'twitch':{'enabled':False,'client_id':'','channel':'','active_key':''},'vk':{'enabled':False,'client_id':'','channel':'','active_key':''},'youtube':{'enabled':False,'client_id':'','channel':'','active_key':''},'boosty':{'enabled':False,'source':''},'boosty_unsub':{'source':'','slug':''},'boosty_watch':{'enabled':False,'folder':'','source':'','since_ns':0}}
THEMES=('midnight','graphite','light','ocean','neon')
DETAIL={
 'disabled':('Отключено','Disabled'),'unconfigured':('Подключите аккаунт и укажите канал','Connect your account and enter the channel'),
 'checking':('Проверка API…','Checking API…'),'waiting':('Пауза перед следующим запросом API','Waiting before next API request'),'ok':('Последний полный запрос успешен','Last complete scan succeeded'),
 'scope':('Токен не принадлежит этому приложению или нет разрешения moderator:read:followers','Wrong client ID or missing moderator:read:followers scope'),
 'authorization':('Требуется повторный вход: токен истёк или доступ отклонён','Sign in again: token expired or access denied'),
 'owner_mismatch':('Для имён подписчиков войдите владельцем указанного Twitch-канала','Sign in as the specified Twitch channel owner to access follower names'),
 'network':('Сеть недоступна; история не изменена','Network unavailable; history unchanged'),
 'rate_limit':('Лимит API; ожидаем перед следующим запросом','API rate limit; waiting before next request'),
 'inconsistent_snapshot':('Список изменился во время загрузки. Повторим без изменения истории','List changed during pagination. Retrying without changing history'),
 'incomplete_snapshot':('Неполный список, история не изменена','Incomplete list; history unchanged'),
 'invalid_response':('Неожиданный ответ API; история не изменена','Unexpected API response; history unchanged'),
 'page_limit':('Слишком много страниц, список не подтверждён','Too many pages; snapshot not confirmed'),
 'authorization_pending':('Ожидаем подтверждения в браузере','Waiting for browser authorization'),
 'slow_down':('Ожидаем подтверждения в браузере','Waiting for browser authorization'),
 'access_denied':('Доступ отклонён','Access denied'), 'expired_token':('Код истёк; начните вход снова','Device code expired; sign in again'),
 'saved':('Учётные данные сохранены','Credentials saved'), 'secure_storage':('Не удалось безопасно сохранить токен','Could not save credentials securely'),
 'vk_expired':('VK: срок авторизации истёк, войдите снова','VK authorization expired; sign in again'),
 'internal':('Внутренняя ошибка, история не изменена','Internal error; history unchanged'),
 'quota':('Лимит YouTube API; повторим позже','YouTube API quota reached; retrying later'),
 'youtube_permissions':('Проверьте разрешения OAuth и включение YouTube Data API v3 и YouTube Analytics API в Google Cloud','Check OAuth permissions and enable YouTube Data API v3 and YouTube Analytics API in Google Cloud'),
 'youtube_channel':('Войдите в конкретный YouTube-канал (в том числе бренд-аккаунт)','Sign in to a specific YouTube channel (including Brand Account)'),
 'youtube_revoked':('Данные удалены, доступ Google отозван','Local data deleted; Google access revoked'),
 'youtube_revoke_failed':('Локальные данные удалены. Не удалось отозвать доступ Google; отзовите его в настройках безопасности Google','Local data deleted. Google revocation failed; revoke access in Google security settings'),
 'oauth_started':('Подтвердите доступ на официальной странице','Authorize on the official page'),'oauth_cancelled':('Вход отменён','Sign-in cancelled')}

def local_message(code,lang):
    if code.startswith('http_'): return ('HTTP '+code[5:]+': история не изменена' if lang=='ru' else 'HTTP '+code[5:]+': history unchanged')
    return DETAIL.get(code,DETAIL['internal'])[0 if lang=='ru' else 1]

def atomic_json(path,obj):
    tmp=path.with_suffix('.tmp'); tmp.write_text(json.dumps(obj,ensure_ascii=False),encoding='utf-8'); os.replace(tmp,path)

class Secrets:
    def __init__(self,path):
        self.path=path; self.data={}
        if os.name=='nt' and path.exists():
            try:
                self.data=json.loads(self._dpapi(base64.b64decode(path.read_bytes()),False).decode())
                if not isinstance(self.data,dict): self.data={}
            except Exception: self.data={}
    @staticmethod
    def _dpapi(blob,encrypt):
        from ctypes import wintypes
        class BLOB(ctypes.Structure): _fields_=[('cbData',wintypes.DWORD),('pbData',ctypes.POINTER(ctypes.c_ubyte))]
        b=ctypes.create_string_buffer(blob); src=BLOB(len(blob),ctypes.cast(b,ctypes.POINTER(ctypes.c_ubyte))); dst=BLOB()
        crypt=ctypes.WinDLL('crypt32',use_last_error=True); kernel=ctypes.WinDLL('kernel32',use_last_error=True)
        crypt.CryptProtectData.argtypes=[ctypes.POINTER(BLOB),wintypes.LPCWSTR,ctypes.POINTER(BLOB),ctypes.c_void_p,ctypes.c_void_p,wintypes.DWORD,ctypes.POINTER(BLOB)]
        crypt.CryptUnprotectData.argtypes=[ctypes.POINTER(BLOB),ctypes.c_void_p,ctypes.POINTER(BLOB),ctypes.c_void_p,ctypes.c_void_p,wintypes.DWORD,ctypes.POINTER(BLOB)]
        kernel.LocalFree.argtypes=[ctypes.c_void_p]; kernel.LocalFree.restype=ctypes.c_void_p
        fn=crypt.CryptProtectData if encrypt else crypt.CryptUnprotectData
        if not fn(ctypes.byref(src),None,None,None,None,1,ctypes.byref(dst)): raise OSError('DPAPI')
        try: return ctypes.string_at(dst.pbData,dst.cbData)
        finally: kernel.LocalFree(ctypes.cast(dst.pbData,ctypes.c_void_p))
    def get(self,p): return copy.deepcopy(self.data.get(p,{}))
    def set(self,p,entry):
        new=copy.deepcopy(self.data)
        if entry: new[p]=entry
        else: new.pop(p,None)
        if os.name=='nt':
            encrypted=self._dpapi(json.dumps(new).encode(),True)
            tmp=self.path.with_suffix('.tmp'); tmp.write_bytes(base64.b64encode(encrypted)); os.replace(tmp,self.path)
        # On non-Windows no persistence instead of plaintext. Fixture accounts only.
        self.data=new

class Service:
    def __init__(self,directory:Path,http=None,start=True,demo=False):
        directory.mkdir(parents=True,exist_ok=True); self.dir=directory; self.callback_port=PORT; self.path=directory/'settings.json'; self.demo=demo
        self.lock=threading.RLock(); self.wake={p:threading.Event() for p in PLATFORMS}; self.stop=threading.Event(); self.gen={p:0 for p in PLATFORMS}; self.threads=[]
        self.settings=copy.deepcopy(DEFAULT); self.http=http or HTTP(); self.history=History(directory/'history.sqlite3'); self.boosty=BoostyReports(self.history); self.unsubs=UnsubscribeReports(self.history); self.watch=UnsubscribeWatch();self.watch_wake=threading.Event();self.watch_status={'status':'disabled','checked':None}; self.history.purge_youtube(); self.tokens=Secrets(directory/'credentials.dpapi')
        self.not_before={p:0.0 for p in PLATFORMS}; self.last_completed={p:None for p in PLATFORMS}; self.manual_pending=set(); self.csrf=secrets.token_urlsafe(32); self.oauth={'status':'idle'}; self.vk_oauth={'status':'idle'}; self.vk_state=None; self.youtube_oauth={'status':'idle'}; self.youtube_state=None; self.youtube_attempt=None
        self.status={p:{'status':'disabled','code':'disabled','next_check':None,'last_checked':None} for p in PLATFORMS}
        try:
            raw=json.loads(self.path.read_text(encoding='utf-8'))
            for key,allowed in [('language',('ru','en')),('theme',THEMES),('interval',CHECK_INTERVALS),('font_family',FONT_FAMILIES),('font_scale',FONT_SCALES)]:
                if raw.get(key) in allowed and (key!='interval' or type(raw.get(key)) is int):self.settings[key]=raw[key]
            if type(raw.get('compact_mode')) is bool:self.settings['compact_mode']=raw['compact_mode']
            try:
                if 'compact_cards' in raw:self.settings['compact_cards']=normalize_compact_cards(raw['compact_cards'])
            except ValueError:pass # safe default for corrupted/older preferences
            for p in PLATFORMS:
                if isinstance(raw.get(p),dict):
                    for key in ('enabled','client_id','channel','active_key'):
                        if type(raw[p].get(key)) is type(DEFAULT[p][key]): self.settings[p][key]=raw[p][key]
            if isinstance(raw.get('boosty'),dict):
                b=raw['boosty'];self.settings['boosty']={'enabled':b.get('enabled') is True,'source':b.get('source','') if isinstance(b.get('source'),str) and len(b['source'])<=80 else ''}
            if isinstance(raw.get('boosty_unsub'),dict):
                b=raw['boosty_unsub'];source=b.get('source','');slug=b.get('slug','')
                if isinstance(source,str) and source in self.unsubs.view('')['sources']:self.settings['boosty_unsub']['source']=source
                try:self.settings['boosty_unsub']['slug']=valid_slug(slug)
                except ValueError:pass
            if isinstance(raw.get('boosty_watch'),dict):
                w=raw['boosty_watch'];folder=w.get('folder','');source=w.get('source','')
                if isinstance(folder,str) and len(folder)<=1024 and isinstance(source,str):
                    try:
                        since=w.get('since_ns',0);valid=type(since) is int and since>0 and source==self.settings['boosty_unsub']['slug']
                        self.settings['boosty_watch']={'enabled':w.get('enabled') is True and valid,'folder':folder,'source':safe_source(source),'since_ns':since if valid else 0}
                    except ValueError:pass
            # Preserve old VK credentials/history, disable legacy polling on migration.
            if self.settings['vk']['enabled']:
                self.settings['vk']['enabled']=False;self.save()
        except (OSError,ValueError,TypeError): pass
        if demo: self.seed_demo()
        elif start:
            for p in ('twitch','youtube'):
                t=threading.Thread(target=self.worker,args=(p,),daemon=True,name='audience-'+p); self.threads.append(t); t.start()
            t=threading.Thread(target=self.watch_worker,daemon=True,name='boosty-report-watch');self.threads.append(t);t.start()
    def save(self): atomic_json(self.path,self.settings)
    def seed_demo(self):
        self.settings['twitch'].update(enabled=True,channel='demo',active_key='demo',client_id=''); self.settings['vk'].update(enabled=True,channel='demo',active_key='demo');self.settings['youtube'].update(enabled=True,active_key='demo-youtube')
        for p in PLATFORMS: self.status[p]={'status':'ok','code':'ok','next_check':None,'last_checked':None}
        self.settings['boosty']={'enabled':True,'source':'DEMO Boosty'}
        self.boosty.import_report({'source':'DEMO Boosty','rows':[{'id':'synthetic-1','name':'SandTraveler','status':'active','plan':'paid','started':'2026-12-20'},{'id':'synthetic-2','name':'CrystalPalace','status':'autorenew_off','plan':'paid','cancelled':'2026-12-22'},{'id':'synthetic-3','name':'PixelCat','status':'expired','plan':'paid','expired':'2026-12-23'}]})
        self.history.commit_youtube({'key':'demo-youtube','account':'Demo Studio','total':1230,'count_hidden':False,'public_count':3,'capped':False,'followers':[{'id':'d1','name':'DesertFox','followed_at':'2026-12-22T12:00:00Z'},{'id':'d2','name':'GoldenCat','followed_at':'2026-12-21T15:15:00Z'},{'id':'d3','name':'SandTraveler','followed_at':'2026-12-20T08:00:00Z'}],'analytics_days':[{'date':'2026-12-20','gained':6,'lost':1},{'date':'2026-12-21','gained':3,'lost':2},{'date':'2026-12-22','gained':4,'lost':0}],'window_start':'2026-11-23','window_end':'2026-12-22','gained':13,'lost':3})
        with self.history.db() as d:
            if d.execute('SELECT COUNT(*) FROM snapshots').fetchone()[0]: return
        def f(n,i): return {'name':n,'login':n.lower(),'id':str(i),'followed_at':'2026-12-23T09:00:00Z'}
        a={'1':f('SandTraveler',1),'2':f('CrystalPalace',2),'3':f('PixelCat',3)}
        for t,rows in [('2026-12-23T09:05:00Z',a),('2026-12-23T10:00:00Z',{'1':a['1'],'3':a['3'],'4':f('DesertFox',4)}),('2026-12-23T10:05:00Z',{'1':a['1'],'3':a['3'],'4':f('DesertFox',4)})]: self.history.commit('twitch',{'key':'demo','account':'demo','total':len(rows),'followers':rows},t)
        self.history.commit('vk',{'key':'demo','account':'demo','total':215},'2026-12-23T09:00:00Z'); self.history.commit('vk',{'key':'demo','account':'demo','total':218},'2026-12-23T10:04:00Z')
        for p in PLATFORMS: self.status[p]={'status':'ok','code':'ok','next_check':None,'last_checked':None}
    def active(self): return {p:self.settings[p]['active_key'] for p in ('twitch','youtube')}
    def state(self):
        with self.lock:
            if self.vk_state and time.monotonic()>self.vk_state[1]:
                self.vk_state=None;self.vk_oauth={'status':'error','code_detail':'expired_token'}
            if self.youtube_state and time.monotonic()>self.youtube_state['expires']:
                self.youtube_state=None;self.youtube_oauth={'status':'error','code_detail':'expired_token'}
            cfg=copy.deepcopy(self.settings); status=copy.deepcopy(self.status); oauth=copy.deepcopy(self.oauth); vo=copy.deepcopy(self.vk_oauth); yo=copy.deepcopy(self.youtube_oauth); language=cfg['language']; active=self.active()
            for p in PLATFORMS:
                cfg[p].pop('active_key',None); cfg[p]['has_token']=bool(self.tokens.get(p).get('token'))
                if p=='youtube':cfg[p]['has_secret']=bool(self.tokens.get(p).get('client_secret'))
            h,events,followers=self.history.view(active); yt=self.history.view_youtube(active.get('youtube')); yfollowers=[]
            if yt:
                yfollowers=yt.pop('followers',[]);yt.pop('key',None); h['youtube']=yt
            for p in PLATFORMS:
                st=status[p]; st.update({'total':None,'gained':0,'lost':0,'pending':0,'account':'','by_name':p!='vk'});
                if p=='youtube':st.update({'analytics_days':[],'gained':None,'lost':None,'public_count':0,'count_hidden':False,'capped':False,'window_start':None,'window_end':None,'min_interval':900})
                st.update(h.get(p,{})); st['detail']=local_message(st.pop('code'),language)
            report=self.boosty.view(cfg['boosty']['source']); unsub=self.unsubs.view(cfg['boosty_unsub']['source']);
            bound=cfg['boosty_unsub']['slug'];report['bound_match']=bool(bound and report['source']==channel_key(bound));unsub['bound_match']=bool(bound and unsub['source']==channel_key(bound));
            bound_data={}
            if bound:
                key=channel_key(bound);g=report if report['bound_match'] else self.boosty.view(key);u=unsub if unsub['bound_match'] else self.unsubs.view(key)
                bound_data={'slug':bound,'general':{'total':len(g['rows']) if g['imported'] else None,'counts':g['counts'],'imported':g['imported']},'unsubscribe':{k:u[k] for k in ('latest_count','history_count','imported','reasons')}}
            cfg['boosty']['has_report']=bool(report['imported'] or unsub['imported'])
            status['boosty']={'status':'ok' if cfg['boosty']['enabled'] and report['imported'] else 'unconfigured' if cfg['boosty']['enabled'] else 'disabled','total':len(report['rows']) if report['imported'] else None,'last_checked':report['imported'],'account':report['source'],'counts':report['counts']}
            for x in (oauth,vo,yo):
                if 'code_detail' in x: x['detail']=local_message(x.pop('code_detail'),language)
            return {'settings':cfg,'platforms':status,'events':events,'followers':followers,'oauth':oauth,'vk_oauth':vo,'youtube_oauth':yo,'youtube_followers':yfollowers,'boosty_report':report,'boosty_unsubscribe':unsub,'boosty_bound':bound_data,'boosty_watch_status':copy.deepcopy(self.watch_status),'csrf':self.csrf,'demo':self.demo}
    def apply_settings(self,payload):
        if self.demo: # demo cosmetic settings only, no real connections
            payload={k:v for k,v in payload.items() if k in ('language','theme','interval','font_family','font_scale','compact_mode','compact_cards')}
        with self.lock:
            new=copy.deepcopy(self.settings); changed=[]; tokchanges={}
            for k,allowed in [('language',('ru','en')),('theme',THEMES),('interval',CHECK_INTERVALS),('font_family',FONT_FAMILIES),('font_scale',FONT_SCALES)]:
                if k in payload:
                    if payload[k] not in allowed or (k=='interval' and type(payload[k]) is not int): raise ValueError('invalid settings')
                    new[k]=payload[k]
            if 'compact_mode' in payload:
                if type(payload['compact_mode']) is not bool:raise ValueError('invalid compact mode')
                new['compact_mode']=payload['compact_mode']
            if 'compact_cards' in payload:new['compact_cards']=normalize_compact_cards(payload['compact_cards'])
            if 'boosty_unsub' in payload:
                b=payload['boosty_unsub']
                if not isinstance(b,dict) or not set(b)<= {'source','slug'}:raise ValueError('invalid report settings')
                if 'source' in b:
                    if b['source'] not in self.unsubs.view('')['sources']:raise ValueError('unknown unsubscribe source')
                    new['boosty_unsub']['source']=b['source']
                if 'slug' in b:raise ValueError('use explicit channel binding')
            if 'boosty' in payload:
                b=payload['boosty']
                if not isinstance(b,dict) or not set(b)<= {'enabled','source'}:raise ValueError('invalid report settings')
                if 'enabled' in b:
                    if type(b['enabled']) is not bool:raise ValueError('invalid enabled')
                    new['boosty']['enabled']=b['enabled']
                if 'source' in b:
                    if b['source'] not in self.boosty.view('')['sources']:raise ValueError('unknown report source')
                    new['boosty']['source']=b['source']
            for p in PLATFORMS:
                if p not in payload: continue
                v=payload[p]
                if not isinstance(v,dict): raise ValueError('invalid settings')
                for k in ('client_id','channel'):
                    if k in v:
                        s=v[k]
                        if not isinstance(s,str) or len(s)>350: raise ValueError('invalid client/channel')
                        s=s.strip()
                        if k=='channel':
                            if s.startswith('@'):s=s[1:]
                            if '://' in s:
                                u=urllib.parse.urlsplit(s);hosts=('twitch.tv','www.twitch.tv') if p=='twitch' else ('live.vkvideo.ru','vkplay.live','www.vkplay.live')
                                if u.scheme!='https' or u.hostname not in hosts or u.username or u.password:raise ValueError('invalid channel link')
                                s=u.path.strip('/')
                            s=s.lower()
                        if len(s)>150 or (s and not re.fullmatch(r'[A-Za-z0-9_.-]+',s)):raise ValueError('invalid client/channel')
                        new[p][k]=s
                if 'enabled' in v:
                    if type(v['enabled']) is not bool: raise ValueError('invalid enabled')
                    new[p]['enabled']=v['enabled']
                token=v.get('token','')
                if p=='youtube':
                    if token:raise ValueError('YouTube requires Desktop OAuth')
                    secret=v.get('client_secret','')
                    if secret and (not isinstance(secret,str) or not re.fullmatch(r'[^\s\x00-\x1f]{8,512}',secret)):raise ValueError('invalid client secret')
                    old=self.tokens.get(p); changed_client=new[p]['client_id']!=self.settings[p]['client_id']
                    if secret and secret!=old.get('client_secret') or changed_client or v.get('clear_secret'):
                        tokchanges[p]={'client_secret':secret} if secret else {}
                    # No browser-side token, refresh token or password field.
                    token=''
                if token:
                    if not isinstance(token,str) or not re.fullmatch(r'[^\s\x00-\x1f]{8,4096}',token): raise ValueError('invalid token')
                    tokchanges[p]={'token':token.removeprefix('oauth:')}
                elif v.get('clear_token'): tokchanges[p]={}
                elif p!='youtube' and new[p]['client_id']!=self.settings[p]['client_id']: tokchanges[p]={}
                if new[p]['channel']!=self.settings[p]['channel'] or new[p]['client_id']!=self.settings[p]['client_id'] or p in tokchanges: new[p]['active_key']=''
                if new[p]!=self.settings[p] or p in tokchanges: changed.append(p)
            for p,entry in tokchanges.items():
                self.tokens.set(p,entry)
                if p=='youtube':self.history.clear_youtube()
            interval_changed=new['interval']!=self.settings['interval']
            watch_changed=new['boosty']['enabled']!=self.settings['boosty']['enabled']
            self.settings=new; self.save()
            if watch_changed:self.watch_wake.set()
            for p in changed:
                self.gen[p]+=1; self.wake[p].set()
                if p=='twitch' and self.oauth.get('status')=='pending':self.oauth={'status':'error','code_detail':'oauth_cancelled'}
                if p=='vk' and self.vk_oauth.get('status')=='pending':self.vk_state=None;self.vk_oauth={'status':'error','code_detail':'oauth_cancelled'}
                if p=='youtube' and self.youtube_oauth.get('status')=='pending':self.youtube_state=None;self.youtube_oauth={'status':'error','code_detail':'oauth_cancelled'}
                if not new[p]['enabled']:
                    self.status[p].update(status='disabled',code='disabled',next_check=None)
                    if p=='youtube':self.history.clear_youtube();new[p]['active_key']='';self.save()
            if interval_changed:
                for e in self.wake.values():e.set()
    def logout(self,p):
        if p not in PLATFORMS: raise ValueError('platform')
        if self.demo:raise ValueError('demo')
        revoke=None
        with self.lock:
            if p=='youtube':
                old=self.tokens.get(p);revoke=old.get('refresh') or old.get('token');self.settings[p]['enabled']=False;self.history.clear_youtube()
            self.tokens.set(p,{}); self.settings[p]['active_key']=''; self.save(); self.gen[p]+=1; self.wake[p].set()
            if p=='twitch': self.oauth={'status':'idle'}
            elif p=='vk':self.vk_oauth={'status':'idle'}; self.vk_state=None
            else:
                self.youtube_oauth={'status':'idle'};self.youtube_state=None;self.youtube_attempt=None;self.status[p].update(status='disabled',code='disabled',next_check=None,last_checked=None)
        if revoke:
            try:self.http.revoke_google(revoke);code='youtube_revoked';status='success'
            except Exception:code='youtube_revoke_failed';status='error'
            with self.lock:self.youtube_oauth={'status':status,'code_detail':code}
    def clear_youtube(self):self.logout('youtube')
    def refresh(self,p=None):
        if self.demo:return
        if p not in (None,*PLATFORMS): raise ValueError('platform')
        with self.lock:
            for k in PLATFORMS:
                if p in (None,k):self.manual_pending.add(k);self.wake[k].set()
    def bind_boosty_channel(self,slug):
        if self.demo:raise ValueError('demo')
        slug=valid_slug(slug);key=channel_key(slug)
        with self.lock:
            if self.settings['boosty_unsub']['slug']==slug:return
            self.settings['boosty_unsub']={'slug':slug,'source':key};self.settings['boosty']['source']=key if key in self.boosty.view('')['sources'] else ''
            self.settings['boosty_watch']={'enabled':False,'folder':'','source':'','since_ns':0};self.watch_status={'status':'disabled','checked':None};self.save();self.watch_wake.set()
    def import_unsubscribe(self,source,rows):
        if self.demo:raise ValueError('demo')
        with self.lock:
            slug=self.settings['boosty_unsub']['slug']
            if not slug or source!=slug:raise ValueError('bind the exact channel before import')
            key=channel_key(slug);result=self.unsubs.import_report(key,rows);self.settings['boosty_unsub']['source']=key;self.settings['boosty']['enabled']=True;self.save();self.watch_wake.set();return result
    def configure_watch(self,payload):
        if self.demo or not isinstance(payload,dict) or set(payload)!= {'enabled','folder','source'} or type(payload['enabled']) is not bool:raise ValueError('invalid watch settings')
        with self.lock:
            if not payload['enabled']:
                self.settings['boosty_watch']['enabled']=False;self.watch_status={'status':'disabled','checked':None};self.save();self.watch_wake.set();return
            if not isinstance(payload['folder'],str) or not 1<=len(payload['folder'])<=1024 or not os.path.isabs(payload['folder']):raise ValueError('choose an absolute folder')
            folder=str(checked_path(payload['folder'],regular=False));source=safe_source(payload['source']);
            if not self.settings['boosty_unsub']['slug'] or source!=self.settings['boosty_unsub']['slug']:raise ValueError('bind exact channel and folder')
            self.settings['boosty_watch']={'enabled':True,'folder':folder,'source':source,'since_ns':time.time_ns()};self.settings['boosty']['enabled']=True;self.watch_status={'status':'waiting','checked':None};self.save();self.watch_wake.set()
    def watch_worker(self):
        while not self.stop.is_set():
            self.watch_wake.clear()
            with self.lock: cfg=copy.deepcopy(self.settings['boosty_watch']);active=self.settings['boosty']['enabled']
            if not cfg['enabled'] or not active:
                self.watch.reset()
                with self.lock:self.watch_status={'status':'paused' if cfg['enabled'] else 'disabled','checked':None}
                if self.stop.is_set():break
                self.watch_wake.wait();continue
            def commit(source,rows):
                with self.lock:
                    if self.stop.is_set() or self.settings['boosty_watch']!=cfg or not self.settings['boosty']['enabled']:return None
                    if self.settings['boosty_unsub']['slug']!=source:return None
                    key=channel_key(source);result=self.unsubs.import_report(key,rows,update_duplicate=False)
                    if not self.settings['boosty_unsub']['source']:self.settings['boosty_unsub']['source']=key
                    self.save();return result
            try:result=self.watch.poll(cfg['folder'],cfg['source'],commit,since_ns=cfg['since_ns'])
            except Exception:result={'status':'error','checked':now(),'errors':1} # never log raw file or row content
            with self.lock:
                if self.settings['boosty_watch']==cfg and self.settings['boosty']['enabled']:self.watch_status=result
            self.watch_wake.wait(WATCH_SECONDS)
    def close(self):
        self.stop.set();self.watch_wake.set()
        for e in self.wake.values():e.set()
        for t in self.threads:t.join(timeout=1)
    def worker(self,p):
        while not self.stop.is_set():
            self.wake[p].clear(); delay=self.poll(p,scheduled=True)
            if self.stop.is_set():break
            self.wake[p].wait(delay)
    def poll(self,p,scheduled=False):
        with self.lock:
            cfg=copy.deepcopy(self.settings[p]); generation=self.gen[p]; token=self.tokens.get(p); delay=check_interval(self.settings['interval'],p)
            if p=='youtube':self.history.purge_youtube()
            if not cfg['enabled']:
                self.status[p].update(status='disabled',code='disabled',next_check=None);self.manual_pending.discard(p); return delay
            if not token.get('token') or (p=='twitch' and not cfg['client_id']) or (p=='vk' and not cfg['channel']) or (p=='youtube' and not cfg['client_id']):
                self.status[p].update(status='unconfigured',code='unconfigured',next_check=None);self.manual_pending.discard(p); return delay
            now_mono=time.monotonic();wait=max(0,self.not_before[p]-now_mono)
            last=self.last_completed[p]
            if scheduled and p not in self.manual_pending and last is not None and last[0]==generation:
                wait=max(wait,last[1]+delay-now_mono)
            if wait>0:
                if self.status[p]['status'] not in ('error','ok'):self.status[p].update(status='checking',code='waiting')
                self.status[p]['next_check']=(dt.datetime.now(dt.timezone.utc)+dt.timedelta(seconds=wait)).isoformat(timespec='seconds').replace('+00:00','Z')
                return wait
            self.manual_pending.discard(p)
            self.not_before[p]=time.monotonic()+(900 if p=='youtube' else 30) # independent quota-safe YouTube cadence
            self.status[p].update(status='checking',code='checking',next_check=None)
        retry=0
        try:
            if p=='twitch':
                try: snap=twitch_snapshot(self.http,cfg['client_id'],token['token'],cfg['channel'])
                except APIError as ex:
                    if ex.code!='authorization' or not token.get('refresh'):raise
                    result=self.http.request('https://id.twitch.tv/oauth2/token',form={'client_id':cfg['client_id'],'grant_type':'refresh_token','refresh_token':token['refresh']})
                    if not isinstance(result.get('access_token'),str) or not result['access_token']: raise APIError('authorization')
                    token={'token':result['access_token'],'refresh':result.get('refresh_token',token['refresh'])}
                    with self.lock:
                        if generation!=self.gen[p]:return delay
                        self.tokens.set(p,token)
                    snap=twitch_snapshot(self.http,cfg['client_id'],token['token'],cfg['channel'])
            elif p=='vk':
                if token.get('expires',0) and token['expires']<=time.time():raise APIError('vk_expired')
                snap=vk_snapshot(self.http,token['token'],cfg['channel'])
            else:
                # Refresh Google access token pre-emptively when known expired, or retry once on 401.
                try:
                    if token.get('expires',0) and token['expires']<=time.time()+30:raise APIError('authorization')
                    snap=youtube_snapshot(self.http,token['token'])
                except APIError as ex:
                    if ex.code!='authorization':raise
                    if not token.get('refresh'):raise
                    try:
                        form={'client_id':cfg['client_id'],'grant_type':'refresh_token','refresh_token':token['refresh']}
                        if token.get('client_secret'):form['client_secret']=token['client_secret']
                        result=self.http.request('https://oauth2.googleapis.com/token',form=form)
                        access=result.get('access_token');expiry=result.get('expires_in',3600)
                        if not isinstance(access,str) or not access:raise APIError('authorization')
                        token={**token,'token':access,'refresh':result.get('refresh_token',token['refresh']),'expires':time.time()+int(expiry)}
                        with self.lock:
                            if generation!=self.gen[p]:return delay
                            self.tokens.set(p,token)
                        snap=youtube_snapshot(self.http,access)
                    except APIError as refresh_error:
                        if refresh_error.code=='authorization':
                            with self.lock:
                                if generation==self.gen[p]:
                                    self.history.clear_youtube();self.settings[p]['active_key']='';self.tokens.set(p,{'client_secret':token['client_secret']} if token.get('client_secret') else {});self.save()
                        raise
            with self.lock:
                if generation!=self.gen[p]:return delay
                if p=='youtube':self.history.commit_youtube(snap)
                else:self.history.commit(p,snap)
                self.settings[p]['active_key']=snap['key']; self.save(); self.status[p].update(status='ok',code='ok',last_checked=now())
        except APIError as e:
            with self.lock:
                if generation!=self.gen[p]:return delay
                self.status[p].update(status='error',code=e.code)
                if p=='youtube' and e.code=='authorization':
                    self.history.clear_youtube();self.settings[p]['active_key']='';self.tokens.set(p,{'client_secret':token['client_secret']} if token.get('client_secret') else {});self.save()
                if e.retry:self.not_before[p]=max(self.not_before[p],time.monotonic()+e.retry)
            retry=e.retry;delay=max(delay,retry)
        except Exception:
            with self.lock:
                if generation!=self.gen[p]:return delay
                self.status[p].update(status='error',code='internal')
        with self.lock:
            if generation==self.gen[p]:
                self.last_completed[p]=(generation,time.monotonic())
                delay=max(check_interval(self.settings['interval'],p),retry)
                self.status[p]['next_check']=(dt.datetime.now(dt.timezone.utc)+dt.timedelta(seconds=delay)).isoformat(timespec='seconds').replace('+00:00','Z')
        return delay
    def twitch_device(self):
        if self.demo:raise ValueError('demo')
        with self.lock:
            cfg=copy.deepcopy(self.settings['twitch']); g=self.gen['twitch']
            if not cfg['client_id']:raise ValueError('client id required')
            if self.oauth.get('status')=='pending':return
            self.oauth={'status':'pending','code_detail':'authorization_pending'}
        threading.Thread(target=self._device,args=(cfg,g),daemon=True).start()
    def _device(self,cfg,g):
        try:
            obj=self.http.request('https://id.twitch.tv/oauth2/device',form={'client_id':cfg['client_id'],'scopes':'moderator:read:followers'})
            code=obj['device_code']; user=obj['user_code']; verify=obj['verification_uri']; expire=int(obj['expires_in']); interval=max(5,int(obj.get('interval',5)))
            if not isinstance(code,str) or not isinstance(user,str) or urllib.parse.urlsplit(verify).hostname not in ('www.twitch.tv','twitch.tv','id.twitch.tv') or urllib.parse.urlsplit(verify).scheme!='https':raise APIError('invalid_response')
            with self.lock:
                if g!=self.gen['twitch']:return
                self.oauth={'status':'pending','code':user,'url':verify,'code_detail':'authorization_pending'}
            deadline=time.monotonic()+min(expire,1800)
            while time.monotonic()<deadline and not self.stop.wait(interval):
                with self.lock:
                    if g!=self.gen['twitch']:return
                try:
                    token=self.http.request('https://id.twitch.tv/oauth2/token',form={'client_id':cfg['client_id'],'scopes':'moderator:read:followers','device_code':code,'grant_type':'urn:ietf:params:oauth:grant-type:device_code'})
                    if 'access_token' not in token:raise APIError('authorization')
                except APIError as e:
                    if e.code=='authorization_pending':continue
                    if e.code=='slow_down':interval+=5;continue
                    if e.code=='rate_limit':interval=max(interval,e.retry);continue
                    raise
                access=token['access_token']; auth=self.http.request('https://id.twitch.tv/oauth2/validate',{'Authorization':'OAuth '+access})
                if auth.get('client_id')!=cfg['client_id'] or 'moderator:read:followers' not in auth.get('scopes',[]):raise APIError('scope')
                if cfg['channel'] and auth.get('login','').lower()!=cfg['channel'].lower():raise APIError('owner_mismatch')
                with self.lock:
                    if g!=self.gen['twitch']:return
                    self.tokens.set('twitch',{'token':access,'refresh':token.get('refresh_token','')}); self.oauth={'status':'success','code_detail':'saved'}; self.settings['twitch']['enabled']=True; self.settings['twitch']['active_key']=''; self.save(); self.gen['twitch']+=1;self.wake['twitch'].set()
                return
            raise APIError('expired_token')
        except Exception as e:
            with self.lock:
                if g==self.gen['twitch']:self.oauth={'status':'error','code_detail':e.code if isinstance(e,APIError) else 'internal'}
    def vk_connect(self):
        if self.demo:raise ValueError('demo')
        with self.lock:
            cfg=self.settings['vk']; client=cfg['client_id']
            if not client or not cfg['channel']:raise ValueError('client and channel required')
            state=secrets.token_urlsafe(32); self.vk_state=(state,time.monotonic()+600,self.gen['vk']); self.vk_oauth={'status':'pending','code_detail':'oauth_started'}
            url='https://auth.live.vkvideo.ru/app/oauth2/authorize?'+urllib.parse.urlencode({'client_id':client,'redirect_uri':f'http://127.0.0.1:{self.callback_port}/oauth/vk/callback','response_type':'token','state':state})
            return url
    def vk_callback(self,payload):
        with self.lock:
            saved=self.vk_state
            if not saved or time.monotonic()>saved[1] or saved[2]!=self.gen['vk'] or not secrets.compare_digest(str(payload.get('state','')),saved[0]): raise ValueError('oauth state')
            self.vk_state=None
            if payload.get('error'):self.vk_oauth={'status':'error','code_detail':'access_denied'};return
            token=payload.get('access_token'); exp=payload.get('expire_time',0); typ=payload.get('token_type','Bearer')
            if not isinstance(token,str) or not re.fullmatch(r'[^\s\x00-\x1f]{8,4096}',token) or str(typ).lower()!='bearer':raise ValueError('token')
            try: expires=int(exp) if exp else 0
            except (ValueError,TypeError): raise ValueError('expiry')
            if expires and expires<=time.time():raise ValueError('expiry')
            self.tokens.set('vk',{'token':token,'expires':expires}); self.vk_oauth={'status':'success','code_detail':'saved'}; self.settings['vk']['enabled']=True; self.settings['vk']['active_key']='';self.save();self.gen['vk']+=1;self.wake['vk'].set()

    def youtube_connect(self):
        if self.demo:raise ValueError('demo')
        with self.lock:
            cfg=self.settings['youtube'];client=cfg['client_id']
            if not client:raise ValueError('client id required')
            verifier=secrets.token_urlsafe(48);challenge=base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip('=');state=secrets.token_urlsafe(32)
            self.youtube_attempt=secrets.token_urlsafe(24);self.youtube_state={'state':state,'verifier':verifier,'expires':time.monotonic()+600,'generation':self.gen['youtube'],'client_id':client,'attempt':self.youtube_attempt,'redirect_uri':f'http://127.0.0.1:{self.callback_port}/oauth/youtube/callback'}
            url='https://accounts.google.com/o/oauth2/v2/auth?'+urllib.parse.urlencode({'client_id':client,'redirect_uri':self.youtube_state['redirect_uri'],'response_type':'code','scope':' '.join(YOUTUBE_SCOPES),'state':state,'code_challenge':challenge,'code_challenge_method':'S256','access_type':'offline','prompt':'consent'})
            self.youtube_oauth={'status':'pending','code_detail':'oauth_started','url':url};return url
    def youtube_callback(self,payload):
        with self.lock:
            saved=self.youtube_state
            if not saved or time.monotonic()>saved['expires'] or saved['generation']!=self.gen['youtube'] or not secrets.compare_digest(str(payload.get('state','')),saved['state']):raise ValueError('oauth state')
            self.youtube_state=None
            if payload.get('error'):self.youtube_oauth={'status':'error','code_detail':'access_denied'};return False
            code=payload.get('code')
            if not isinstance(code,str) or not re.fullmatch(r'[^\s\x00-\x1f]{4,4096}',code):self.youtube_oauth={'status':'error','code_detail':'authorization'};raise ValueError('authorization code')
            self.youtube_oauth={'status':'pending','code_detail':'authorization_pending'}
            secret=self.tokens.get('youtube').get('client_secret','')
        threading.Thread(target=self._youtube_exchange,args=(saved,code,secret),daemon=True).start();return True
    def _youtube_exchange(self,saved,code,secret):
        g=saved['generation']
        try:
            form={'client_id':saved['client_id'],'grant_type':'authorization_code','code':code,'redirect_uri':saved.get('redirect_uri',YT_CALLBACK),'code_verifier':saved['verifier']}
            if secret:form['client_secret']=secret
            result=self.http.request('https://oauth2.googleapis.com/token',form=form)
            access=result.get('access_token');refresh=result.get('refresh_token');scope=result.get('scope')
            if not isinstance(access,str) or not access or not isinstance(refresh,str) or not refresh:raise APIError('authorization')
            if scope is not None and (not isinstance(scope,str) or not set(YOUTUBE_SCOPES).issubset(set(scope.split()))):raise APIError('youtube_permissions')
            with self.lock:
                if g!=self.gen['youtube'] or saved['attempt']!=self.youtube_attempt:return
                # Replace credentials and delete prior account data atomically under generation lock.
                self.history.clear_youtube();self.tokens.set('youtube',{'token':access,'refresh':refresh,'client_secret':secret,'expires':time.time()+int(result.get('expires_in',3600))})
                self.youtube_oauth={'status':'success','code_detail':'saved'};self.settings['youtube']['enabled']=True;self.settings['youtube']['active_key']='';self.save();self.gen['youtube']+=1;self.not_before['youtube']=0;self.wake['youtube'].set()
        except Exception as e:
            with self.lock:
                if g==self.gen['youtube'] and saved['attempt']==self.youtube_attempt:self.youtube_oauth={'status':'error','code_detail':e.code if isinstance(e,APIError) else 'internal'}

# Callback sees only the OAuth URL fragment in the browser. The service never logs or exposes it.
CALLBACK_HTML='''<!doctype html><html lang="ru"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Audience Monitor</title><style>body{background:#121822;color:#e8eef8;font:16px system-ui;margin:60px auto;padding:24px;max-width:520px}h1{font-size:26px}p{line-height:1.55}</style><h1>Audience Monitor</h1><p id="status">Проверяем авторизацию / Checking authorization…</p><script>(async()=>{const p=Object.fromEntries(new URLSearchParams(location.hash.slice(1)));history.replaceState(null,'',location.pathname);try{const r=await fetch('/api/callback-state',{cache:'no-store'});const d=await r.json();const s=await fetch('/api/vk/callback',{method:'POST',headers:{'Content-Type':'application/json','X-Audience-CSRF':d.csrf},body:JSON.stringify(p)});if(!s.ok)throw Error();document.getElementById('status').textContent='Готово. Вернитесь в OBS. / Done. Return to OBS.'}catch(e){document.getElementById('status').textContent='Не удалось подтвердить вход. Повторите в OBS. / Authorization failed. Retry in OBS.'}})()</script></html>'''

class LocalServer(ThreadingHTTPServer):
    daemon_threads=True
    # Linux needs REUSEADDR to restart immediately after clean close. Windows uses
    # exclusive listener binding to prevent another local process hijacking OAuth.
    allow_reuse_address=os.name!='nt'
    def __init__(self,address,service): self.service=service; super().__init__(address,Handler)
    def server_bind(self):
        if os.name=='nt' and hasattr(socket,'SO_EXCLUSIVEADDRUSE'):
            self.socket.setsockopt(socket.SOL_SOCKET,socket.SO_EXCLUSIVEADDRUSE,1)
        super().server_bind()

class Handler(BaseHTTPRequestHandler):
    server_version='AudienceMonitor'; sys_version=''
    def setup(self):
        super().setup();self.connection.settimeout(12)
    def log_message(self,*args): pass # no tokens, URLs or private audience data in logs
    def valid_host(self): return self.headers.get('Host','').lower() in (f'127.0.0.1:{self.server.server_port}',f'localhost:{self.server.server_port}')
    def reply(self,status,body,content='application/json; charset=utf-8',extra=None):
        if isinstance(body,dict):body=json.dumps(body,ensure_ascii=False).encode('utf-8')
        elif isinstance(body,str):body=body.encode('utf-8')
        self.send_response(status);self.send_header('Content-Type',content);self.send_header('Content-Length',str(len(body)));self.send_header('Cache-Control','no-store');self.send_header('X-Content-Type-Options','nosniff');self.send_header('Referrer-Policy','no-referrer');self.send_header('X-Frame-Options','DENY');self.send_header('Content-Security-Policy',"default-src 'none'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; connect-src 'self'; img-src 'self' data:; font-src 'self'; frame-ancestors 'none'; form-action 'none'; base-uri 'none'")
        for k,v in (extra or {}).items():self.send_header(k,v)
        self.end_headers();self.wfile.write(body)
    def do_GET(self):
        if not self.valid_host():return self.reply(403,{'error':'host'})
        path=urllib.parse.urlsplit(self.path).path; s=self.server.service
        ctl=getattr(self.server,'controller',None)
        if ctl and ctl.server is not self.server:
            if path=='/':return self.reply(303,b'',extra={'Location':ctl.url})
            return self.reply(409,{'error':'port changed','url':ctl.url})
        if path=='/':return self.reply(200,(BASE/'index.html').read_bytes(),'text/html; charset=utf-8')
        if path=='/api/state':
            state=s.state();state['port_info']=ctl.info() if ctl else {'port':self.server.server_port,'can_switch':False,'dock':'manual'};return self.reply(200,state)
        if path=='/api/health':return self.reply(200,{'product':'Audience Monitor OBS','version':'0.2.9','demo':s.demo,'port':self.server.server_port})
        if path=='/privacy':return self.reply(200,(BASE/'privacy.html').read_bytes(),'text/html; charset=utf-8')
        if path=='/api/callback-state':return self.reply(200,{'csrf':s.csrf})
        if path=='/oauth/vk/callback':return self.reply(410,{'error':'legacy VK OAuth disabled'})
        if path=='/oauth/youtube/callback':
            q=urllib.parse.parse_qs(urllib.parse.urlsplit(self.path).query,keep_blank_values=True)
            try:
                if any(len(v)!=1 for v in q.values()):raise ValueError('duplicate query')
                accepted=s.youtube_callback({k:v[0] for k,v in q.items()});dest='/oauth/youtube/result?ok='+('1' if accepted else '0')
            except (ValueError,TypeError):dest='/oauth/youtube/result?ok=0'
            return self.reply(303,b'',extra={'Location':dest})
        if path=='/oauth/youtube/result':
            okay=urllib.parse.parse_qs(urllib.parse.urlsplit(self.path).query).get('ok')==['1']
            msg='Проверяем вход, вернитесь в OBS. / Authorization is being checked; return to OBS.' if okay else 'Не удалось подтвердить вход. Повторите в OBS. / Authorization failed. Retry in OBS.'
            return self.reply(200,'<!doctype html><meta charset="utf-8"><title>Audience Monitor</title><h1>Audience Monitor</h1><p>'+msg+'</p>','text/html; charset=utf-8')
        if path=='/boosty_import.js':return self.reply(200,(BASE/'boosty_import.js').read_bytes(),'text/javascript; charset=utf-8')
        if path in ('/api/boosty-unsubscribe.csv','/api/boosty.csv','/api/export.csv','/api/followers.csv','/api/youtube-followers.csv','/api/youtube-analytics.csv'):
            with s.lock:
                if path=='/api/boosty-unsubscribe.csv':rows=s.unsubs.view(s.settings['boosty_unsub']['source'],full=True)['rows'];fields=['name','start_date','end_date','reason','level_name','imported'];fname='boosty-unsubscribe-local.csv'
                elif path=='/api/boosty.csv':rows=s.boosty.view(s.settings['boosty']['source'])['rows'];fields=['id','name','plan','status','started','cancelled','expired'];fname='boosty-report-local.csv'
                elif path=='/api/export.csv':rows=s.history.all_events(s.active()); fields=['platform','kind','name','login','amount','detected_at','followed_at','previous_seen','detail']; fname='audience-history.csv'
                elif path=='/api/followers.csv':rows=s.history.all_followers(s.active().get('twitch')); fields=['name','login','followed_at','last_seen']; fname='audience-followers.csv'
                else:
                    yt=s.history.view_youtube(s.active().get('youtube')) or {}
                    if path=='/api/youtube-followers.csv':rows=yt.get('followers',[]);fields=['name','id','followed_at'];fname='youtube-public-subscribers.csv'
                    else:rows=yt.get('analytics_days',[]);fields=['date','gained','lost'];fname='youtube-analytics-daily.csv'
            stream=io.StringIO(); w=csv.writer(stream); w.writerow(fields)
            def safe(v):
                return csv_safe(v)
            for row in rows:w.writerow([safe(row.get(k,'')) for k in fields])
            return self.reply(200,stream.getvalue().encode('utf-8-sig'),'text/csv; charset=utf-8',{'Content-Disposition':'attachment; filename="'+fname+'"'})
        return self.reply(404,{'error':'not found'})
    def do_POST(self):
        s=self.server.service; ctl=getattr(self.server,'controller',None)
        if ctl and ctl.server is not self.server:return self.reply(409,{'error':'port changed','url':ctl.url})
        if not self.valid_host() or not secrets.compare_digest(self.headers.get('X-Audience-CSRF',''),s.csrf):return self.reply(403,{'ok':False,'error':'csrf'})
        origin=self.headers.get('Origin'); allowed=(f'http://127.0.0.1:{self.server.server_port}',f'http://localhost:{self.server.server_port}')
        if origin is not None and origin not in allowed:return self.reply(403,{'ok':False,'error':'origin'})
        try:
            if self.headers.get('Content-Type','').split(';')[0]!='application/json':raise ValueError('content type')
            size=int(self.headers.get('Content-Length','0'))
            max_size=2*1024*1024 if urllib.parse.urlsplit(self.path).path in ('/api/boosty/import','/api/boosty/unsubscribe/import') else 65536
            if not 0<size<=max_size:raise ValueError('size')
            data=json.loads(self.rfile.read(size));
            if not isinstance(data,dict):raise ValueError('json object')
            path=urllib.parse.urlsplit(self.path).path; out={'ok':True}
            if path=='/api/port/switch':
                if not ctl or s.demo or data!={'confirm':True}:raise ValueError('confirmation')
                try:out.update(ctl.switch())
                except (OSError,ValueError):return self.reply(409,{'ok':False,'error':'Port switch failed or sign-in active; old port retained / Смена порта не выполнена, старый адрес сохранён'})
            elif path=='/api/port/repair':
                if not ctl or s.demo or data!={'confirm':True}:raise ValueError('confirmation')
                out.update(ctl.repair())
            elif path=='/api/settings':
                if 'vk' in data:raise ValueError('legacy VK configuration is disabled')
                s.apply_settings(data)
            elif path=='/api/boosty/unsubscribe/import':
                if set(data)!= {'source','rows'}:raise ValueError('invalid unsubscribe report')
                out.update(s.import_unsubscribe(data['source'],data['rows']))
            elif path=='/api/boosty/watch-folder':
                if s.demo or data:raise ValueError('folder picker unavailable')
                out['folder']=choose_folder()
            elif path=='/api/boosty/watch':s.configure_watch(data)
            elif path=='/api/boosty/channel':
                if set(data)!= {'slug','confirm'} or data['confirm'] is not True:raise ValueError('channel confirmation required')
                s.bind_boosty_channel(data['slug'])
            elif path=='/api/boosty/statistics':
                if s.demo or data:raise ValueError('statistics link unavailable')
                with s.lock:slug=s.settings['boosty_unsub']['slug']
                if not webbrowser.open(statistics_url(slug),new=2):raise ValueError('browser unavailable')
            elif path=='/api/boosty/unsubscribe/download':
                if s.demo or set(data)!= {'slug','confirm'} or data['confirm'] is not True:raise ValueError('download confirmation required')
                slug=valid_slug(data['slug']);url=report_url(slug)
                s.bind_boosty_channel(slug)
                if not webbrowser.open(url,new=2):raise ValueError('browser unavailable')
                out['url']=url
            elif path=='/api/boosty/import':
                if s.demo:raise ValueError('demo')
                with s.lock:
                    slug=s.settings['boosty_unsub']['slug']
                    if slug:
                        if data.get('source')!=slug:raise ValueError('confirm report belongs to bound channel')
                        data={**data,'source':channel_key(slug)}
                    elif isinstance(data.get('source'),str) and data['source'].startswith('channel:'):raise ValueError('unbound source cannot claim channel')
                    result=s.boosty.import_report(data);s.settings['boosty']={'enabled':True,'source':result['source']};s.save();out.update(result)
            elif path=='/api/refresh':s.refresh(data.get('platform'))
            elif path=='/api/twitch/device':s.twitch_device()
            elif path in ('/api/vk/connect','/api/vk/callback'):raise ValueError('legacy VK OAuth disabled')
            elif path=='/api/youtube/connect':out['url']=s.youtube_connect()
            elif path=='/api/youtube/clear':s.clear_youtube()
            elif path=='/api/logout':s.logout(data.get('platform'))
            elif path=='/api/stop':
                ctl.done.set() if ctl else threading.Thread(target=self.server.shutdown,daemon=True).start()
            elif path=='/api/open-registration':
                if s.demo:raise ValueError('demo')
                url={'twitch':'https://dev.twitch.tv/console/apps','boosty':'https://boosty.to/','youtube':'https://console.cloud.google.com/apis/library'}.get(data.get('platform'))
                if not url or not webbrowser.open(url,new=2):raise ValueError('could not open browser')
            elif path=='/api/open':
                p=data.get('platform')
                with s.lock: url=(s.oauth if p=='twitch' else s.youtube_oauth if p=='youtube' else {}).get('url')
                if not url:raise ValueError('authorization link unavailable')
                # URL not supplied by caller: only the verified official OAuth URL generated by service.
                if not webbrowser.open(url,new=2):raise ValueError('could not open browser')
            else:return self.reply(404,{'ok':False,'error':'not found'})
            return self.reply(200,out)
        except (ValueError,TypeError,KeyError):return self.reply(400,{'ok':False,'error':'Invalid settings or authorization state / Проверьте настройки и состояние входа'})
        except Exception:return self.reply(500,{'ok':False,'error':'Operation failed / Не удалось выполнить операцию'})

class PortController:
    """One service, one persistent live port; short-lived retiring HTTP listeners."""
    def __init__(self,directory,server,service,demo=False):
        self.dir=directory;self.server=server;self.service=service;self.demo=demo;self.lock=threading.RLock();self.done=threading.Event();self.retiring=[];self.dock='manual'
        server.controller=self;service.callback_port=server.server_port
    @property
    def url(self):return f'http://127.0.0.1:{self.server.server_port}/'
    def info(self):return {'port':self.server.server_port,'url':self.url,'can_switch':not self.demo,'dock':self.dock}
    def repair(self):
        if self.demo or os.name!='nt':self.dock='manual';return self.info()
        from obs_dock import owner_read,repair_owned_dock,Running,DockError
        owner=Path(os.environ['LOCALAPPDATA'])/'AudienceMonitorOBS-Dock'/'ownership.json'
        with self.lock:
            try:
                prior=owner_read(owner)
                if not prior:self.dock='manual'
                else:
                    res,_=repair_owned_dock(owner,port=self.server.server_port)
                    self.dock='updated' if res in ('added','owned','migrated') else 'manual'
            except Running:self.dock='pending'
            except (DockError,OSError,ValueError):self.dock='manual'
            return self.info()
    @staticmethod
    def start_thread(server):
        t=threading.Thread(target=server.serve_forever,kwargs={'poll_interval':.15},daemon=True);t.start();return t
    def start(self):
        self.start_thread(self.server)
        return self.repair()
    def retire(self,server):
        try:server.shutdown();server.server_close()
        finally:
            with self.lock:
                if server in self.retiring:self.retiring.remove(server)
    def switch(self):
        with self.lock,self.service.lock:
            if self.done.is_set() or self.demo or self.retiring or any(x.get('status')=='pending' for x in (self.service.oauth,self.service.youtube_oauth,self.service.vk_oauth)):raise ValueError('busy')
            old=self.server;new=None
            for port in candidates(PORT,exclude=old.server_port):
                try:new=LocalServer(('127.0.0.1',port),self.service);break
                except OSError:continue
            if new is None:raise OSError('no free port')
            new.controller=self
            try:self.start_thread(new)
            except Exception:
                new.server_close();raise
            try:write_port(self.dir,new.server_port)
            except Exception:
                new.shutdown();new.server_close();raise
            self.server=new;self.service.callback_port=new.server_port;self.retiring.append(old)
            # Old connection remains alive for acknowledgement, then retires.
            timer=threading.Timer(12,self.retire,args=(old,));timer.daemon=True;timer.start()
            return self.repair()
    def close(self):
        with self.lock:
            servers=[self.server,*self.retiring]
        for s in servers:
            try:s.shutdown();s.server_close()
            except Exception:pass

def main():
    parser=argparse.ArgumentParser(description='Audience Monitor OBS local service');parser.add_argument('--port',type=int);parser.add_argument('--demo',action='store_true');parser.add_argument('--data-dir',type=Path);args=parser.parse_args()
    if args.port is not None and not args.demo and not valid_port(args.port):parser.error('Invalid live port')
    directory=args.data_dir or data_dir(args.demo)
    server=None
    try:
        with service_lock(directory):
            requested=args.port if args.port is not None else (DEMO_PORT if args.demo else read_port(directory))
            ports=(requested,) if args.demo else candidates(requested)
            for port in ports:
                try:server=LocalServer(('127.0.0.1',port),None);break
                except OSError:continue
            if not server:
                print('No available reserved loopback port / Свободный локальный порт не найден.',file=sys.stderr);return 2
            try:
                if not args.demo:write_port(directory,server.server_port)
                service=Service(directory,demo=args.demo);server.service=service
                ctl=PortController(directory,server,service,demo=args.demo);ctl.start()
                print('Audience Monitor: '+ctl.url)
                try:ctl.done.wait()
                except KeyboardInterrupt:pass
                finally:ctl.close();service.close()
            finally:server.server_close()
    except (OSError,ValueError):
        print('Could not start: another Audience Monitor instance or inaccessible configuration / Не удалось запустить: уже запущено или недоступны настройки.',file=sys.stderr);return 2
    return 0
if __name__=='__main__':raise SystemExit(main())
