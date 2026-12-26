#!/usr/bin/env python3
"""Publish a source fingerprint and the UTC publication time, without secrets."""
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import subprocess
import re
import os
import tempfile

ROOT=Path(__file__).resolve().parents[1]

def git(*args):
    try:
        return subprocess.check_output(['git','-c','safe.directory='+str(ROOT),'-C',str(ROOT),*args],text=True,stderr=subprocess.DEVNULL,timeout=5).strip()
    except (OSError,subprocess.SubprocessError):return ''

def previous_identity():
    try:
        value=json.loads((ROOT/'app/static/assets/build-info.json').read_text())
        if not isinstance(value,dict):return {}
        if value.get('deployment_kind') not in ('prototype_checkpoint','signed_release') and not value.get('software_package_manifest_sha256'):return {}
        if not re.fullmatch(r'[0-9a-f]{40}',value.get('revision','')):return {}
        identity={k:value[k] for k in ('revision','branch','source_date','deployed_at','deployment_kind','software_package_manifest_sha256') if k in value}
        identity.setdefault('deployed_at',value.get('published_at'))
        identity.setdefault('deployment_kind','signed_release')
        return identity
    except (OSError,ValueError,TypeError):return {}


def build_info(identity=None):
    digest=hashlib.sha256()
    for directory in ('app','tools','deploy'):
        for path in sorted((ROOT/directory).rglob('*')):
            if not path.is_file() or any(part in ('vendor','__pycache__','.git') for part in path.parts):continue
            if path.suffix not in ('.py','.js','.css','.html','.sh'):continue
            digest.update(path.relative_to(ROOT).as_posix().encode()+b'\0'+path.read_bytes()+b'\0')
    revision=git('rev-parse','HEAD');branch=git('branch','--show-current')
    if not revision or branch=='ark-local':
        try:revision=json.loads((ROOT/'config/installed-software.json').read_text())['revision']
        except (OSError,ValueError,KeyError):pass
    value={'schema':1,'revision':revision,'branch':branch,
            'source_date':git('show','-s','--format=%cI','HEAD'),
            'source_fingerprint':digest.hexdigest(),'published_at':datetime.now(timezone.utc).isoformat(timespec='seconds')}
    value.update(previous_identity())
    if identity:
        if not re.fullmatch(r'[0-9a-f]{40}',identity.get('revision','')):raise ValueError('Use the full deployed checkpoint revision')
        if identity.get('deployment_kind') not in ('prototype_checkpoint','signed_release'):raise ValueError('Identify the deployment kind')
        if not isinstance(identity.get('branch'),str) or not 1<=len(identity['branch'])<=128:raise ValueError('Specify a deployment branch')
        stamp=datetime.fromisoformat(identity['source_date'])
        if stamp.tzinfo is None:raise ValueError('Source date must include its timezone')
        value.update({k:identity[k] for k in ('revision','branch','source_date','deployment_kind')})
        value['deployed_at']=value['published_at']
        value.pop('software_package_manifest_sha256',None)
    return value

def write(info,web=None):
    targets=[ROOT/'app/static/assets/build-info.json']
    if web is not None:targets.append(Path(web)/'assets/build-info.json')
    raw=(json.dumps(info,indent=2)+'\n').encode()
    for target in targets:
        if target.is_symlink():raise ValueError('Build metadata cannot be a symlink')
        target.parent.mkdir(parents=True,exist_ok=True);prior=target.stat() if target.exists() else None
        with tempfile.NamedTemporaryFile(dir=target.parent,prefix='.build-info-',delete=False) as f:temp=Path(f.name);f.write(raw)
        try:
            temp.chmod(0o644)
            if prior and hasattr(os,'geteuid') and os.geteuid()==0:os.chown(temp,prior.st_uid,prior.st_gid)
            os.replace(temp,target)
        finally:temp.unlink(missing_ok=True)


if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--revision');parser.add_argument('--branch');parser.add_argument('--source-date')
    parser.add_argument('--deployment-kind',choices=['prototype_checkpoint','signed_release'])
    parser.add_argument('--publish-web',action='store_true',help='Also update the installed public metadata atomically')
    args=parser.parse_args();fields=[args.revision,args.branch,args.source_date,args.deployment_kind]
    if any(fields) and not all(fields):parser.error('Supply revision, branch, source date and deployment kind together')
    identity=dict(zip(['revision','branch','source_date','deployment_kind'],fields)) if all(fields) else None
    write(build_info(identity),Path('/var/www/html') if args.publish_web else None)
