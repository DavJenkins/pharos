#!/usr/bin/env python3
"""Install the unprivileged, five-minute local status check. No reboot needed."""
from pathlib import Path
import os
import shutil
import subprocess

ROOT=Path(__file__).resolve().parents[1]
SERVICE="""[Unit]
Description=Data Ark local reporting health check
After=dataark.service apache2.service
[Service]
Type=oneshot
User=admin
Group=admin
WorkingDirectory=/opt/dataark
ExecStart=/opt/dataark/venv/bin/python /opt/dataark/tools/reporting_watch.py
TimeoutStartSec=25
NoNewPrivileges=true
"""
TIMER="""[Unit]
Description=Check Data Ark reporting every five minutes
[Timer]
OnBootSec=3min
OnUnitActiveSec=5min
RandomizedDelaySec=20s
[Install]
WantedBy=timers.target
"""

def install():
    if os.geteuid()!=0:raise SystemExit('Run as root')
    backup=Path('/var/backups/dataark/reporting-watch');backup.mkdir(parents=True,exist_ok=True)
    for name,value in [('dataark-reporting-watch.service',SERVICE),('dataark-reporting-watch.timer',TIMER)]:
        p=Path('/etc/systemd/system')/name
        if p.is_symlink():raise ValueError('Reporting unit cannot be a symlink')
        if p.exists() and p.read_text()!=value:shutil.copy2(p,backup/name)
        p.write_text(value);p.chmod(0o644)
    subprocess.run(['systemctl','daemon-reload'],check=True)
    subprocess.run(['systemctl','enable','--now','dataark-reporting-watch.timer'],check=True)
    print('Local reporting check enabled; five-minute interval, no automatic repair or reboot.')

if __name__=='__main__':install()
