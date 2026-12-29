"""Create source and portable Windows archives; verify the official runtime SHA-256."""
import argparse,hashlib,zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parent
PYTHON_SHA='52b9775fe08eb7344068fb2ea161482cd78fdccbbe921603271cd60aaaec5964'
FILES=['app.py','core.py','launcher.py','privacy_cleanup.py','obs_dock.py','port_state.py','boosty_report.py','boosty_unsubscribe.py','boosty_import.js','sample_boosty_report.csv','sample_unsubscribe_reasons.csv','index.html','privacy.html','README_RU.md','README_EN.md','LICENSE.txt','VERIFICATION.md','Start Audience Monitor.cmd','Run in background.cmd','Stop Audience Monitor.cmd','Open Demo.cmd','Stop Demo.cmd','Diagnostics.cmd','Repair port and dock.cmd','installer/AudienceMonitor.ico','installer/NSIS-NOTICE.txt']
def pack(runtime,out):
    if hashlib.sha256(runtime.read_bytes()).hexdigest()!=PYTHON_SHA:raise SystemExit('Runtime checksum mismatch')
    out.mkdir(parents=True,exist_ok=True)
    portable=out/'AudienceMonitorOBS_0.2.9_Windows_x64.zip';source=out/'AudienceMonitorOBS_0.2.9_Source.zip'
    with zipfile.ZipFile(portable,'w',zipfile.ZIP_DEFLATED,compresslevel=6) as z,zipfile.ZipFile(runtime) as rt:
        for name in FILES:z.write(ROOT/name,'AudienceMonitorOBS/'+(Path(name).name if name.startswith('installer/') else name))
        for name in rt.namelist():
            value=rt.read(name)
            if name=='python314._pth':value=b'python314.zip\r\n.\r\n..\r\n'
            z.writestr('AudienceMonitorOBS/runtime/'+name,value)
    with zipfile.ZipFile(source,'w',zipfile.ZIP_DEFLATED) as z:
        for name in FILES+['package.py','test_monitor.py','test_youtube.py','test_obs_dock.py','test_launcher.py','test_ports.py','test_intervals.py','test_boosty_report.py','test_boosty_unsubscribe.py','tests/ui-unsubscribe.js','tests/ui-ports.js','tests/ui-intervals.js','tests/test_boosty_csv.js','tests/ui-boosty.js','tests/ui-compact.js','tests/ui-smoke.js','tests/ui-real.js','tests/ui-onboarding.js','installer/Setup.nsi','installer/build_installer.py','installer/make_design.py','installer/AudienceMonitor.png','installer/header.bmp','installer/welcome.bmp']:z.write(ROOT/name,'AudienceMonitorOBS/'+name)
    for p in (portable,source):
        with zipfile.ZipFile(p) as z:
            if z.testzip():raise SystemExit('Archive CRC failure')
        print(hashlib.sha256(p.read_bytes()).hexdigest(),p.name,p.stat().st_size)
if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('--runtime',type=Path,required=True,help='python-3.14.11-embed-amd64.zip from python.org');ap.add_argument('--out',type=Path,default=ROOT.parent);a=ap.parse_args();pack(a.runtime,a.out)
