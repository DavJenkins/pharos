"""Publish one explicitly reviewed manufacturer PDF through the existing library."""
import copy
import fcntl
import pwd
import stat
from contextlib import contextmanager
import hashlib
import os
from pathlib import Path
import tempfile
import subprocess
from app.services import personal_reference as private
from app.services import configuration as config


@contextmanager
def private_account():
    """Parse caretaker-owned SQLite/PDF input with caretaker privileges."""
    original=os.geteuid()
    if original==0:os.seteuid(pwd.getpwnam('admin').pw_uid)
    try:yield
    finally:
        if original==0:os.seteuid(original)


def publish(payload):
    with private_account():
        path=private.STORE/'.public-reference.lock'
        fd=os.open(path,os.O_CREAT|os.O_RDWR|os.O_NOFOLLOW|os.O_NONBLOCK,0o600)
    with os.fdopen(fd,'r+') as lock:
        if not stat.S_ISREG(os.fstat(lock.fileno()).st_mode):raise ValueError('Reference lock must be a regular private file')
        try:fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:raise ValueError('Another reference publication is running; wait and retry') from None
        return _publish(payload)


def finish(token,success):
    with private_account():private.finish_public_preview(token,success)


def finish_intake(plan):
    if plan.get('intake'):
        from app.services import browser_intake
        try:
            with private_account():browser_intake.discard(plan['intake'])
        except OSError:pass  # Queued publication remains successful; staging expires.


def _publish(payload):
    if not isinstance(payload,dict) or set(payload)!={'action','token','confirm_public'} or payload['action']!='publish_reference' or payload['confirm_public'] is not True:raise ValueError('Explicitly confirm a reviewed public reference')
    token=payload['token'];claimed=False;created=False;target=None;asset=None
    try:
        with private_account():
            plan,source=private.claim_public_preview(token);content=source.read_bytes()
        claimed=True;asset=plan['asset']
        private.identity(asset['id'])
        if asset['relative_path']!='reference-manuals/'+asset['id']+'.pdf' or asset['service_endpoint']!='/library-files/'+asset['relative_path']:raise ValueError('Unsafe reviewed reference destination')
        raw,live=config.current()
        existing=next((a for a in live['assets'] if not a.get('removed') and (a['id']==asset['id'] or (asset.get('download_url') and a.get('download_url')==asset['download_url'])) and a.get('category')=='pdf_reference'),None)
        if existing:
            finish(token,True);claimed=False;finish_intake(plan)
            return {'message':'This publisher document is already registered in the reference library. Its current edition was retained.','asset_id':existing['id'],'url':existing.get('service_endpoint','/library-files/'+existing['relative_path'])}
        if plan.get('intake') and not any(r['id']==asset['repository_id'] and r.get('category')=='content_sources' and not r.get('removed') for r in live['repositories']):raise ValueError('Destination collection changed; preview again')
        mount=Path(live['system']['base_mount'])
        if mount==Path('/') or mount.is_symlink() or not mount.is_mount():raise ValueError('The configured content drive must be mounted before publishing a reference')
        with private_account():
            folder=mount/'reference-manuals'
            if folder.is_symlink():raise ValueError('Reference directory cannot be a symlink')
            new_folder=not folder.exists();folder.mkdir(exist_ok=True)
            if new_folder:folder.chmod(0o755)
            target=folder/(asset['id']+'.pdf')
            if target.is_symlink():raise ValueError('Public reference cannot be a symlink')
            if hashlib.sha256(content).hexdigest()!=asset['expected_hash']:raise ValueError('The reviewed PDF changed before publication')
            if target.exists():
                if hashlib.sha256(target.read_bytes()).hexdigest()!=asset['expected_hash']:raise ValueError('A different public edition already occupies this reference path')
            else:
                if __import__('shutil').disk_usage(mount).free<len(content)+256*1024**2:raise ValueError('Content storage needs more free space before publication')
                with tempfile.NamedTemporaryFile(dir=folder,prefix='.reference-',delete=False) as file:
                    temporary=Path(file.name);file.write(content);file.flush();os.fsync(file.fileno())
                try:temporary.chmod(0o644);os.replace(temporary,target);created=True
                finally:temporary.unlink(missing_ok=True)
        data=copy.deepcopy(config.public(live))
        repository=next((r for r in data['repositories'] if r['id']=='repairs'),None)
        if repository is None and not plan.get('intake'):
            data['repositories'].append({'id':'repairs','category':'content_sources','title':'Repairs & Maintenance','description':'Manufacturer reference manuals and practical repair information.','artwork':{'path':'app/static/assets/icons/Repair.png','alt':'Repairs and maintenance'},'links':[],'update_policy':'manual','refresh_interval':'never'})
        elif repository is not None and not plan.get('intake'):repository['enabled']=True
        if plan.get('intake'):
            next(r for r in data['repositories'] if r['id']==asset['repository_id'])['enabled']=True
        if any(a['id']==asset['id'] for a in data['assets']):raise ValueError('Reference identity conflicts with an existing asset; review it in Manage Library')
        data['assets'].append(asset)
        job=config.queue(config.dump(data),config.revision(raw))
        subprocess.run(['/usr/bin/systemctl','start','--no-block','dataark-configuration-publish.service'],check=True,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=15)
        finish(token,True);claimed=False
        finish_intake(plan)
        private.notify('public_reference_queued')
        return {'message':'Reference queued for library publication.','state':'queued','id':job['id'],'asset_id':asset['id'],'url':asset['service_endpoint']}
    except BaseException:
        if created and target is not None:
            # A failed rollback may have left the asset registered. Do not break it.
            try:registered=any(a['id']==asset['id'] for a in config.current()[1]['assets'])
            except (OSError,ValueError):registered=True
            if not registered and config.status().get('state') not in ('queued','publishing'):
                with private_account():target.unlink(missing_ok=True)
        if claimed:finish(token,False)
        raise
