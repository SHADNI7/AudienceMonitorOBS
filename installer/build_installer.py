"""Exact portable payload -> NSIS source manifests and Win64 installer. No admin."""
import argparse,hashlib,os,subprocess,zipfile
from pathlib import Path,PurePosixPath
D=Path(__file__).resolve().parent

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--portable',type=Path,required=True);ap.add_argument('--makensis',type=Path,required=True);ap.add_argument('--nsis-dir',type=Path);args=ap.parse_args();stage=D/'stage';stage.mkdir(exist_ok=True)
    paths=[]
    with zipfile.ZipFile(args.portable) as z:
        if z.testzip():raise SystemExit('Portable CRC failed')
        for name in z.namelist():
            rel=PurePosixPath(name).relative_to('AudienceMonitorOBS')
            if rel.is_absolute() or '..' in rel.parts or not rel.parts or any(any(c in p for c in '\\:$"') for p in rel.parts):raise SystemExit('Unsafe archive path')
            if name.endswith('/'):continue
            p=stage.joinpath(*rel.parts);p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(z.read(name));paths.append(rel)
    assert len(set(paths))==len(paths)
    install=[];delete=[];dirs=set()
    for rel in sorted(paths):
        parent='\\'.join(rel.parent.parts);dest='$INSTDIR'+('\\'+parent if parent else '');install.extend([f' SetOutPath "{dest}"',f' File "stage/{rel.as_posix()}"']);delete.append(f' !insertmacro DeleteOwned "$INSTDIR\\'+str(rel).replace('/','\\')+'"')
        for pp in rel.parents:
            if pp.parts:dirs.add(pp)
    for rel in sorted(dirs,key=lambda x:(-len(x.parts),str(x))):delete.append(' RMDir "$INSTDIR\\'+str(rel).replace('/','\\')+'"')
    (D/'payload.nsh').write_text('\n'.join(install)+'\n');(D/'delete.nsh').write_text('\n'.join(delete)+'\n')
    manifest={str(r):hashlib.sha256(stage.joinpath(*r.parts).read_bytes()).hexdigest() for r in paths}
    (D/'payload.sha256').write_text(''.join(f'{v}  {r}\n' for r,v in sorted(manifest.items())))
    env=os.environ.copy()
    if args.nsis_dir:env['NSISDIR']=str(args.nsis_dir.resolve())
    subprocess.run([str(args.makensis.resolve()),'-V3','Setup.nsi'],cwd=D,env=env,check=True)
    exe=D.parent.parent/'AudienceMonitorOBS_Setup_0.2.9_x64.exe';print(hashlib.sha256(exe.read_bytes()).hexdigest(),exe,exe.stat().st_size)
if __name__=='__main__':main()
