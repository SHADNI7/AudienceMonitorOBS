"""Audience Monitor: read-only official APIs, transactional audience history."""
from __future__ import annotations
import datetime as dt
import json, sqlite3, ssl, time, urllib.parse, urllib.request, urllib.error
from contextlib import contextmanager
from pathlib import Path

UTC = dt.timezone.utc

def now(): return dt.datetime.now(UTC).isoformat(timespec='seconds').replace('+00:00','Z')
def valid_time(s):
    if not isinstance(s,str): raise ValueError('bad timestamp')
    v = dt.datetime.fromisoformat(s.replace('Z','+00:00'))
    if not v.tzinfo: raise ValueError('timestamp lacks zone')
    return v.astimezone(UTC).isoformat().replace('+00:00','Z')

class APIError(Exception):
    def __init__(self, code, retry=0): super().__init__(code); self.code=code; self.retry=retry

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs): return None

class HTTP:
    """Never redirects credentials; no raw response/token in errors or logs."""
    def __init__(self):
        self.opener=urllib.request.build_opener(NoRedirect(),urllib.request.HTTPSHandler(context=ssl.create_default_context()),urllib.request.ProxyHandler({}))
    def request(self,url,headers=None,form=None):
        assert urllib.parse.urlsplit(url).scheme=='https'
        body=urllib.parse.urlencode(form).encode() if form is not None else None
        req=urllib.request.Request(url,data=body,headers={'Accept':'application/json','User-Agent':'AudienceMonitorOBS/0.1',**(headers or {})})
        try:
            with self.opener.open(req,timeout=18) as r:
                data=r.read(8*1024*1024+1)
                if len(data)>8*1024*1024: raise APIError('invalid_response')
                out=json.loads(data)
                if not isinstance(out,dict): raise APIError('invalid_response')
                return out
        except urllib.error.HTTPError as e:
            if e.code==429:
                try: delay=max(60,int(e.headers.get('Retry-After','60')),int(e.headers.get('Ratelimit-Reset','0'))-int(time.time()))
                except ValueError: delay=120
                raise APIError('rate_limit',min(delay,3600)) from None
            if urllib.parse.urlsplit(url).hostname in ('www.googleapis.com','youtubeanalytics.googleapis.com','oauth2.googleapis.com'):
                try: err=json.loads(e.read(8192)); block=err.get('error',{}); reasons=[x.get('reason') for x in block.get('errors',[])] if isinstance(block,dict) else []
                except Exception: err={};block={};reasons=[]
                if e.code==403 and (any(x in ('quotaExceeded','dailyLimitExceeded','rateLimitExceeded','userRateLimitExceeded') for x in reasons) or (isinstance(block,dict) and block.get('status')=='RESOURCE_EXHAUSTED')):raise APIError('quota',3600) from None
                if e.code==400 and block in ('invalid_grant','invalid_client','unauthorized_client'):raise APIError('authorization') from None
                if e.code==403 and any(x in ('accessNotConfigured','serviceDisabled','forbidden','insufficientPermissions') for x in reasons):raise APIError('youtube_permissions') from None
            if e.code in (401,403): raise APIError('authorization') from None
            if e.code==400 and form is not None:
                try: message=json.loads(e.read(4096)).get('message','')
                except Exception: message=''
                # fixed recognized protocol messages only
                if message in ('authorization_pending','slow_down','expired_token','access_denied'): raise APIError(message) from None
                if str(message).lower()=='invalid refresh token':raise APIError('authorization') from None
                if str(message).lower()=='invalid device code':raise APIError('expired_token') from None
            raise APIError('http_'+str(e.code)) from None
        except APIError: raise
        except (urllib.error.URLError,TimeoutError,OSError): raise APIError('network') from None
        except (ValueError,TypeError): raise APIError('invalid_response') from None

    def revoke_google(self,token):
        """Programmatic revocation, with empty success response; no credential in URL/log."""
        req=urllib.request.Request('https://oauth2.googleapis.com/revoke',data=urllib.parse.urlencode({'token':token}).encode(),headers={'Content-Type':'application/x-www-form-urlencoded','User-Agent':'AudienceMonitorOBS/0.2'})
        try:
            with self.opener.open(req,timeout=12) as r:
                if r.status!=200:raise APIError('authorization')
        except urllib.error.HTTPError as e:
            if e.code==400:
                try:code=json.loads(e.read(4096)).get('error')
                except Exception:code=None
                if code=='invalid_token':return # already revoked
            raise APIError('authorization') from None
        except (urllib.error.URLError,TimeoutError,OSError):raise APIError('network') from None

