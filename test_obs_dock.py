import json, tempfile, unittest, os
from pathlib import Path
from unittest.mock import patch
import obs_dock as d

OTHER={'title':'Тест','url':'https://example.invalid/a?x=\\n','uuid':'1'*32,'future':{'keep':True}}
def global_bytes(major=33):return f'[General]\r\nLastVersion={major<<24|3}\r\n'.encode()
def fixture(entries=None,bom=True,end='\r\n'):
    line='ExtraBrowserDocks='+d.ini_escape(json.dumps(entries,ensure_ascii=False)) + end if entries is not None else ''
    return (b'\xef\xbb\xbf' if bom else b'')+('[General]'+end+'Language=ru-RU'+end+'; keep'+end+'[BasicWindow]'+end+'DockState=opaque=='+end+line+'Other=abc\\n'+end+'[Unknown]'+end+'UserSetting=  неизменно'+end).encode()
class TestDock(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.root=Path(self.temp.name);self.dir=self.root/'obs-studio';self.dir.mkdir();self.target=self.dir/'user.ini';self.target.write_bytes(fixture([OTHER]));(self.dir/'global.ini').write_bytes(global_bytes());self.local=self.root/'local';self.local.mkdir();self.owner=self.local/'AudienceMonitorOBS-Dock'/'ownership.json'
    def tearDown(self):self.temp.cleanup()
    def add(self):return d.install_dock(self.target,self.owner,lambda:False)
    def test_roundtrip(self):
        old=self.target.read_bytes();result,backup=self.add();self.assertEqual(result,'added');self.assertEqual(backup.read_bytes(),old);new=self.target.read_bytes();_,entries=d.parse_docks(new);self.assertEqual(entries[0],OTHER);self.assertEqual(entries[1]['url'],d.URL);self.assertEqual(entries[1]['uuid'],d.owner_read(self.owner)['uuid']);self.assertEqual(d.parse_docks(old)[0].lines[:-1][-1],d.parse_docks(new)[0].lines[:-1][-1]);self.assertEqual([x for x in old.splitlines() if not x.startswith(b'ExtraBrowserDocks=')],[x for x in new.splitlines() if not x.startswith(b'ExtraBrowserDocks=')]);self.assertEqual(self.add(),('owned',None));self.assertEqual(self.target.read_bytes(),new)
        result,backup2=d.uninstall_dock(self.owner,lambda:False);self.assertEqual(result,'removed');self.assertEqual(backup2.read_bytes(),new);self.assertEqual(d.parse_docks(self.target.read_bytes())[1],[OTHER]);self.assertFalse(self.owner.exists());self.assertEqual(d.uninstall_dock(self.owner,lambda:False),('none',None))
    def test_no_existing_key(self):
        old=fixture(None,bom=False,end='\n');self.target.write_bytes(old);self.add();new=self.target.read_bytes();self.assertEqual(b'\n'.join(x for x in new.split(b'\n') if not x.startswith(b'ExtraBrowserDocks=')),old)
    def test_existing_unowned_and_conflict(self):
        x={**OTHER,'url':d.URL};old=fixture([x]);self.target.write_bytes(old);self.assertEqual(self.add(),('existing',None));self.assertFalse(self.owner.exists());self.assertEqual(d.uninstall_dock(self.owner,lambda:False),('none',None));self.assertEqual(self.target.read_bytes(),old)
        self.target.write_bytes(fixture([{**OTHER,'title':d.TITLE}]));with_conflict=self.target.read_bytes()
        with self.assertRaises(d.Conflict):self.add()
        self.assertEqual(self.target.read_bytes(),with_conflict)
    def test_running_and_version(self):
        old=self.target.read_bytes()
        with self.assertRaises(d.Running):d.install_dock(self.target,self.owner,lambda:True)
        self.assertFalse(self.owner.exists());self.assertEqual(self.target.read_bytes(),old)
        (self.dir/'global.ini').write_bytes(global_bytes(30))
        with self.assertRaises(d.DockError):self.add()
        self.assertEqual(self.target.read_bytes(),old)
    def test_malformed_and_duplicate(self):
        for raw in (b'[BasicWindow]\nExtraBrowserDocks={bad}\n',b'[BasicWindow]\nExtraBrowserDocks=[]\nExtraBrowserDocks=[]\n',b'[BasicWindow]\n[BasicWindow]\n',b'\x00bad',fixture([OTHER,OTHER])):
            self.target.write_bytes(raw)
            with self.assertRaises(d.DockError):self.add()
            self.assertEqual(self.target.read_bytes(),raw)
    def test_modified_owned_no_delete(self):
        self.add();_,entries=d.parse_docks(self.target.read_bytes());entries[-1]['title']='Renamed';raw=fixture(entries);self.target.write_bytes(raw)
        with self.assertRaises(d.Conflict):d.uninstall_dock(self.owner,lambda:False)
        self.assertTrue(self.owner.exists());self.assertEqual(self.target.read_bytes(),raw)
    def test_remove_blocked_running(self):
        self.add();raw=self.target.read_bytes()
        with self.assertRaises(d.Running):d.uninstall_dock(self.owner,lambda:True)
        self.assertEqual(self.target.read_bytes(),raw);self.assertTrue(self.owner.exists())
    def test_concurrent_change(self):
        old=self.target.read_bytes();new=fixture([])
        original=d.private_temp
        def changed(p,n):
            temp=original(p,n);p.write_bytes(fixture([OTHER],bom=False));return temp
        with patch.object(d,'private_temp',changed),self.assertRaises(d.Conflict):d.atomic_replace(self.target,old,new,lambda:False)
        self.assertEqual(self.target.read_bytes(),fixture([OTHER],bom=False))
        self.assertFalse(list(self.dir.glob('.AudienceMonitor-*.tmp')))
    def test_failed_replace_and_recovery(self):
        old=self.target.read_bytes()
        with patch.object(d,'atomic_replace',side_effect=d.DockError('fault')),self.assertRaises(d.DockError):self.add()
        self.assertEqual(self.target.read_bytes(),old);u=d.owner_read(self.owner)['uuid'];self.add();self.assertEqual(d.parse_docks(self.target.read_bytes())[1][-1]['uuid'],u)
    @unittest.skipIf(os.name=='nt','symlink fixture needs privilege on some Windows')
    def test_symlink_hardlink_reject(self):
        old=self.target.read_bytes();outside=self.root/'outside.ini';outside.write_bytes(old);self.target.unlink();self.target.symlink_to(outside)
        with self.assertRaises(d.DockError):self.add()
        self.target.unlink();os.link(outside,self.target)
        with self.assertRaises(d.DockError):self.add()
        self.assertEqual(outside.read_bytes(),old)
    def test_other_portable_path(self):
        self.add();other=self.root/'portable'/'obs-studio';other.mkdir(parents=True);(other/'user.ini').write_bytes(fixture([]));(other/'global.ini').write_bytes(global_bytes())
        with self.assertRaises(d.Conflict):d.install_dock(other/'user.ini',self.owner,lambda:False)
        self.assertEqual(d.parse_docks((other/'user.ini').read_bytes())[1],[])
    def test_owned_legacy_port_migration(self):
        old=self.target.read_bytes();self.add();prior=d.owner_read(self.owner);prior={'version':1,'config':prior['config'],'uuid':prior['uuid']};self.owner.write_text(json.dumps(prior))
        _,entries=d.parse_docks(self.target.read_bytes());entries[-1]['url']=d.LEGACY_URL;entries[-1]['custom']='retain'
        legacy=fixture(entries);self.target.write_bytes(legacy)
        res,backup=self.add();self.assertEqual(res,'migrated');self.assertEqual(backup.read_bytes(),legacy)
        raw=self.target.read_bytes();new=d.parse_docks(raw)[1];self.assertEqual(new[0],OTHER);self.assertEqual(new[-1]['uuid'],prior['uuid']);self.assertEqual(new[-1]['url'],d.URL);self.assertEqual(new[-1]['custom'],'retain');self.assertEqual(d.owner_read(self.owner),prior)
        self.assertEqual(self.add(),('owned',None));self.assertEqual(self.target.read_bytes(),raw)
        self.assertEqual([x for x in legacy.splitlines() if not x.startswith(b'ExtraBrowserDocks=')],[x for x in raw.splitlines() if not x.startswith(b'ExtraBrowserDocks=')])
        self.assertEqual(d.uninstall_dock(self.owner,lambda:False)[0],'removed')
    def test_unowned_legacy_no_migration(self):
        raw=fixture([OTHER,{'title':d.TITLE,'url':d.LEGACY_URL,'uuid':'4'*32}]);self.target.write_bytes(raw)
        with self.assertRaises(d.Conflict):self.add()
        self.assertFalse(self.owner.exists());self.assertEqual(raw,self.target.read_bytes())
    def test_remove_owned_legacy(self):
        self.add();prior=d.owner_read(self.owner);self.owner.write_text(json.dumps({'version':1,'config':prior['config'],'uuid':prior['uuid']}));_,entries=d.parse_docks(self.target.read_bytes());entries[-1]['url']=d.LEGACY_URL;self.target.write_bytes(fixture(entries))
        self.assertEqual(d.uninstall_dock(self.owner,lambda:False)[0],'removed');self.assertEqual(d.parse_docks(self.target.read_bytes())[1],[OTHER])
    def test_migration_running_or_other_new_url(self):
        self.add();prior=d.owner_read(self.owner);self.owner.write_text(json.dumps({'version':1,'config':prior['config'],'uuid':prior['uuid']}));_,entries=d.parse_docks(self.target.read_bytes());entries[-1]['url']=d.LEGACY_URL
        legacy=fixture(entries);self.target.write_bytes(legacy)
        with self.assertRaises(d.Running):d.install_dock(self.target,self.owner,lambda:True)
        self.assertEqual(self.target.read_bytes(),legacy)
        entries.append({'title':'Manual','url':d.URL,'uuid':'2'*32});raw=fixture(entries);self.target.write_bytes(raw)
        with self.assertRaises(d.Conflict):self.add()
        self.assertEqual(self.target.read_bytes(),raw)
    def test_alternate_port_migrations_and_absent(self):
        self.add();prior=d.owner_read(self.owner);old=self.target.read_bytes()
        res,bak=d.repair_owned_dock(self.owner,lambda:False,port=18770)
        self.assertEqual(res,'migrated');self.assertEqual(bak.read_bytes(),old);self.assertEqual(d.owner_read(self.owner)['uuid'],prior['uuid'])
        self.assertEqual(d.parse_docks(self.target.read_bytes())[1][-1]['url'],d.dock_url(18770))
        self.assertEqual(d.repair_owned_dock(self.owner,lambda:False,port=18770),('owned',None))
        self.assertEqual(d.repair_owned_dock(self.owner,lambda:False,port=18771)[0],'migrated')
        self.assertEqual(d.parse_docks(self.target.read_bytes())[1][-1]['url'],d.dock_url(18771))
        self.assertEqual(d.uninstall_dock(self.owner,lambda:False)[0],'removed')
        self.add();self.target.write_bytes(fixture([OTHER]));self.assertEqual(d.repair_owned_dock(self.owner,lambda:False,port=18770),('absent',None))
        self.assertEqual(d.parse_docks(self.target.read_bytes())[1],[OTHER])
if __name__=='__main__':unittest.main()
