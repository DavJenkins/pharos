#!/usr/bin/env python3
"""Install the read-only reference publisher checker."""
import os
from pathlib import Path
import subprocess
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from deploy.install_update_worker import install

SERVICE = '''[Unit]
Description=Data Ark reference publisher checks
After=network-online.target
Wants=network-online.target
ConditionPathIsMountPoint=/mnt/storage

[Service]
Type=oneshot
User=admin
Group=admin
WorkingDirectory=/opt/dataark
ExecStart=/opt/dataark/venv/bin/python -u /opt/dataark/tools/check_reference_sources.py
StateDirectory=dataark/reference-checks dataark/collection-changes
StateDirectoryMode=0770
Nice=10
CPUWeight=10
IOWeight=10
MemoryMax=256M
TimeoutStartSec=6h
NoNewPrivileges=true
ProtectSystem=strict
ProtectHome=true
PrivateTmp=true
ReadOnlyPaths=/mnt/storage /opt/dataark
'''
TIMER = '''[Unit]
Description=Schedule Data Ark reference publisher checks
[Timer]
OnCalendar=*-*-* 03:00:00
Persistent=true
RandomizedDelaySec=10min
Unit=dataark-reference-checks.service
[Install]
WantedBy=timers.target
'''

AUTO_SERVICE = '''[Unit]
Description=Data Ark verified library updates
After=network-online.target
Wants=network-online.target
ConditionPathIsMountPoint=/mnt/storage

[Service]
Type=oneshot
WorkingDirectory=/opt/dataark
ExecStart=/opt/dataark/venv/bin/python -u /opt/dataark/tools/publisher_review.py --automatic
Nice=10
CPUWeight=10
IOWeight=10
MemoryMax=900M
CPUQuota=150%
OOMScoreAdjust=500
OOMPolicy=stop
Environment=GOMEMLIMIT=550MiB GOGC=50 GOMAXPROCS=2
TimeoutStartSec=6h
'''

AUTO_TIMER = '''[Unit]
Description=Schedule verified automatic publisher updates

[Timer]
OnCalendar=*-*-* 04:00:00
Persistent=true
RandomizedDelaySec=10min
Unit=dataark-publisher-auto.service
OnUnitInactiveSec=1h

[Install]
WantedBy=timers.target
'''


RETRY_SERVICE = SERVICE.replace('reference publisher checks', 'due failed publisher retries').replace('check_reference_sources.py\n', 'check_reference_sources.py --failed-only\n')
RETRY_TIMER = """[Unit]
Description=Retry only due failed Data Ark publisher checks
[Timer]
OnBootSec=1h
OnUnitInactiveSec=1h
Unit=dataark-reference-retry.service
[Install]
WantedBy=timers.target
"""


def main():
    if os.geteuid() != 0: raise SystemExit('Run as root on the Ark')
    for name, content in [('service', SERVICE), ('timer', TIMER)]:
        install(Path('/etc/systemd/system/dataark-reference-checks.' + name), content)
    for name, content in [('service', AUTO_SERVICE), ('timer', AUTO_TIMER)]:
        install(Path('/etc/systemd/system/dataark-publisher-auto.' + name), content)
    install(Path('/etc/systemd/system/dataark-reference-retry.service'), RETRY_SERVICE)
    install(Path('/etc/systemd/system/dataark-reference-retry.timer'), RETRY_TIMER)
    subprocess.run(['systemctl', 'daemon-reload'], check=True)
    subprocess.run(['systemctl', 'enable', '--now', 'dataark-reference-checks.timer', 'dataark-publisher-auto.timer', 'dataark-reference-retry.timer'], check=True)

if __name__ == '__main__': main()
