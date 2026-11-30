#!/usr/bin/env python3
"""Install reviewed offline software using the existing verified bundle machinery."""
import argparse,json,shutil,subprocess,tempfile,sys,zipfile,re
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from tools.dej_offerings import install,validate,verified,fetch
from tools.install_communication import register
from tools.content_lock import acquire
from app.services.manifest import load_manifest,atomic_write
from tools.library_removal import serialize
CATALOGUE=ROOT/'deploy/reference/software-utilities.json'

def relocate_reader(manifest):
    for asset in manifest.get('assets',[]):
        if asset['id']=='kiwix-windows-reader':asset['repository_id']='software-utilities'
    for repository in manifest.get('repositories',[]):
        if repository['id']=='technical-qa':repository['description']='Electronics and Unix/Linux questions and answers, with local Kiwix access.'
    software=[r for r in manifest['repositories'] if r['id']=='software-utilities']
    others=[r for r in manifest['repositories'] if r['id']!='software-utilities']
    manifest['repositories']=software+others
    return manifest

def verify_publisher(config,cache):
    files=validate(config)
    checks=config['verification'].get('signature_checks')
    if checks is None:
        checks=[{'key':'software/gpg4win/publisher-keys.asc','file':'software/gpg4win/'+name,'signature':'software/gpg4win/'+name+'.sig','fingerprint':config['verification']['key_fingerprint']} for name in config['verification']['signed_artifacts']]
    if not checks:raise ValueError('Publisher signature checks are required')
    for check in checks:
        if not re.fullmatch(r'[A-F0-9]{40,64}',check['fingerprint']):raise ValueError('Invalid publisher fingerprint')
        for field in ('key','file','signature'):
            if check[field] not in files or not verified(cache/check[field],files[check[field]]):
                raise ValueError('Unverified publisher verification input')
        with tempfile.TemporaryDirectory(prefix='ark-publisher-keys-') as home:
            command=['gpg','--homedir',home,'--batch','--no-auto-key-retrieve']
            key=cache/check['key']
            if check.get('key_archive'):
                with zipfile.ZipFile(key) as archive:
                    names=[name for name in archive.namelist() if name.endswith('.asc')]
                    if len(names)!=1:raise ValueError('Publisher archive must contain one public key')
                    info=archive.getinfo(names[0])
                    if info.file_size>65536:raise ValueError('Publisher key exceeds limit')
                    key=Path(home)/'publisher.asc';key.write_bytes(archive.read(names[0]))
            subprocess.run(command+['--import',str(key)],check=True,capture_output=True)
            result=subprocess.run(command+['--status-fd','1','--verify',str(cache/check['signature']),str(cache/check['file'])],check=True,capture_output=True,text=True)
            signatures=[line.split()[2:] for line in result.stdout.splitlines() if line.startswith('[GNUPG:] VALIDSIG ')]
            if len(signatures)!=1 or check['fingerprint'] not in (signatures[0][0],signatures[0][-1]):
                raise ValueError('Unexpected software publisher signing key')

def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--cache',type=Path);args=parser.parse_args()
    config=json.loads(CATALOGUE.read_text());files=validate(config);root=Path(load_manifest(ROOT/'dataark.yaml')['system']['base_mount'])
    if not root.is_mount():raise SystemExit('Content storage must be mounted')
    with Path('/var/lib/dataark/updates/worker.lock').open('a') as lock:
        acquire(lock)
        (root/'software').mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(prefix='.software-cache-',dir=root/'software') as name:
            cache=Path(name)
            for relative,item in files.items():
                source=args.cache/relative if args.cache else root/relative
                target=cache/relative;target.parent.mkdir(parents=True,exist_ok=True)
                if verified(source,item):shutil.copyfile(source,target)
                else:target.write_bytes(fetch(item))
            verify_publisher(config,cache)
            install(config,root,cache)
        register(config,already_locked=True,preserve_removed=True)
        manifest=relocate_reader(load_manifest(ROOT/'dataark.yaml'))
        atomic_write(ROOT/'dataark.yaml',serialize(manifest).encode())
    print('Verified software installed; Kiwix reader moved without copying or deleting its files.')

if __name__=='__main__':main()
