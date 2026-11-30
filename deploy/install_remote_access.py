#!/usr/bin/env python3
"""Install optional caretaker controls; do not install or connect Tailscale."""
import os,subprocess,tempfile
from pathlib import Path
from install_network_admin import install
ROOT=Path(__file__).resolve().parents[1]
def main():
    if os.geteuid()!=0:raise SystemExit('Run as root.')
    if Path('/.dockerenv').exists() or Path('/run/.containerenv').exists():raise SystemExit('Manage remote access on the container host.')
    source=ROOT/'tools/remote_access_helper.py';data=source.read_bytes();compile(data,str(source),'exec')
    rule=b'admin ALL=(root) NOPASSWD: /usr/local/libexec/dataark-remote-access ""\n'
    with tempfile.NamedTemporaryFile() as check:
        check.write(rule);check.flush();subprocess.run(['/usr/sbin/visudo','-cf',check.name],check=True,stdout=subprocess.DEVNULL)
    Path('/usr/local/libexec').mkdir(parents=True,exist_ok=True)
    install(Path('/usr/local/libexec/dataark-remote-access'),data,0o755)
    install(Path('/etc/sudoers.d/dataark-remote-access'),rule,0o440)
    print('Installed optional remote-access controls. Tailscale enrollment and network settings unchanged.')
if __name__=='__main__':main()
