"""Installer helper: after stopping own service, revoke Google grant before explicit data purge."""
import os,sys
from pathlib import Path
sys.dont_write_bytecode=True
from app import Service

def main():
    p=Path(os.environ.get('LOCALAPPDATA',''))/'AudienceMonitorOBS'
    if not os.environ.get('LOCALAPPDATA') or not p.is_dir():return 0
    s=Service(p,start=False)
    try:
        s.logout('youtube')
        return 2 if s.youtube_oauth.get('code_detail')=='youtube_revoke_failed' else 0
    except Exception:return 2
    finally:s.close()
if __name__=='__main__':raise SystemExit(main())
