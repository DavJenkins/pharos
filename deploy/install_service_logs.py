"""Install the fixed, read-only caretaker journal helper."""
import os
from pathlib import Path
import shutil
import subprocess


def main():
    if os.geteuid()!=0:raise SystemExit('Run as root')
    root=Path(__file__).resolve().parents[1];helper=Path('/usr/local/libexec/dataark-service-logs')
    helper.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(root/'tools/service_logs_helper.py',helper);helper.chmod(0o755);shutil.chown(helper,'root','root')
    rule=Path('/etc/sudoers.d/dataark-service-logs');rule.write_text('admin ALL=(root) NOPASSWD: /usr/local/libexec/dataark-service-logs ""\n');rule.chmod(0o440)
    subprocess.run(['/usr/sbin/visudo','-cf',str(rule)],check=True)


if __name__=='__main__':main()
