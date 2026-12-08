#!/usr/bin/env python3
"""Prepare, compare and explicitly accept configured publisher candidates.

Only registered source URLs are used. Nothing downloaded is executed. Each
decision is bound to a prepared job and the source revision it reviewed.
"""
from contextlib import contextmanager
import copy
import difflib
import fcntl
import hashlib
import html
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import time
import uuid

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from app.services import reference_checks as checks
from app.services.manifest import load_manifest, inside, atomic_write
from app.services.publisher_review import revision

STATE = Path('/var/lib/dataark/publisher-review')
UPDATES_LOCK = Path('/var/lib/dataark/updates/worker.lock')


def digest(path, progress=None):
    h = hashlib.sha256()
    amount=0;total=path.stat().st_size
    with path.open('rb') as f:
        for chunk in iter(lambda: f.read(4 * 1024**2), b''):
            h.update(chunk);amount+=len(chunk)
            if progress:progress(amount,total)
    return h.hexdigest()


def install_phase(value, phase, done=0, total=0):
    value['install_telemetry']={'phase':phase,'bytes_processed':done,'total_bytes':total}
    if total:value['install_telemetry']['percent']=min(100,done*100/total)
    save(value['asset_id'],value)


def installed_digest(path,value,phase,offset=0,total=None):
    overall=path.stat().st_size if total is None else total
    last=[0]
    def report(done,file_total):
        now=time.monotonic()
        if now-last[0]>=3 or done==file_total:
            install_phase(value,phase,offset+done,overall);last[0]=now
    install_phase(value,phase,offset,overall)
    return digest(path,report)


def installed_copy(source,target,value,phase,offset=0,total=None):
    file_bytes=source.stat().st_size;total=file_bytes if total is None else total;done=0;last=0
    install_phase(value,phase,offset,total)
    with source.open('rb') as reader,target.open('wb') as writer:
        for chunk in iter(lambda:reader.read(4*1024**2),b''):
            writer.write(chunk);done+=len(chunk);now=time.monotonic()
            if now-last>=3 or done==file_bytes:
                writer.flush();install_phase(value,phase,offset+done,total);last=now


def file_version(path):
    stat = path.stat()
    # exFAT inode numbers can change after cache eviction without any file edit.
    # This cheap gate is followed by a full SHA-256 check before applying a decision.
    return [stat.st_size, stat.st_mtime_ns]


def save(asset_id, value):
    import pwd
    STATE.mkdir(parents=True, exist_ok=True)
    STATE.chmod(0o750)
    os.chown(STATE, 0, pwd.getpwnam('admin').pw_gid)
    path = STATE / (asset_id + '.json')
    value['updated_at'] = time.time()
    atomic_write(path, (json.dumps(value, indent=2) + '\n').encode())
    path.chmod(0o640)
    os.chown(path, 0, pwd.getpwnam('admin').pw_gid)


class PublisherBusy(ValueError):
    pass


@contextmanager
def locked(blocking=False):
    STATE.mkdir(parents=True, exist_ok=True)
    with (STATE / 'worker.lock').open('a') as lock:
        try: fcntl.flock(lock, fcntl.LOCK_EX | (0 if blocking else fcntl.LOCK_NB))
        except BlockingIOError: raise PublisherBusy('Another library update is running. Its progress is shown above.') from None
        yield


def asset_record(asset_id):
    manifest = load_manifest(ROOT / 'dataark.yaml')
    asset = next((a for a in manifest['assets'] if a['id'] == asset_id and not a.get('removed')), None)
    if not asset: raise ValueError('Registered collection not found')
    mount = Path(manifest['system']['base_mount'])
    if not mount.is_mount(): raise ValueError('Library storage is not mounted')
    path = inside(mount, asset['relative_path'])
    if not path.is_file() or path.is_symlink(): raise ValueError('Installed reference is not a regular file')
    source = checks.source(asset)
    record = checks.read(checks.STATE, {'sources': {}})['sources'].get(source, {})
    if not source: raise ValueError('No publisher source configured')
    return manifest, asset, mount, path, source, record


AUTOMATIC_SERVICE = 'dataark-publisher-auto.service'
AUTOMATIC_SOURCES = {
    'forms-f1040sb-2025': ('edition', 'f1040sb', r'\bSCHEDULE\s+B\b'),
    'forms-f1040sse-2025': ('edition', 'f1040sse', r'\bSCHEDULE\s+SE\b'),
    'callbook-callsigns-sqlite': ('callbook', None, None),
}


def automatic_candidate(asset_id, source, record, asset=None):
    from urllib.parse import urlsplit
    if asset and asset.get('category') == 'utilities_binaries': return False
    if not source or urlsplit(source).scheme != 'https': return False
    candidate = (record.get('edition_discovery') or {}).get('candidate')
    if not record.get('pending_change') and not candidate: return False
    if candidate:
        if candidate.get('kind') == 'map_extraction':
            date = candidate.get('edition', '')
            return (asset_id == 'osm-massachusetts' and bool(re.fullmatch(r'\d{4}-\d{2}-\d{2}', date))
                    and candidate.get('archive_url') == 'https://build.protomaps.com/'+date.replace('-', '')+'.pmtiles')
        rules = checks.read(ROOT/'deploy/reference/edition-discovery.json', {}).get('rules', {})
        return asset_id in rules and bool(re.fullmatch(r'[a-f0-9]{64}', candidate.get('sha256', '')))
    if asset_id == 'callbook-callsigns-sqlite':
        return source == 'https://data.fcc.gov/download/pub/uls/complete/l_amat.zip' and record.get('status') == 'changed'
    if asset_id == 'callbook-fcc-amateur-source-zip': return False  # Updated with its database.
    return bool(asset and Path(asset.get('relative_path', '')).suffix.lower() in ('.pdf', '.html')
                and record.get('status') == 'changed' and record.get('fingerprint'))


def automatic_decision(value):
    # Equal extracted text is insufficient: diagrams and layout may have changed.
    files=value.get('files') or [{}]
    return 'keep' if (value.get('kind')=='document' and not value.get('edition')
                      and files[0].get('sha256')==value.get('installed_hash')
                      and value.get('installed_hash')) else 'install'


def scheduler_note(state,done=0,total=None):
    folder=STATE/'scheduler';folder.mkdir(parents=True,exist_ok=True)
    atomic_write(folder/'status.json',json.dumps({'state':state,'phase':'Checking publisher update eligibility','units_processed':done,'total_units':total,'unit':'items','observed_at':time.time()}).encode())


@contextmanager
def scheduler_scan():
    scheduler_note('checking')
    try:yield
    finally:scheduler_note('idle')


