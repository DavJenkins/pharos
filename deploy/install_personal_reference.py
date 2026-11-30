#!/usr/bin/env python3
"""Initialize caretaker-owned private storage. No documents or defaults imported."""
import os
from pathlib import Path
import pwd
import subprocess
ROOT=Path(__file__).resolve().parents[1]

def main():
    if os.geteuid()!=0:raise SystemExit('Run the private storage installer with sudo.')
    account=pwd.getpwnam('admin');folder=Path('/var/lib/dataark/personal-reference')
    if folder.is_symlink():raise SystemExit('Private storage cannot be a symlink')
    folder.mkdir(parents=True,exist_ok=True,mode=0o700);folder.chmod(0o700);os.chown(folder,account.pw_uid,account.pw_gid)
    subprocess.run(['runuser','-u','admin','--',str(ROOT/'venv/bin/python'),'-B','-c','from app.services.personal_reference import initialize; initialize()'],cwd=ROOT,check=True)
    print('Private reference storage initialized; no household configuration imported.')

if __name__=='__main__':main()
