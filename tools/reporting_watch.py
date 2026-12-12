#!/usr/bin/env python3
"""Five-minute local status probe; no external services or automatic repairs.

One GET (256 KiB / eight-second bound). Planned software/recovery operations
are deferred. Errors and confirmed recovery use the existing bounded journal.
"""
import json
from pathlib import Path
import subprocess
import sys
from urllib.request import urlopen
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app.services.reporting import transition

URL='http://127.0.0.1/api/status'
MAX_BYTES=256*1024

def check(fetch=urlopen):
    try:
        response=fetch(URL,timeout=8)
        with response:
            raw=response.read(MAX_BYTES+1)
            if len(raw)>MAX_BYTES:raise ValueError('Oversized status response')
            value=json.loads(raw)
            if not isinstance(value,dict) or not isinstance(value.get('status'),dict):raise ValueError('Invalid status response')
    except Exception as error:
        transition('status_api',error,preserve_cause=True)
        return False
    transition('status_api')
    return True

def main():
    for unit in ['dataark-software-update.service','dataark-recovery.service']:
        try:
            result=subprocess.run(['/usr/bin/systemctl','is-active',unit],capture_output=True,text=True,timeout=3)
            if result.stdout.strip() in ('active','activating','reloading'):return
        except (OSError,subprocess.TimeoutExpired):pass
    check()

if __name__=='__main__':main()