def automatic_one(excluded=(), issues=None):
    from app.services.publisher_review import status
    if not excluded:
        from app.services.personal_reference import maintain as maintain_personal
        try:maintain_personal()
        except Exception as error:
            # A private-reference fault must not strand unrelated public maintenance.
            if issues is not None:issues.append('equipment-references')
            print('Private reference maintenance needs attention:',type(error).__name__,flush=True)
        from tools.dej_offerings import maintain as maintain_offerings
        try:
            maintain_offerings()
            if (ROOT/'deploy/reference/software-utilities.json').is_file():maintain_offerings(ROOT/'deploy/reference/software-utilities.json')
        except (OSError,ValueError,RuntimeError) as error:
            if issues is not None:issues.append('local-software')
            print('DEJ offering reconciliation failed; installed bundles retained:',str(error)[:300],flush=True)
        from tools.publisher_link_repair import process_pending
        try:process_pending()
        except (PublisherBusy,BlockingIOError):return {'deferred':'busy'}
        flush_source_profile()
    config = checks.settings()
    if not config.get('enabled'): return {'deferred':'disabled'}
    try:
        with locked(), scheduler_scan():
            manifest=load_manifest(ROOT/'dataark.yaml')
            assets=manifest['assets']
            if not excluded and manifest.get('system',{}).get('base_mount'):
                mounted=Path(manifest['system']['base_mount'])
                if mounted.is_mount():
                    with UPDATES_LOCK.open('a') as housekeeping_lock:
                        try:fcntl.flock(housekeeping_lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
                        except BlockingIOError:pass
                        else:
                            from tools.edition_retention import cleanup_staging, resume_cleanup, cleanup_abandoned_maps
                            from tools.maintenance_policy import storage_snapshot
                            reclaimed=cleanup_staging(mounted,STATE,config)
                            reclaimed+=cleanup_abandoned_maps(mounted,STATE,config,[a['relative_path'] for a in assets])
                            resume_cleanup(mounted,STATE,config)
                            try:storage_snapshot(STATE,mounted,force=bool(reclaimed))
                            except (OSError,ValueError,subprocess.SubprocessError):
                                if issues is not None:issues.append('storage-reporting')

            observed=checks.read(checks.STATE, {'sources':{}}).get('sources',{})
            asset_ids={entry['id'] for entry in assets}
            for saved in STATE.glob('*.json'):
                if saved.stem not in asset_ids:
                    try:obsolete=json.loads(saved.read_text())
                    except (OSError,ValueError):continue
                    if obsolete.get('asset_id') and not obsolete.get('transaction') and obsolete.get('state') in ('failed','interrupted','deferred'):
                        obsolete['previous_outcome']={key:obsolete.get(key) for key in ('state','message','updated_at')}
                        obsolete.update(state='superseded',message='This resource is no longer registered; its previous outcome is retained.')
                        save(obsolete['asset_id'],obsolete)
                    continue
                prior=checks.read(saved,{})
                current=observed.get(prior.get('source_url'),{})
                if (prior.get('automatic') and prior.get('state')=='failed' and not prior.get('transaction') and
                    current.get('status')=='unchanged' and not current.get('pending_change') and
                    not (current.get('edition_discovery') or {}).get('candidate')):
                    prior.update(state='superseded',message='No publisher candidate remains pending; installed content retained.')
                    save(prior['asset_id'],prior)
            # Filter the in-memory snapshot before any per-item manifest validation.
            # Most libraries have thousands of unchanged items and few candidates.
            for index,entry in enumerate(assets):
                if index%100==0:scheduler_note('checking',index,len(assets))
                if entry['id'] in excluded or entry.get('removed') or entry.get('update_policy')=='pin_version': continue
                observed_source=checks.source(entry, config)
                observed_record=observed.get(observed_source,{})
                if checks.source_policy(config,observed_source)!='active' or not automatic_candidate(entry['id'],observed_source,observed_record,entry):continue
                asset_id=entry['id']
                try: _, asset, mount, path, source, record = asset_record(asset_id)
                except ValueError: continue
                if asset.get('removed') or asset.get('update_policy') == 'pin_version': continue
                if checks.source_policy(config, source) != 'active' or not automatic_candidate(asset_id, source, record, asset): continue
                old=status(asset_id)
                if old.get('state') in ('queued','preparing','installing'): continue
                if old.get('transaction'):
                    recover(old)
                    _, asset, mount, path, source, record = asset_record(asset_id)
                if old.get('automatic') and old.get('state')=='interrupted':
                    from tools.maintenance_policy import retry_outcome
                    old.update(retry_outcome(TimeoutError('Interrupted maintenance'),old.get('automatic_attempt',1),time.time()))
                    old.update(state='failed',message='Interrupted maintenance will retry after backoff; installed content is retained.')
                    save(asset_id,old)
                current_revision=revision(record)
                if old.get('revision')==revision(record) and (old.get('requires_caretaker') or (old.get('next_retry_at') or 0)>time.time()): continue
                same_failure=old.get('automatic') and old.get('revision')==current_revision and old.get('state') in ('failed','interrupted','deferred')
                if same_failure and 'next_retry_at' not in old and time.time()-old.get('updated_at',0)<6*3600: continue
                if old.get('state')=='ready' and old.get('revision')==current_revision and old.get('installed_version')==file_version(path):
                    value=dict(old, automatic=True, state='installing', decision=automatic_decision(old), operation_started_at=time.time(), message='Installing a verified library update.')
                    job=value['job']
                else:
                    job=uuid.uuid4().hex
                    value={'state':'queued','job':job,'asset_id':asset_id,'title':asset['title'],
                           'source_url':source,'revision':current_revision,'installed_version':file_version(path),
                           'started_at':time.time(),'operation_started_at':time.time(),'automatic':True,
                           'automatic_attempt':old.get('automatic_attempt',0)+1 if same_failure else 1,
                           'worker_pid':os.getpid(), 'worker_boot':Path('/proc/sys/kernel/random/boot_id').read_text().strip(),
                           'worker_birth':Path('/proc/self/stat').read_text().rpartition(')')[2].split()[19],
                           'candidate_edition':((record.get('edition_discovery') or {}).get('candidate') or {}).get('edition'),
                           'message':'Updating library content; the installed copy remains available.'}
                    if asset_id=='osm-massachusetts':
                        fs=subprocess.check_output(['findmnt','-n','-o','FSTYPE','--target',str(mount)],text=True,timeout=10).strip()
                        if fs=='exfat':
                            if shutil.disk_usage(STATE).free < path.stat().st_size+4*1024**3: continue
                            value['system_staging']=True
                save(asset_id,value)
                break
            else: return
    except PublisherBusy:
        return {'deferred':'busy'}  # Routine contention is not a failed service.
    try:
        worker(asset_id,job)
    except Exception:
        pass  # Worker persisted the failure; unrelated sources must continue.
    return asset_id


def automatic():
    from tools.maintenance_policy import cycle_begin, cycle_finish
    from app.services.publisher_review import status
    cycle = cycle_begin(STATE)
    attempted = []
    cycle['auxiliary_failures']=[]
    try:
        for _ in range(32):
            asset_id = automatic_one(attempted, cycle['auxiliary_failures'])
            if isinstance(asset_id,dict):
                cycle['deferral']=asset_id['deferred']
                break
            if asset_id is None: break
            attempted.append(asset_id)
            cycle['results'][asset_id] = status(asset_id).get('state', 'unknown')
        cycle_finish(STATE, cycle, limited=len(attempted)==32)
    except Exception as error:
        cycle['error'] = type(error).__name__
        cycle_finish(STATE, cycle, limited=True)
        raise


def retain_automatic_backup(value, mount):
    if value['kind'] != 'callbook':
        return
    marker = STATE / 'automatic-callbook-backups'
    previous = checks.read(marker, {}).get('jobs', [])
    jobs = [value['job'], *(job for job in previous if job != value['job'])]
    for job in jobs[2:]:
        if not re.fullmatch(r'[a-f0-9]{32}', job):
            continue
        for parent in (mount / '.publisher-review-backups', STATE / 'configuration-backups'):
            path = parent / job
            if path.is_dir() and not path.is_symlink() and path.resolve().parent == parent.resolve():
                shutil.rmtree(path)
    atomic_write(marker, json.dumps({'jobs': jobs[:2]}).encode())


def notify(value):
    from app.services.collection_changes import safe_record
    kind = {'queued': 'queued', 'preparing': 'downloading', 'ready': 'verifying',
            'installing': 'activating', 'installed': 'installed', 'kept': 'configuration_published', 'failed': 'failed'}[value['state']]
    safe_record(kind, collection_id=value['asset_id'], title=value['title'],
                operation_id=value['job'], action='publisher_auto_update' if value.get('automatic') else 'publisher_review', activity_key='publisher_review')


def submit(payload):
    if not isinstance(payload, dict) or set(payload) != {'action', 'asset_id', 'decision', 'job'}:
        raise ValueError('Invalid publisher review request')
    asset_id = payload['asset_id']
    if not isinstance(asset_id, str) or not re.fullmatch(r'[a-zA-Z0-9_-]{1,160}', asset_id): raise ValueError('Invalid collection')
    if payload['decision'] not in ('prepare', 'update', 'install', 'keep'): raise ValueError('Invalid review decision')
    from app.services.publisher_review import status
    with locked():
        old = status(asset_id)
        if old.get('state') in ('interrupted', 'failed') and old.get('transaction'):
            recover(old)
        if old.get('state') in ('queued', 'preparing', 'installing'):
            # A dead worker must not leave a permanent spinner.
            unit = old.get('worker_unit') or (AUTOMATIC_SERVICE if old.get('automatic') else 'dataark-publisher-review-' + old['job'])
            active = subprocess.run(['systemctl', 'is-active', '--quiet', unit]).returncode == 0
            if active: raise ValueError('This review is already running')
            old.update(state='failed', message='Review was interrupted. Prepare it again.'); save(asset_id, old)
        manifest, asset, mount, path, source, record = asset_record(asset_id)
        if payload['decision'] in ('prepare','update'):
            job = uuid.uuid4().hex
            value = {'state': 'queued', 'job': job, 'asset_id': asset_id, 'title': asset['title'],
                     'source_url': source, 'revision': revision(record), 'installed_version': file_version(path),
                     'started_at': time.time(), 'operation_started_at': time.time(),
                     'message': 'Queued: preparing a verified comparison. Installed copy remains available.'}
            if old.get('installed_version') == value['installed_version'] and re.fullmatch(r'[a-f0-9]{64}',old.get('installed_hash','')):
                value['installed_hash']=old['installed_hash']
            if payload['decision']=='update':
                if not automatic_candidate(asset_id, source, record, asset): raise ValueError('This source needs a supported verified update adapter or a new successful publisher check. Installed content is retained.')
                value['automatic']=True
                value['worker_unit']='dataark-publisher-review-'+job
            if asset_id == 'osm-massachusetts':
                filesystem=subprocess.check_output(['findmnt','-n','-o','FSTYPE','--target',str(mount)],text=True,timeout=10).strip()
                if filesystem == 'exfat':
                    if shutil.disk_usage(STATE).free < path.stat().st_size+4*1024**3:
                        raise ValueError('This exFAT library needs sufficient Linux-system-drive scratch space to build the map safely')
                    value['system_staging']=True
            value['candidate_edition'] = (record.get('edition_discovery') or {}).get('candidate',{}).get('edition') if (record.get('edition_discovery') or {}).get('candidate') else None
        else:
            if old.get('state') != 'ready' or payload['job'] != old.get('job'): raise ValueError('Prepare and review this candidate first')
            if revision(record) != old['revision'] or file_version(path) != old['installed_version']:
                raise ValueError('Source or installed file changed. Prepare a fresh comparison.')
            value = dict(old, state='installing', decision=payload['decision'], operation_started_at=time.time(), message='Applying your review decision; existing files are retained.')
            job = value['job']
        save(asset_id, value)
        try:
            subprocess.run(['systemd-run', '--quiet', '--collect', '--unit=dataark-publisher-review-' + job,
                '--property=MemoryMax=900M', '--property=CPUQuota=150%',
                '--property=OOMScoreAdjust=500', '--property=OOMPolicy=stop',
                '--setenv=GOMEMLIMIT=550MiB', '--setenv=GOGC=50', '--setenv=GOMAXPROCS=2',
                '--property=RuntimeMaxSec=6h',
                str(ROOT / 'venv/bin/python'), str(ROOT / 'tools/publisher_review.py'), asset_id, job], check=True, capture_output=True)
        except Exception:
            value.update(state='failed', message='Unable to start the review worker. Nothing installed.'); save(asset_id, value); raise
        notify(value)
        return value


def plain(path):
    from tools.check_reference_sources import Text
    if path.suffix.lower() == '.pdf':
        return subprocess.check_output(['pdftotext', '-layout', str(path), '-'], text=True, timeout=60)[:2_000_000]
    raw = path.read_text(errors='replace')
    boundary = re.search(r'(?:Original publisher page \(internet\)|Publisher source)</a></(?:div|p)>', raw)
    if boundary: raw = raw[boundary.end():]
    p = Text(); p.feed(raw)
    text = '\n'.join(' '.join(part.split()) for part in p.parts if part.strip())[:2_000_000]
    # The Virginia publisher prints today's date in the document banner.
    # Do not present that banner clock as an amendment to the constitution.
    text = re.sub(r'(Constitution of Virginia)\d{1,2}/\d{1,2}/\d{4}\s+\d{1,2}/\d{1,2}/\d{4}', r'\1', text)
    return text


def comparison(old, new):
    before, after = plain(old).splitlines(), plain(new).splitlines()
    diff = list(difflib.unified_diff(before, after, fromfile='Installed', tofile='Publisher candidate', n=2))
    return {'identical': before == after, 'diff': '\n'.join(diff[:1200]), 'diff_truncated': len(diff) > 1200}


def command(value, args):
    """Expose the builder's bounded status line, never its unbounded log."""
    log = Path(args[3]).parent/'builder.log' if len(args)>3 and args[1]=='extract' else STATE/(value['job']+'.log')
    with log.open('ab') as output, subprocess.Popen(args,stdout=output,stderr=subprocess.STDOUT) as process:
        while process.poll() is None:
            if shutil.disk_usage(log.parent).free < 2*1024**3:
                process.terminate()
                raise ValueError('Map staging stopped to preserve free system space; installed map retained')
            telemetry={'elapsed_seconds':round(time.time()-value.get('started_at',time.time()))}
            try:
                proc=Path('/proc')/str(process.pid)
                io=dict(line.split(': ',1) for line in (proc/'io').read_text().splitlines())
                telemetry['bytes_processed']=int(io.get('rchar',0))
                if value.get('cache_directory'):
                    cache=Path(value['cache_directory'])
                    telemetry['bytes_downloaded']=sum(p.stat().st_size for p in cache.glob('*') if p.suffix in ('.bin','.part'))
                process_status=(proc/'status').read_text()
                for field,key in [('VmRSS','memory_bytes'),('VmSwap','swap_bytes')]:
                    match=re.search(r'^'+field+r':\s+(\d+) kB',process_status,re.M)
                    if match:telemetry[key]=int(match[1])*1024
                with log.open('rb') as stream:
                    stream.seek(0,2);end=stream.tell();stream.seek(max(0,end-4096));tail=stream.read().decode(errors='replace')
                percentages=re.findall(r'fetching chunks\s+(\d+)%',tail)
                if percentages and int(percentages[-1])>0:telemetry['percent']=int(percentages[-1])
                telemetry['phase']='Downloading map tiles' if percentages else 'Planning regional extraction' if args[1]=='extract' else 'Verifying map archive'
                value.update(message=telemetry['phase']+'. The installed map remains available.',telemetry=telemetry)
                save(value['asset_id'],value)
            except OSError:pass
            time.sleep(3)
        if process.wait():
            with log.open('rb') as stream:
                stream.seek(0,2);end=stream.tell();stream.seek(max(0,end-1000));error=stream.read().decode(errors='replace')
            raise ValueError('Candidate builder failed: '+error[-500:])


def prepare(value, asset, mount, installed, source, record, stage):
    if asset.get('category') == 'utilities_binaries':
        raise ValueError('Application bundles must be updated through their offering registry, not converted into reference snapshots')
    from tools.check_reference_sources import check
    candidate = (record.get('edition_discovery') or {}).get('candidate')
    result = check(source, [asset], {}, checks.settings(), mount)
    # Keep the exact review baseline even when a date-family candidate is present.
    if value.get('automatic') and result.get('fingerprint') != record.get('fingerprint'):
        state=checks.read(checks.STATE, {'sources':{}})
        refreshed=dict(record, **result, attempted_at=time.time(), checked_at=time.time())
        state['sources'][source]=refreshed
        atomic_write(checks.STATE,json.dumps(state).encode())
        raise ValueError('Publisher metadata changed before preparation; waiting for a new check')
    value['checked'] = result
    if not value.get('installed_hash'):
        def hash_progress(done,total):
            value['telemetry']={'phase':'Checking installed file checksum','bytes_processed':done,'total_bytes':total,'percent':round(done*100/total) if total else 100}
            if done==total or time.time()-value.get('hash_reported_at',0)>=3:
                value['hash_reported_at']=time.time();save(asset['id'],value)
        value['installed_hash'] = digest(installed,hash_progress)
    value['files'] = []
    def add(path, relative):
        value['files'].append({'file': path.name, 'relative_path': relative, 'sha256': digest(path), 'bytes': path.stat().st_size})
    if candidate and candidate.get('kind') == 'map_extraction':
        config = checks.read(ROOT / 'deploy/reference/osm-usa.json', {})
        if asset['id'] != 'osm-massachusetts' or not re.fullmatch(r'\d{4}-\d{2}-\d{2}',candidate.get('edition','')) or candidate['archive_url']!='https://build.protomaps.com/'+candidate['edition'].replace('-','')+'.pmtiles':
            raise ValueError('Unsupported map build')
        from tools.edition_retention import policy
        reserve=max(config['reserve_gib'],policy(checks.settings())['reserve_gib'])*1024**3
        value['temporary_storage']={'content_required_bytes':installed.stat().st_size*3+reserve,'staging_required_bytes':int(installed.stat().st_size*1.25)+reserve}
        save(asset['id'],value)
        if shutil.disk_usage(stage.parent).free < value['temporary_storage']['staging_required_bytes']:raise ValueError('Insufficient temporary staging space; installed map retained')
        if shutil.disk_usage(mount).free < reserve: raise ValueError('Insufficient map staging space')
        if shutil.disk_usage(mount).free < installed.stat().st_size*3+reserve: raise ValueError('Insufficient space for resumable source ranges, the candidate, and a retained previous map')
        target = stage / 'usa.pmtiles'
        # Use the tested HTTP/1.1 retry/cache adapter instead of letting a single
        # long upstream range request strand the Go extractor. It is loopback only.
        from tools import map_range_source as ranges
        from http.server import ThreadingHTTPServer
        import threading
        ranges.SOURCE=candidate['archive_url']
        ranges.CACHE=mount/'.publisher-review-cache'/candidate['edition']
        ranges.META=None
        from tools.map_cache_retention import prune_map_caches
        from tools.edition_retention import policy
        prune_map_caches(mount, candidate['edition'], keep_editions=policy(checks.settings())['map_cache_editions'])
        value['cache_directory']=str(ranges.CACHE)
        server=ThreadingHTTPServer(('127.0.0.1',0),ranges.Handler)
        server.daemon_threads=True
        thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
        try:
            command(value, ['/usr/local/bin/pmtiles', 'extract', 'http://127.0.0.1:'+str(server.server_port)+'/source.pmtiles', str(target),
                '--region=' + str(inside(ROOT, config['region'])), '--maxzoom=' + str(config['maxzoom']), '--download-threads=2'])
        finally:server.shutdown();server.server_close()
        value['message'] = 'Verifying the regional map archiveâ€¦'; save(asset['id'], value)
        command(value, ['/usr/local/bin/pmtiles', 'verify', str(target)])
        header = json.loads(subprocess.check_output(['/usr/local/bin/pmtiles', 'show', str(target), '--header-json'], text=True))
        if header.get('maxzoom') != config['maxzoom']: raise ValueError('Map zoom verification failed')
        value['edition'] = candidate; value['kind'] = 'map'; add(target, asset['relative_path'])
        metadata = dict(config,source=candidate['archive_url'],sha256=value['files'][0]['sha256'],bytes=value['files'][0]['bytes'])
        meta = stage / 'source.json'; meta.write_text(json.dumps(metadata,indent=2))
        add(meta,str(Path(asset['relative_path']).parent/'source.json'))
        value['summary'] = 'Verified regional extraction of ' + candidate['edition'] + '. Same configured coverage; the previous map is retained.'
    elif asset['id'] in ('callbook-callsigns-sqlite', 'callbook-fcc-amateur-source-zip'):
        from tools import install_callsigns as callbook
        callbook.ROOT = stage
        last=[0,None]
        def report(telemetry):
            now=time.monotonic();phase=telemetry['phase']
            complete=bool(telemetry.get('total_bytes')) and telemetry.get('bytes_processed')==telemetry.get('total_bytes')
            if now-last[0]<2 and phase==last[1] and not complete:return
            total=telemetry.get('total_bytes')
            if total:telemetry['percent']=min(100,telemetry['bytes_processed']*100/total)
            telemetry['elapsed_seconds']=round(time.time()-value.get('started_at',time.time()))
            value.update(telemetry=telemetry,message=phase+'. The installed database remains available.')
            save(asset['id'],value);last[:]=[now,phase]
        callbook.acquire(stage / 'fcc-amateur-source.zip', callbook.FCC, 400 * 1024**2, True,progress=report)
        shutil.copyfile(mount / 'civic-reference/zcta-2025.zip', stage / 'zcta-2025.zip')
        callbook.build(progress=report)
        for name in ('fcc-amateur-source.zip', 'callsigns.sqlite', 'callsigns-source.json'): add(stage / name, 'civic-reference/' + name)
        value['kind'] = 'callbook'
        meta = json.loads((stage / 'callsigns-source.json').read_text())
        value['summary'] = 'Verified FCC database: ' + str(meta['license_count']) + ' licenses; ' + str(meta['zip_matched_count']) + ' with approximate ZIP locations. Updates the database and its source ZIP together.'
    else:
        value['kind'] = 'document'
        target = stage / ('candidate' + installed.suffix)
        if candidate:
            from tools.edition_discovery import fetch, validate, pdf_edition, period_date, PublisherRedirect
            from urllib.request import build_opener
            rules = checks.read(ROOT / 'deploy/reference/edition-discovery.json', {})['rules']
            rule = rules[asset['id']]; hosts = validate(rule)
            raw = fetch(candidate['url'], hosts, rule.get('max_bytes', 16 * 1024**2), build_opener(PublisherRedirect(hosts)).open)
            if value.get('automatic'):
                pattern=AUTOMATIC_SOURCES.get(asset['id'], (None,None,None))[2]
                if pattern: rule = dict(rule, document_text_pattern=pattern)
            sha = pdf_edition(raw, rule, period_date(candidate['edition'], rule.get('period', 'year')))
            if sha != candidate['sha256']: raise ValueError('Publisher edition changed. Check sources and prepare again.')
            target.write_bytes(raw); value['edition'] = candidate
        elif installed.suffix == '.html':
            from tools import install_resilience as resilience
            chapter = re.search(r'/Chapter([0-9A-Za-z]+)/?$', source)
            if __import__('urllib.parse', fromlist=['urlsplit']).urlsplit(source).hostname == 'malegislature.gov' and chapter:
                resilience.MOUNT = stage
                row = resilience.chapter(source, chapter[1], asset['title'])
                if row.get('status') != 'installed' or row.get('missing_sections'): raise ValueError('Chapter sections were not all retrieved; installed chapter retained')
                shutil.copyfile(stage / 'civic-reference' / row['filename'], target)
            else:
                from tools.install_jurisdictions import fetch
                raw, resolved = fetch(source)
                body, _ = resilience.body_copy(raw, source)
                target.write_bytes(resilience.document(asset['title'], body, resolved, 'Publisher snapshot at review'))
        elif installed.suffix == '.pdf':
            from tools.install_jurisdictions import fetch
            raw, _ = fetch(source)
            if not raw.startswith(b'%PDF-'): raise ValueError('Publisher did not return a PDF')
            target.write_bytes(raw)
            subprocess.run(['pdfinfo', str(target)], check=True, stdout=subprocess.DEVNULL)
            if asset['id'].startswith('curriculum-ck-'):
                from tools.publisher_link_repair import recipe,validate_pdf
                relocation_rule=recipe(asset,ROOT)
                if relocation_rule:validate_pdf(raw,relocation_rule)
            rules=checks.read(ROOT/'deploy/reference/edition-discovery.json',{}).get('rules',{})
            if asset['id'] in rules:
                from tools.edition_discovery import pdf_edition,period_date
                rule=rules[asset['id']]
                pdf_edition(raw,rule,period_date(rule['current_edition'],rule.get('period','year')))
            else:
                from tools.import_browser_reference import IDENTITY,validate_pdf
                identifier=next((i for i in IDENTITY if asset['id']==i or asset['id'].endswith('-'+i)),None)
                if identifier:validate_pdf(raw,identifier)
        else: raise ValueError('No verified acquisition adapter for this reference; installed copy retained')
        value.update(comparison(installed, target))
        add(target, asset['relative_path'])
        value['summary'] = ('A separate ' + candidate['edition'] + ' edition will be added; the existing edition keeps its own link.' if candidate else 'Review the text comparison below. The previous file is retained when replaced.')
    # Avoid acknowledging metadata for a newer rolling ZIP/map than the one prepared.
    if value['kind'] in ('map', 'callbook'):
        fresh = check(source, [asset], {}, checks.settings(), mount)
        if value.get('automatic') and result.get('fingerprint') != record.get('fingerprint'):
            raise ValueError('Publisher metadata changed before preparation; waiting for a new check')
        if fresh.get('fingerprint') != result.get('fingerprint'):
            raise ValueError('Publisher changed during preparation. Prepare again.')


def recover(value):
    tx = value['transaction']
    mount = Path(tx['mount'])
    if not mount.is_mount(): raise ValueError('Reconnect the library drive to recover this interrupted review')
    backup = mount / '.publisher-review-backups' / value['job']
    configuration_backup = STATE / 'configuration-backups' / value['job']
    for item in tx['files']:
        dest = inside(mount, item['relative_path'])
        saved = backup / item['file']
        if saved.is_file(): shutil.copyfile(saved, dest)
        elif not item['existed']: dest.unlink(missing_ok=True)
    shutil.copyfile(configuration_backup / 'dataark.yaml', ROOT / 'dataark.yaml')
    if (configuration_backup / 'profile').exists(): shutil.copytree(configuration_backup / 'profile', ROOT / 'config/content', dirs_exist_ok=True)
    if 'old_map_config' in value: atomic_write(ROOT / 'deploy/reference/osm-usa.json', json.dumps(value['old_map_config']).encode())
    from tools.library_removal import publish_library
    publish_library(mount)
    value.pop('transaction'); save(value['asset_id'], value)


def apply(value, manifest, asset, mount, installed, source, record, stage):
    from tools.library_removal import serialize, publish_library
    if value['decision'] == 'install':
        checked_bytes=0;candidate_bytes=sum(f['bytes'] for f in value['files'])
        for f in value['files']:
            if installed_digest(stage / f['file'],value,'Checking candidate checksum',checked_bytes,candidate_bytes) != f['sha256']: raise ValueError('Prepared candidate no longer matches verification')
            checked_bytes+=f['bytes']
        backup = mount / '.publisher-review-backups' / value['job']; backup.mkdir(parents=True)
        # The authoritative manifest may contain private household configuration.
        # Keep its recovery checkpoint off the anonymously served content drive.
        configuration_backup = STATE / 'configuration-backups' / value['job']
        configuration_backup.mkdir(parents=True,mode=0o700);configuration_backup.chmod(0o700)
        shutil.copyfile(ROOT / 'dataark.yaml', configuration_backup / 'dataark.yaml')
        shutil.copyfile(checks.STATE, configuration_backup / 'reference-state.json')
        if (ROOT / 'config/content').is_dir(): shutil.copytree(ROOT / 'config/content', configuration_backup / 'profile')
        if value['kind'] == 'map' and not any(f['file']=='source.json' for f in value['files']):
            metadata = checks.read(ROOT / 'deploy/reference/osm-usa.json', {})
            metadata.update(source=value['edition']['archive_url'],sha256=value['files'][0]['sha256'],bytes=value['files'][0]['bytes'])
            meta=stage/'source.json';meta.write_text(json.dumps(metadata,indent=2))
            value['files'].append({'file':'source.json','relative_path':str(installed.relative_to(mount).parent/'source.json'),'sha256':digest(meta),'bytes':meta.stat().st_size})
        edition = value.get('edition')
        if edition and value['kind'] == 'document':
            new = copy.deepcopy(asset); label = edition['edition']
            new['id'] = asset['id'] + '-edition-' + label
            if any(a['id'] == new['id'] for a in manifest['assets']): raise ValueError('Edition already registered')
            old_label = (record.get('edition_discovery') or {}).get('current_edition', '')
            stem = Path(asset['relative_path']).stem
            stem = stem.replace(old_label, label) if old_label and old_label in stem else stem + '-' + label
            relative = str(Path(asset['relative_path']).with_name(stem + installed.suffix))
            if inside(mount, relative).exists(): raise ValueError('New edition destination already exists')
            new.update(title=asset['title'].replace(old_label, label) if old_label else asset['title'] + ' â€” ' + label,
                       relative_path=relative, download_url=edition['url'], online_url=edition['url'], expected_hash=value['files'][0]['sha256'], service_endpoint='/library-files/' + relative)
            new['version_pin']=label; new.pop('source_check_url', None)
            manifest['assets'].append(new); value['files'][0]['relative_path'] = relative
        # Preserve acquisition provenance in the collection's own portable records.
        # A new tax year appends a record; it never changes last year's record.
        if value['kind'] == 'document':
            for parent in installed.parents:
                if parent == mount or not parent.is_relative_to(mount): break
                index = parent / 'sources.json'
                if not index.is_file(): continue
                records = json.loads(index.read_text())
                if not isinstance(records, list): continue
                previous = next((r for r in records if r.get('filename') and (parent / r['filename']).resolve() == installed.resolve()), None)
                if not previous: continue
                row = copy.deepcopy(previous)
                if value.get('edition'):
                    row.update(id=row['id'] + '-edition-' + value['edition']['edition'], title=new['title'], url=value['edition']['url'], edition=value['edition']['edition'])
                    records.append(row)
                else:
                    records[records.index(previous)] = row
                    row.setdefault('previous_snapshots', []).append({k: previous.get(k) for k in ('url','sha256','bytes','checked_at','edition')})
                    row['url']=source
                row.update(filename=str(Path(value['files'][0]['relative_path']).relative_to(parent.relative_to(mount))),
                           sha256=value['files'][0]['sha256'], bytes=value['files'][0]['bytes'], status='installed',
                           checked_at=__import__('datetime').datetime.now(__import__('datetime').timezone.utc).isoformat())
                meta = stage / 'sources.json'; meta.write_text(json.dumps(records, indent=2))
                value['files'].append({'file': meta.name,'relative_path':str(index.relative_to(mount)),'sha256':digest(meta),'bytes':meta.stat().st_size})
                break
        reserve = sum(f['bytes'] for f in value['files']) + 1024**3
        if shutil.disk_usage(mount).free < reserve: raise ValueError('Insufficient free space to retain the previous edition safely')
        replacements = []
        try:
            value['transaction'] = {'mount': str(mount), 'files': []}
            backup_bytes=sum(inside(mount,f['relative_path']).stat().st_size for f in value['files'] if inside(mount,f['relative_path']).is_file());copied=0
            install_phase(value,'Backing up the installed edition',0,backup_bytes)
            for f in value['files']:
                dest = inside(mount, f['relative_path'])
                if dest.is_file():
                    installed_copy(dest, backup / f['file'],value,'Backing up the installed edition',copied,backup_bytes)
                    copied+=dest.stat().st_size
                value['transaction']['files'].append({**f, 'existed': dest.exists()})
            if value['kind'] == 'map': value['old_map_config'] = checks.read(ROOT / 'deploy/reference/osm-usa.json', {})
            save(asset['id'], value)
            copied=0;install_bytes=sum(f['bytes'] for f in value['files'])
            install_phase(value,'Installing verified files',0,install_bytes)
            for f in value['files']:
                dest = inside(mount, f['relative_path']); dest.parent.mkdir(parents=True, exist_ok=True)
                replacements.append((dest, backup / f['file']))
                temp = dest.with_name(dest.name + '.review-part'); installed_copy(stage / f['file'],temp,value,'Installing verified files',copied,install_bytes); temp.chmod(0o644); os.replace(temp, dest);copied+=f['bytes']
                for entry in manifest['assets']:
                    if entry['relative_path'] == f['relative_path']: entry['expected_hash'] = f['sha256']
            if value['kind'] == 'map':
                asset['title'] = 'All 50 U.S. states offline street map (' + value['edition']['edition'] + ')'
                metadata = checks.read(ROOT / 'deploy/reference/osm-usa.json', {})
                value['old_map_config'] = metadata
                metadata.update(source=value['edition']['archive_url'], sha256=value['files'][0]['sha256'], bytes=value['files'][0]['bytes'])
                atomic_write(ROOT / 'deploy/reference/osm-usa.json', json.dumps(metadata, indent=2).encode())
            atomic_write(ROOT / 'dataark.yaml', serialize(manifest).encode())
            def publication_progress(done):
                phases=['Publishing reader catalogue','Publishing web pages','Publishing portable configuration','Publishing recovery configuration','Publishing complete']
                value['install_telemetry']={'phase':phases[done],'unit':'tasks','units_processed':done,'total_units':4,'percent':done*25}
                save(value['asset_id'],value)
            publication_progress(0)
            publish_library(mount, progress=publication_progress)
            subprocess.run([str(ROOT / 'venv/bin/python'), str(ROOT / 'tools/content_profile.py'), 'export'], cwd=ROOT, check=True, stdout=subprocess.DEVNULL)
            publication_progress(3)
            subprocess.run([str(ROOT / 'venv/bin/python'), str(ROOT / 'tools/content_profile.py'), 'mirror'], cwd=ROOT, check=True, stdout=subprocess.DEVNULL)
            publication_progress(4)
        except Exception:
            recover(value)
            raise
    # The acknowledgement belongs to this exact inspected source revision only.
    state = checks.read(checks.STATE, {'sources': {}})
    current = state['sources'].get(source, {})
    if revision(current) != value['revision']: raise ValueError('Publisher check changed during review; prepare again')
    updated = dict(current)
    if value.get('edition'):
        updated.setdefault('edition_discovery', {})['reviewed_candidate'] = value['edition']
        updated['edition_discovery']['candidate'] = None
        updated['edition_discovery']['status'] = 'reviewed'
    updated.update(baseline=value['checked'].get('fingerprint'), fingerprint=value['checked'].get('fingerprint'),
                   fingerprint_kind=value['checked'].get('fingerprint_kind'), pending_change=False, status='unchanged',
                   reviewed_at=time.time(), review_decision=value['decision'],
                   detail='Prepared publisher candidate installed; previous copy retained.' if value['decision'] == 'install' else ('Publisher checked; installed content is unchanged.' if value.get('automatic') else 'Caretaker reviewed this publisher version and kept the installed edition.'))
    state['sources'][source] = updated
    atomic_write(checks.STATE, json.dumps(state, indent=2).encode())
    value.pop('transaction', None)
    if value['decision'] == 'install' and value.get('edition') and value['kind'] == 'document' and record.get('pending_change'):
        updated['pending_change'] = True
        updated['detail'] = 'New edition added. The earlier installed edition also has a publisher change awaiting separate review.'
        state['sources'][source] = updated
        atomic_write(checks.STATE, json.dumps(state, indent=2).encode())
    from tools.update_notifications import content
    content(asset, updated)
    value.update(state='installed' if value['decision'] == 'install' else 'kept', message=updated['detail'])


def worker(asset_id, job):
    from app.services.publisher_review import status
    value = status(asset_id)
    if value.get('job') != job: raise ValueError('Superseded review job')
    try:
        with locked(blocking=True), (checks.STATE.parent / 'worker.lock').open('a') as reference_lock, UPDATES_LOCK.open('a') as content_lock:
            fcntl.flock(reference_lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            fcntl.flock(content_lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            manifest, asset, mount, path, source, record = asset_record(asset_id)
            if revision(record) != value['revision'] or file_version(path) != value['installed_version']: raise ValueError('Source changed before the update started. It will be checked again; installed content is retained.')
            if value.get('automatic') and not automatic_candidate(asset_id, source, record, asset):
                raise ValueError('Publisher candidate is no longer eligible for automatic installation')
            # Staging lives on the content volume, not the small system /tmp.
            from tools.edition_retention import cleanup_staging
            cleanup_staging(mount, STATE, checks.settings())
            stage = STATE / 'payloads' / job if value.get('system_staging') else mount / '.publisher-review' / job
            if value['state'] == 'queued':
                stage.mkdir(parents=True, mode=0o700); stage.chmod(0o700)
                value.update(state='preparing', message='Updating library content: downloading and verifying. The installed copy remains available.')
                save(asset_id, value); notify(value)
                prepare(value, asset, mount, path, source, record, stage)
                if value.get('automatic'):
                    value.update(state='installing', decision=automatic_decision(value), operation_started_at=time.time(),
                                 message='Installing a verified publisher update.')
                    save(asset_id, value); notify(value)
                    if installed_digest(path, value, 'Checking installed file checksum') != value['installed_hash']:
                        raise ValueError('Installed file changed during automatic preparation')
                    apply(value, manifest, asset, mount, path, source, record, stage)
                else:
                    value.update(state='ready', message='Candidate verified. Review below and choose Install or Keep installed edition.')
            else:
                if installed_digest(path,value,'Checking installed file checksum') != value['installed_hash']: raise ValueError('Installed file changed. Prepare again.')
                apply(value, manifest, asset, mount, path, source, record, stage)
            save(asset_id, value); notify(value)
            if value.get('automatic'):
                try:
                    from tools.edition_retention import retain_completed
                    retain_completed(value, mount, STATE, checks.settings())
                    shutil.rmtree(stage)
                except (OSError,ValueError) as error:
                    value['cleanup_warning']=str(error)[:300];save(asset_id,value)
                    print(f'Automatic publisher cleanup deferred: {error}', flush=True)
    except BlockingIOError:
        if not value.get('automatic'):
            raise
        value.update(state='deferred', message='Another library task is running. This update will retry automatically.')
        save(asset_id, value)
    except Exception as error:
        if value.get('transaction'):
            try: recover(value)
            except Exception as recovery_error:
                error = RuntimeError(str(error) + '; recovery needs attention: ' + str(recovery_error))
        from tools.maintenance_policy import retry_outcome
        value.update(retry_outcome(error, value.get('automatic_attempt',1), time.time()))
        value.update(state='failed', message=str(error)[:600] + ' Installed copies are retained.'); save(asset_id, value); notify(value)
        if value.get('automatic') and not value.get('transaction') and 'stage' in locals() and stage.is_dir():
            shutil.rmtree(stage)
        raise



def manage_source(payload):
    """Caretaker-approved check policy; never downloads, replaces or removes content."""
    if not isinstance(payload,dict) or not {'action','asset_id','state','url'}<=set(payload) or set(payload)-{'action','asset_id','state','url','snooze_days'}:raise ValueError('Invalid source settings request')
    days=payload.get('snooze_days',0)
    if type(days) is not int or not 0<=days<=365:raise ValueError('Snooze must be 0 to 365 whole days')
    if payload['state'] not in ('active','paused','retired'):raise ValueError('Invalid source state')
    asset_id=payload['asset_id']
    if not isinstance(asset_id,str) or not re.fullmatch(r'[a-zA-Z0-9_-]{1,160}',asset_id):raise ValueError('Invalid collection')
    url=payload['url']
    if not isinstance(url,str) or len(url)>1200:raise ValueError('Invalid publisher URL')
    from tools.edition_discovery import public_url
    public_url(url)
    with source_settings_lock():
        manifest=load_manifest(ROOT/'dataark.yaml')
        asset=next((a for a in manifest['assets'] if a['id']==asset_id and not a.get('removed')),None)
        if not asset or asset.get('update_source',{}).get('kind')=='kiwix_zim':raise ValueError('No supported publisher source for this collection')
        config=checks.settings()
        old=checks.source(asset,config)
        if not old:raise ValueError('No recorded publisher source')
        from app.services.publisher_review import active_progress
        active=active_progress() or {}
        if active.get('job_state') in ('queued','preparing','installing') and (asset_id==active.get('asset_id') or active.get('source_url') in (old,url)):
            raise ValueError('This publisher source is being updated. Other documents’ source settings remain available.')
        if url!=old:
            if not any(a['id']!=asset_id and checks.source(a,config)==old for a in manifest['assets']):
                config.setdefault('source_policies',{})[old]={'state':'retired','updated_at':time.time()}
            config.setdefault('source_overrides',{})[asset_id]=url
        config.setdefault('source_policies',{})[url]={'state':payload['state'],'updated_at':time.time(),'snoozed_until':time.time()+days*86400 if days else 0}
        before=checks.CONFIG.read_bytes()
        backup=STATE/'source-settings-backups';backup.mkdir(parents=True,exist_ok=True,mode=0o700)
        atomic_write(backup/(uuid.uuid4().hex+'.json'),before)
        atomic_write(checks.CONFIG,(json.dumps(config,indent=2)+'\n').encode())
        pending=False
        try:
            with UPDATES_LOCK.open('a') as update_lock:
                try:fcntl.flock(update_lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
                except BlockingIOError:
                    pending=True
                    atomic_write(profile_sync_marker(),json.dumps({'pending':True,'requested_at':time.time()}).encode())
                else:export_source_profile()
        except Exception:
            atomic_write(checks.CONFIG,before);raise
        from app.services.collection_changes import safe_record
        safe_record('configuration_published',action='publisher_source',collection_id=asset_id,title=asset['title']+' — '+('warnings snoozed for '+str(days)+' days' if days else 'publisher checks '+payload['state']))
    return {'message':'Source settings applied. '+('The recovery copy will synchronize after the active library task finishes.' if pending else 'Recovery copy synchronized. Installed content retained.'),'state':payload['state'],'recovery_sync_pending':pending}


@contextmanager
def source_settings_lock():
    STATE.mkdir(parents=True,exist_ok=True)
    with (STATE/'source-settings.lock').open('a') as stream:
        fcntl.flock(stream,fcntl.LOCK_EX)
        yield


def profile_sync_marker():
    folder=STATE/'source-settings';folder.mkdir(exist_ok=True,mode=0o700)
    return folder/'pending-profile.json'


def export_source_profile():
    for action in ('export','mirror'):
        try:subprocess.run([str(ROOT/'venv/bin/python'),str(ROOT/'tools/content_profile.py'),action],cwd=ROOT,check=True,capture_output=True,text=True)
        except subprocess.CalledProcessError as error:
            lines=(error.stderr or error.stdout or '').strip().splitlines()
            raise ValueError('Recovery configuration could not be saved. '+(lines[-1] if lines else 'The profile exporter failed.')) from None


def flush_source_profile():
    marker=STATE/'source-settings/pending-profile.json'
    if not marker.exists():return
    pending=checks.read(marker,{})
    if pending.get('retry_at',0)>time.time():return
    with source_settings_lock(),UPDATES_LOCK.open('a') as stream:
        try:fcntl.flock(stream,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:return
        try:export_source_profile()
        except Exception as error:
            atomic_write(marker,json.dumps(dict(pending,error=str(error)[:600],retry_at=time.time()+900)).encode())
        else:marker.unlink(missing_ok=True)



def manage_retention(payload):
    if not isinstance(payload,dict) or set(payload)!={'action','retention'} or payload['action']!='retention_policy':
        raise ValueError('Invalid retention policy request')
    from tools.edition_retention import policy
    value=policy({'retention':payload['retention']})
    with source_settings_lock():
        config=checks.settings()
        config['retention']=value
        atomic_write(checks.CONFIG,json.dumps(config,indent=2).encode())
        atomic_write(profile_sync_marker(),json.dumps({'retry_at':0}).encode())
    return {'retention':value,'message':'Retention policy saved. Recovery settings will synchronize after active maintenance.'}

if __name__ == '__main__':
    if sys.argv[1:] == ['--automatic']:
        automatic()
        raise SystemExit(0)
    if len(sys.argv) != 3 or not re.fullmatch(r'[a-zA-Z0-9_-]{1,160}', sys.argv[1]) or not re.fullmatch(r'[a-f0-9]{32}', sys.argv[2]): raise SystemExit('Invalid worker identity')
    worker(*sys.argv[1:])