def query(base,params): return base+'?'+urllib.parse.urlencode(params)
def strict_int(v):
    if type(v) is not int or v<0: raise ValueError('bad count')
    return v

def twitch_snapshot(http,client_id,token,channel=''):
    """Require broadcaster identity and complete stable pagination. Partial or inconsistent scans never commit."""
    auth=http.request('https://id.twitch.tv/oauth2/validate',{'Authorization':'OAuth '+token})
    if auth.get('client_id')!=client_id or 'moderator:read:followers' not in (auth.get('scopes') or []): raise APIError('scope')
    owner=auth.get('user_id'); login=auth.get('login','')
    if not isinstance(owner,str) or not owner or not isinstance(login,str) or not login: raise APIError('authorization')
    if channel and channel.lower().strip()!=login.lower(): raise APIError('owner_mismatch')
    headers={'Authorization':'Bearer '+token,'Client-Id':client_id}
    cursor=None; cursors=set(); followers={}; total=None
    for _ in range(10000):
        params={'broadcaster_id':owner,'first':100}
        if cursor: params['after']=cursor
        data=http.request(query('https://api.twitch.tv/helix/channels/followers',params),headers)
        try:
            t=strict_int(data['total']); rows=data['data']; page=data.get('pagination',{})
            if not isinstance(rows,list) or len(rows)>100 or not isinstance(page,dict): raise ValueError()
            if total is None: total=t
            elif t!=total: raise APIError('inconsistent_snapshot')
            for row in rows:
                uid=row['user_id']; name=row['user_name']; nick=row['user_login']; followed=valid_time(row['followed_at'])
                if not all(isinstance(s,str) and s for s in (uid,name,nick)) or uid in followers: raise APIError('inconsistent_snapshot')
                followers[uid]={'id':uid,'name':name,'login':nick,'followed_at':followed}
            cursor=page.get('cursor')
            if not cursor:
                if len(followers)!=total: raise APIError('incomplete_snapshot')
                return {'key':owner,'account':login,'total':total,'followers':followers}
            if not isinstance(cursor,str) or cursor in cursors or not rows or len(followers)>total: raise APIError('inconsistent_snapshot')
            cursors.add(cursor)
        except APIError: raise
        except (KeyError,TypeError,ValueError): raise APIError('invalid_response') from None
    raise APIError('page_limit')

VK_BASE='https://apidev.live.vkvideo.ru'
def vk_snapshot(http,token,channel):
    data=http.request(query(VK_BASE+'/v1/channel',{'channel_url':channel}),{'Authorization':'Bearer '+token})
    try:
        c=data['data']['channel']; total=strict_int(c['counters']['subscribers'])
        return {'key':channel.lower(),'account':channel,'total':total}
    except (ValueError,KeyError,TypeError): raise APIError('invalid_response') from None

YOUTUBE_SCOPES=('https://www.googleapis.com/auth/youtube.readonly','https://www.googleapis.com/auth/yt-analytics.readonly')
YOUTUBE_TTL=dt.timedelta(days=30)

