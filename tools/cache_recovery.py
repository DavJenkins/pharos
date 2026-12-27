"""One verified Pillow cache repair, then latch recurrence for caretaker review.

No package downloads, source edits, network calls or broad cache deletion.
Only current-interpreter PIL bytecode named by installed package metadata is
eligible. State and a single <=8 MiB evidence copy survive service restarts.
"""
import base64
from contextlib import contextmanager
import hashlib
import importlib.metadata
import importlib.util
import json
import marshal
import os
from pathlib import Path
from importlib._bootstrap_external import _code_to_hash_pyc
import re
import subprocess
import sys
import tempfile
import time
import types

STATE=Path('/var/lib/dataark/cache-recovery')
LIMIT=8*1024**2
SCAN_LIMIT=64*1024**2
HELP='/docs/20-Administration/Support.html#automatic-decoder-cache-recovery'
MESSAGES={
 'repair_started':'Pillow cache corruption detected; one verified repair is starting.',
 'recovered':'Pillow cache repaired and validated; maintenance can retry.',
 'repeated':'Pillow cache corruption recurred. Automatic repair is locked; inspect storage and the retained cache evidence.',
 'verification_failed':'Pillow source verification failed. No automatic cache repair was made.',
 'unidentified':'Python cache corruption is outside the supported single-Pillow-cache repair. Caretaker inspection is required.',
 'validation_failed':'Pillow cache repair did not pass fresh-process validation. Automatic repair is locked.',
 'decoder_unavailable':'Pillow decoder validation failed for a reason other than a supported damaged cache. No repair was attempted.',
 'state_unavailable':'Cache recovery state is unavailable or invalid. Automatic repair is disabled.',
 'acknowledged':'Caretaker confirmed decoder health; the next single repair is authorized.',
}

class RecoveryError(RuntimeError):pass


def probe():
    script="""import sys
try:
 from PIL import Image,features
 from io import BytesIO
 Image.init()
 assert features.check('webp')
 for fmt in ('PNG','WEBP'):
  sample=BytesIO();Image.new('RGB',(1,1),'white').save(sample,format=fmt)
  with Image.open(BytesIO(sample.getvalue())) as decoded:decoded.load()
except ValueError as e:
 sys.exit(42 if 'bad marshal data' in str(e) else 43)
except Exception:
 sys.exit(43)
"""
    try:r=subprocess.run([sys.executable,'-I','-c',script],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=15)
    except (OSError,subprocess.TimeoutExpired):return 'unavailable'
    return 'healthy' if r.returncode==0 else 'bad_cache' if r.returncode==42 else 'unavailable'


def load():
    path=STATE/'state.json'
    if path.is_symlink():raise ValueError('Recovery state cannot be a symlink')
    if not path.exists():return {'schema':1,'attempted':False,'state':'healthy','reason':''}
    if path.stat().st_size>16384:raise ValueError('Recovery state exceeds limit')
    value=json.loads(path.read_text())
    if not isinstance(value,dict) or value.get('schema')!=1 or type(value.get('attempted')) is not bool or value.get('state') not in ('healthy','repairing','recovered','blocked'):raise ValueError('Invalid recovery state')
    if value.get('reason','') not in ('',*MESSAGES):raise ValueError('Invalid recovery reason')
    return value


def sync_directory(folder):
    if os.name=='posix':
        fd=os.open(folder,os.O_RDONLY|os.O_DIRECTORY)
        try:os.fsync(fd)
        finally:os.close(fd)


def save(value):
    # Root owns the latch; the API needs read access only.
    path=STATE/'state.json'
    if path.is_symlink():raise ValueError('Recovery state cannot be a symlink')
    with tempfile.NamedTemporaryFile(dir=STATE,prefix='.state-',delete=False) as f:
        temp=Path(f.name);f.write((json.dumps(value,sort_keys=True)+'\n').encode());f.flush();os.fsync(f.fileno())
    try:temp.chmod(0o644);os.replace(temp,path);sync_directory(STATE)
    finally:temp.unlink(missing_ok=True)