def youtube_snapshot(http,token,today=None):
    """Only official channel, latest public subscriber roster and raw daily Analytics metrics.
    No inferred individual unfollows, no inferred hidden count or missing-day zeros.
    """
    hdr={'Authorization':'Bearer '+token}; base='https://www.googleapis.com/youtube/v3/'
    def get(endpoint,params):return http.request(query(base+endpoint,params),hdr)
    try:
        channels=get('channels',{'part':'id,snippet,statistics','mine':'true','maxResults':50,'fields':'items(id,snippet(title),statistics(subscriberCount,hiddenSubscriberCount)),nextPageToken'})
        rows=channels['items'];
        if not isinstance(rows,list) or len(rows)!=1 or channels.get('nextPageToken'):raise APIError('youtube_channel')
        c=rows[0]; key=c['id'];account=c['snippet']['title']; stats=c['statistics'];hidden=stats['hiddenSubscriberCount']
        if not isinstance(key,str) or not key or not isinstance(account,str) or type(hidden) is not bool:raise ValueError()
        total=None
        if not hidden:
            raw=stats.get('subscriberCount');
            if not isinstance(raw,str) or not raw.isdigit():raise ValueError()
            total=int(raw)
        seen={}; cursors=set(); cursor=None; capped=False
        for _ in range(20):
            params={'part':'snippet,subscriberSnippet','mySubscribers':'true','maxResults':50,'fields':'nextPageToken,items(snippet(publishedAt),subscriberSnippet(channelId,title))'}
            if cursor:params['pageToken']=cursor
            page=get('subscriptions',params);items=page.get('items')
            if not isinstance(items,list) or len(items)>50:raise ValueError()
            for row in items:
                sub=row['subscriberSnippet'];uid=sub['channelId'];name=sub['title'];followed=valid_time(row['snippet']['publishedAt'])
                if not isinstance(uid,str) or not uid or not isinstance(name,str) or not name or uid in seen:raise APIError('inconsistent_snapshot')
                seen[uid]={'id':uid,'name':name,'followed_at':followed}
            cursor=page.get('nextPageToken')
            if not cursor:break
            if not isinstance(cursor,str) or cursor in cursors or not items:raise APIError('incomplete_snapshot')
            cursors.add(cursor)
        if cursor or len(seen)>=1000:capped=True
        # Query official day rows. End yesterday (not an inferred zero for recent/incomplete dates).
        end=(today or dt.datetime.now(UTC).date())-dt.timedelta(days=1);start=end-dt.timedelta(days=29)
        report=http.request(query('https://youtubeanalytics.googleapis.com/v2/reports',{'ids':'channel==MINE','startDate':str(start),'endDate':str(end),'dimensions':'day','metrics':'subscribersGained,subscribersLost','sort':'day'}),hdr)
        headers=report['columnHeaders'];names=[h['name'] for h in headers];
        if len(names)!=3 or set(names)!={'day','subscribersGained','subscribersLost'}:raise ValueError()
        days=[];dates=set()
        for row in report.get('rows',[]):
            if not isinstance(row,list) or len(row)!=3:raise ValueError()
            values=dict(zip(names,row));day=dt.date.fromisoformat(values['day'])
            if not start<=day<=end or day in dates:raise ValueError()
            dates.add(day);days.append({'date':str(day),'gained':strict_int(values['subscribersGained']),'lost':strict_int(values['subscribersLost'])})
        days.sort(key=lambda x:x['date'])
        # Separate official period report, not a locally calculated sum of daily rows.
        aggregate=http.request(query('https://youtubeanalytics.googleapis.com/v2/reports',{'ids':'channel==MINE','startDate':str(start),'endDate':str(end),'metrics':'subscribersGained,subscribersLost'}),hdr)
        names=[h['name'] for h in aggregate['columnHeaders']]; ar=aggregate.get('rows',[])
        if len(names)!=2 or set(names)!={'subscribersGained','subscribersLost'} or not isinstance(ar,list) or len(ar)>1:raise ValueError()
        gains=losses=None
        if ar:
            if not isinstance(ar[0],list) or len(ar[0])!=2:raise ValueError()
            vals=dict(zip(names,ar[0]));gains=strict_int(vals['subscribersGained']);losses=strict_int(vals['subscribersLost'])
        return {'key':key,'account':account,'total':total,'count_hidden':hidden,'public_count':len(seen),'capped':capped,'followers':sorted(seen.values(),key=lambda x:x['followed_at'],reverse=True),'analytics_days':days,'window_start':str(start),'window_end':str(end),'gained':gains,'lost':losses}
    except APIError:raise
    except (ValueError,TypeError,KeyError,AttributeError):raise APIError('invalid_response') from None