@contextmanager
def locked():
    import fcntl
    if STATE.is_symlink() or (STATE/'lock').is_symlink():raise ValueError('Recovery directory cannot be a symlink')
    STATE.mkdir(parents=True,exist_ok=True)
    if hasattr(os,'geteuid') and os.geteuid()==0 and STATE.stat().st_uid!=0:raise ValueError('Recovery directory is not root-owned')
    STATE.chmod(0o755)
    with (STATE/'lock').open('a') as stream:
        fcntl.flock(stream,fcntl.LOCK_EX|fcntl.LOCK_NB)
        yield


def announce(value):
    """Bounded durable feed, already consumed by caretaker Events and HA."""
    try:
        from app.services.collection_changes import safe_record
        reason=value['reason'];blocked=value['state'] in ('blocked','repairing')
        safe_record('incident_opened' if blocked else 'incident_resolved',collection_id='ark-system',action='cache_recovery',
                    operation_id='pillow-cache',title=MESSAGES[reason],error_type=reason if blocked else '',activity_key='cache_recovery:pillow')
    except Exception:
        import logging
        logging.getLogger(__name__).warning('Cache recovery event delivery unavailable; persistent local state retained.')


def update(value,state,reason):
    value.update(state=state,reason=reason,updated_at=time.time());save(value);announce(value)


def candidates():
    """Use package records, never paths supplied by tracebacks or requests."""
    dist=importlib.metadata.distribution('Pillow')
    root=Path(importlib.util.find_spec('PIL').origin).parent
    if root.is_symlink() or (root/'__pycache__').is_symlink():raise ValueError('Symlink package')
    damaged=[];scanned=0;entries=[f for f in dist.files or [] if len(f.parts)==2 and f.parts[0]=='PIL' and re.fullmatch(r'[A-Za-z_][A-Za-z_0-9]*[.]py',f.parts[1])]
    if not entries or len(entries)>500:raise ValueError('Unsupported Pillow inventory')
    for entry in entries:
        source=Path(dist.locate_file(entry));cache=Path(importlib.util.cache_from_source(str(source)))
        if source.parent!=root or source.is_symlink() or cache.is_symlink():raise ValueError('Unsupported package path')
        if not cache.exists():continue
        size=cache.stat().st_size;scanned+=size
        if size>LIMIT or scanned>SCAN_LIMIT:raise ValueError('Oversized bytecode inventory')
        raw=cache.read_bytes()
        try:
            if len(raw)<16 or raw[:4]!=importlib.util.MAGIC_NUMBER or not isinstance(marshal.loads(raw[16:]),types.CodeType):raise ValueError('Invalid bytecode')
        except (ValueError,EOFError,TypeError):damaged.append((entry,source,cache,raw))
    return dist,damaged


def verified_source(entry,source):
    if not entry.hash or entry.hash.mode!='sha256' or source.stat().st_size>LIMIT:raise ValueError('No supported source digest')
    data=source.read_bytes();actual=base64.urlsafe_b64encode(hashlib.sha256(data).digest()).decode().rstrip('=')
    if actual!=entry.hash.value:raise ValueError('Source mismatch')
    compile(data,str(source),'exec')
    return hashlib.sha256(data).hexdigest(),data


def ensure():
    """Called at maintenance entry and after a failed child; True only if repaired."""
    try:
        with locked():
            value=load()
            if value['state']=='repairing':update(value,'blocked','validation_failed')
            if value['state']=='blocked':
                announce(value);raise RecoveryError(MESSAGES[value['reason']]+' See '+HELP)
            result=probe()
            if result=='healthy':
                if value.get('reason') in MESSAGES:announce(value)
                return False
            if result!='bad_cache':
                update(value,'blocked','decoder_unavailable');raise RecoveryError(MESSAGES['decoder_unavailable'])
            if value['attempted']:
                update(value,'blocked','repeated');raise RecoveryError(MESSAGES['repeated'])
            try:
                dist,found=candidates()
                if len(found)!=1:raise LookupError()
                entry,source,cache,raw=found[0]
                source_hash,source_bytes=verified_source(entry,source)
            except LookupError:
                update(value,'blocked','unidentified');raise RecoveryError(MESSAGES['unidentified']) from None
            except Exception:
                update(value,'blocked','verification_failed');raise RecoveryError(MESSAGES['verification_failed']) from None
            backup=STATE/'damaged-cache.pyc'
            if backup.exists() or backup.is_symlink():
                update(value,'blocked','unidentified');raise RecoveryError('Previous cache evidence needs caretaker review.')
            st=cache.stat()
            # Consume the attempt before touching bytecode; interruption cannot loop.
            value.update(attempted=True,module='PIL.'+source.stem,package_version=dist.version,source_sha256=source_hash)
            update(value,'repairing','repair_started')
            with backup.open('xb') as f:f.write(raw);f.flush();os.fsync(f.fileno())
            backup.chmod(0o600);sync_directory(STATE)
            temp=cache.with_name('.dataark-verified-cache.pyc')
            if temp.exists() or temp.is_symlink():raise ValueError('Unexpected repair staging file')
            created=False
            try:
                # Compile the captured, verified bytes, never re-read a source
                # that could have changed since its package digest was checked.
                code=compile(source_bytes,str(source),'exec',optimize=sys.flags.optimize)
                bytecode=_code_to_hash_pyc(code,importlib.util.source_hash(source_bytes),checked=True)
                if len(bytecode)>LIMIT:raise ValueError('Oversized replacement cache')
                with temp.open('xb') as f:
                    created=True;f.write(bytecode)
                temp.chmod(st.st_mode&0o777)
                if hasattr(os,'geteuid') and os.geteuid()==0:os.chown(temp,st.st_uid,st.st_gid)
                with temp.open('rb') as f:os.fsync(f.fileno())
                os.replace(temp,cache);sync_directory(cache.parent)
                if hashlib.sha256(source.read_bytes()).hexdigest()!=source_hash:raise ValueError('Source changed during repair')
                if probe()!='healthy':raise ValueError('Fresh process did not validate')
            except Exception:
                update(value,'blocked','validation_failed');raise RecoveryError(MESSAGES['validation_failed']) from None
            finally:
                if created:temp.unlink(missing_ok=True)
            update(value,'recovered','recovered');return True
    except RecoveryError:raise
    except Exception:
        try:
            if 'value' in locals() and value.get('state')=='repairing':update(value,'blocked','validation_failed')
        except Exception:pass
        # Fail closed on a missing/unwritable latch. No repair without a budget.
        try:announce({'state':'blocked','reason':'state_unavailable'})
        except Exception:pass
        raise RecoveryError(MESSAGES['state_unavailable']) from None


def snapshot():
    try:value=load()
    except Exception:return {'state':'blocked','attempted':True,'reason':'state_unavailable','message':MESSAGES['state_unavailable'],'help_url':HELP}
    if value['state'] not in ('blocked','repairing'):
        try:
            from app.services import collection_changes as feed
            if (feed.STATE/'changes.sqlite3').exists():
                with feed.database() as db:row=db.execute("SELECT payload FROM activity WHERE key='cache_recovery:pillow'").fetchone()
                if row and json.loads(row[0]).get('kind')=='incident_opened':
                    return {'state':'blocked','attempted':value['attempted'],'reason':'state_unavailable','message':MESSAGES['state_unavailable'],'help_url':HELP}
        except Exception:pass
    return {key:value[key] for key in ('state','attempted','reason') if key in value} | {'message':MESSAGES.get(value.get('reason'),''),'help_url':HELP}


def acknowledge():
    """Explicit root caretaker action after investigation, never an automatic reset."""
    with locked():
        value=load()
        if probe()!='healthy':raise RecoveryError('Decoder is not healthy; repair/investigate it before resetting the budget.')
        # Keep at most one previous evidence copy plus the next active copy.
        backup=STATE/'damaged-cache.pyc';previous=STATE/'previous-cache.pyc'
        if backup.is_symlink() or previous.is_symlink():raise RecoveryError('Evidence path cannot be a symlink.')
        if backup.exists():os.replace(backup,previous)
        value={'schema':1,'attempted':False,'state':'healthy','reason':'acknowledged','updated_at':time.time()}
        save(value);announce(value)


if __name__=='__main__':
    import argparse
    sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--acknowledge-investigation',action='store_true');args=p.parse_args()
    if os.geteuid()!=0:p.error('Run as root; caretaker investigation is required to reset the budget.')
    try:
        if args.acknowledge_investigation:acknowledge()
        else:ensure()
        print(json.dumps(snapshot()))
    except RecoveryError as e:print(str(e),file=sys.stderr);raise SystemExit(1)