SCHEMA='''
PRAGMA foreign_keys=ON;
CREATE TABLE IF NOT EXISTS snapshots(platform TEXT, key TEXT, account TEXT, total INTEGER, checked TEXT, PRIMARY KEY(platform,key));
CREATE TABLE IF NOT EXISTS followers(key TEXT, uid TEXT, name TEXT, login TEXT, followed_at TEXT, last_seen TEXT, missing_since TEXT, PRIMARY KEY(key,uid));
CREATE TABLE IF NOT EXISTS events(id INTEGER PRIMARY KEY AUTOINCREMENT, platform TEXT, key TEXT, kind TEXT, name TEXT, login TEXT, amount INTEGER, detected_at TEXT, followed_at TEXT, previous_seen TEXT, detail TEXT);
CREATE INDEX IF NOT EXISTS events_lookup ON events(platform,key,id DESC);
CREATE TABLE IF NOT EXISTS youtube_cache(id INTEGER PRIMARY KEY CHECK(id=1), key TEXT NOT NULL, fetched TEXT NOT NULL, payload TEXT NOT NULL);
'''
class History:
    def __init__(self,path):
        self.path=path
        with self.db() as d: d.executescript(SCHEMA)
    @contextmanager
    def db(self):
        d=sqlite3.connect(self.path,timeout=12); d.row_factory=sqlite3.Row; d.execute('PRAGMA secure_delete=ON')
        try:
            with d: yield d
        finally: d.close()
    def event(self,d,p,k,kind,ts,amount,name='',login='',followed='',previous='',detail=''):
        d.execute('INSERT INTO events(platform,key,kind,name,login,amount,detected_at,followed_at,previous_seen,detail) VALUES (?,?,?,?,?,?,?,?,?,?)',(p,k,kind,name,login,amount,ts,followed,previous,detail))
    def commit(self,platform,snap,ts=None):
        ts=ts or now(); k=snap['key']; total=snap['total']; acct=snap['account']; pending=0
        with self.db() as d:
            old=d.execute('SELECT * FROM snapshots WHERE platform=? AND key=?',(platform,k)).fetchone()
            if platform=='vk':
                if old and total!=old['total']:
                    self.event(d,platform,k,'delta',ts,total-old['total'],previous=old['checked'],detail='aggregate_only')
            else:
                rows={r['uid']:r for r in d.execute('SELECT * FROM followers WHERE key=?',(k,))}
                for uid,entry in snap['followers'].items():
                    last=rows.pop(uid,None); name=entry['name']; login=entry['login']; followed=entry['followed_at']
                    if old and (not last or last['followed_at']!=followed):
                        self.event(d,platform,k,'follow',ts,1,name,login,followed,previous=last['last_seen'] if last else '')
                    elif last and (last['name']!=name or last['login']!=login):
                        self.event(d,platform,k,'rename',ts,0,name,login,followed,previous=last['last_seen'],detail=last['name']+' (@'+last['login']+')')
                    d.execute('INSERT OR REPLACE INTO followers VALUES (?,?,?,?,?,?,NULL)',(k,uid,name,login,followed,ts))
                for uid,last in rows.items():
                    if last['missing_since']:
                        self.event(d,platform,k,'unfollow',ts,-1,last['name'],last['login'],last['followed_at'],last['last_seen'],last['missing_since'])
                        d.execute('DELETE FROM followers WHERE key=? AND uid=?',(k,uid))
                    else:
                        d.execute('UPDATE followers SET missing_since=? WHERE key=? AND uid=?',(ts,k,uid)); pending+=1
            d.execute('INSERT OR REPLACE INTO snapshots VALUES (?,?,?,?,?)',(platform,k,acct,total,ts))
        return pending
    def view(self,active):
        out={}; events=[]; followers=[]
        with self.db() as d:
            for p,k in active.items():
                if not k: continue
                s=d.execute('SELECT * FROM snapshots WHERE platform=? AND key=?',(p,k)).fetchone()
                if not s: continue
                totals=d.execute('SELECT COALESCE(SUM(CASE WHEN amount>0 THEN amount ELSE 0 END),0), COALESCE(SUM(CASE WHEN amount<0 THEN -amount ELSE 0 END),0) FROM events WHERE platform=? AND key=?',(p,k)).fetchone()
                pending=d.execute('SELECT COUNT(*) FROM followers WHERE key=? AND missing_since IS NOT NULL',(k,)).fetchone()[0] if p=='twitch' else 0
                out[p]={'total':s['total'],'last_checked':s['checked'],'account':s['account'],'gained':totals[0],'lost':totals[1],'pending':pending}
                events.extend(dict(r) for r in d.execute('SELECT * FROM events WHERE platform=? AND key=? ORDER BY id DESC LIMIT 1000',(p,k)))
                if p=='twitch':
                    followers=[dict(r) for r in d.execute('SELECT name,login,followed_at,last_seen,missing_since FROM followers WHERE key=? AND missing_since IS NULL ORDER BY followed_at DESC LIMIT 2000',(k,))]
        return out,sorted(events,key=lambda x:x['id'],reverse=True)[:1000],followers
    def purge_youtube(self,at=None):
        cutoff=(at or dt.datetime.now(UTC))-YOUTUBE_TTL
        with self.db() as d:
            row=d.execute('SELECT fetched FROM youtube_cache WHERE id=1').fetchone()
            if row:
                try: expired=dt.datetime.fromisoformat(row['fetched'].replace('Z','+00:00'))<=cutoff
                except (ValueError,TypeError):expired=True
                if expired:d.execute('DELETE FROM youtube_cache')
    def clear_youtube(self):
        with self.db() as d:d.execute('DELETE FROM youtube_cache')
    def commit_youtube(self,snapshot,ts=None):
        # Single current roster/cache: replace, never accumulate old names or inferred events.
        with self.db() as d:d.execute('INSERT OR REPLACE INTO youtube_cache VALUES (1,?,?,?)',(snapshot['key'],ts or now(),json.dumps({k:v for k,v in snapshot.items() if k!='public_count'},ensure_ascii=False)))
    def view_youtube(self,key):
        self.purge_youtube()
        if not key:return None
        with self.db() as d:
            row=d.execute('SELECT fetched,payload FROM youtube_cache WHERE id=1 AND key=?',(key,)).fetchone()
            if not row:return None
            try:
                payload=json.loads(row['payload']);return {'last_checked':row['fetched'],**payload,'public_count':len(payload.get('followers',[]))}
            except (TypeError,ValueError):return None
    def all_followers(self,key):
        if not key:return []
        with self.db() as d:return [dict(r) for r in d.execute('SELECT name,login,followed_at,last_seen FROM followers WHERE key=? AND missing_since IS NULL ORDER BY followed_at DESC',(key,))]
    def all_events(self,active):
        with self.db() as d:
            rows=[]
            for p,k in active.items():
                if k: rows.extend(dict(r) for r in d.execute('SELECT * FROM events WHERE platform=? AND key=? ORDER BY id DESC',(p,k)))
            return sorted(rows,key=lambda x:x['id'],reverse=True)
