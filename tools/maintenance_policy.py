"""Durable publisher-cycle outcomes and bounded retries; no new background daemon."""
import json
import time
import shutil
import subprocess
from pathlib import Path
from urllib.error import HTTPError, URLError
from app.services.manifest import atomic_write
def read(path, fallback):
    try:
        value=json.loads(path.read_text())
        return value if isinstance(value,dict) else fallback
    except (OSError,ValueError):return fallback


def retry_outcome(error, attempt, now):
    message = str(error).lower()
    temporary = isinstance(error, (TimeoutError, ConnectionError, URLError, OSError))
    if isinstance(error, HTTPError):
        temporary = error.code in (408, 429, 500, 502, 503, 504)
    temporary = temporary or any(word in message for word in (
        'changed before', 'changed during', 'no longer eligible', 'interrupted',
        'download failed', 'source version changed', 'publisher changed', 'builder failed'))
    delay=min(24*3600,3600*2**min(max(attempt-1,0),5))
    if isinstance(error,HTTPError):
        from tools.check_reference_sources import http_failure_evidence
        delay=max(delay,min(7*86400,http_failure_evidence(error).get('retry_after_seconds',0)))
    exhausted = attempt >= 5
    if exhausted:delay=max(delay,24*3600)
    return {'failure_class': 'transient' if temporary else 'needs_attention',
            'requires_caretaker': not temporary, 'retry_escalated':exhausted,
            'next_retry_at': now + delay if temporary else None}


def cycle_begin(folder):
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / 'maintenance.json'
    previous = read(path, {})
    cycle = {'state':'running', 'started_at':time.time(), 'results':{},
             'last_success_at':previous.get('last_success_at'),
             'previous_interrupted':previous.get('state')=='running'}
    atomic_write(path, json.dumps(cycle).encode())
    return cycle


def cycle_finish(folder, cycle, *, limited=False):
    outstanding = []
    for path in folder.glob('*.json'):
        value = read(path, {})
        if value.get('asset_id') and value.get('cleanup_warning'):
            outstanding.append({'asset_id':value['asset_id'],'failure_class':'retention_cleanup','requires_caretaker':True})
        from app.services import reference_checks as checks
        if not value.get('transaction') and checks.source_policy(checks.settings(),value.get('source_url'))!='active':continue
        if value.get('asset_id') and value.get('state') in ('failed','interrupted','deferred','queued','preparing','installing'):
            outstanding.append({k:value.get(k) for k in ('asset_id','source_url','failure_class','requires_caretaker','next_retry_at')})
    from app.services import reference_checks as checks
    from app.services import browser_reviews
    scheduled={r['source_url'] for r in browser_reviews.cached_snapshot()['reviews'] if not r.get('review_due',True)}
    for url, record in read(checks.STATE,{}).get('sources',{}).items():
        if url in scheduled and browser_reviews.known_block(record):continue
        if record.get('status')=='error' and checks.source_policy(checks.settings(),url)=='active' and not any(v.get('source_url')==url for v in outstanding):
            outstanding.append({'source_url':url,'asset_ids':record.get('asset_ids',[]),'failure_class':record.get('failure_kind') or 'publisher_check','requires_caretaker':record.get('http_status') in (401,403,404,410)})
    for url, record in read(checks.STATE,{}).get('sources',{}).items():
        pending=record.get('pending_change') or (record.get('edition_discovery') or {}).get('candidate')
        if pending and checks.source_policy(checks.settings(),url)=='active' and not any(v.get('source_url')==url for v in outstanding):
            outstanding.append({'source_url':url,'failure_class':'pending_update','requires_caretaker':False})
    succeeded = sum(state in ('installed','kept') for state in cycle['results'].values())
    cycle.update(completed_at=time.time(), outstanding=outstanding, succeeded=succeeded,
                 attempted=len(cycle['results']), limited=limited,
                 state='partial' if limited or outstanding or cycle.get('error') or cycle.get('auxiliary_failures') else 'successful')
    if cycle.get('deferral'):cycle['state']='deferred'
    if cycle['state']=='successful': cycle['last_success_at']=cycle['completed_at']
    atomic_write(folder/'maintenance.json', json.dumps(cycle).encode())
    from app.services.collection_changes import safe_record
    safe_record('installed' if cycle['state']=='successful' else 'failed' if cycle['state']=='partial' else 'waiting',
                collection_id='library-maintenance', action='maintenance_cycle',
                title=f"Library maintenance {cycle['state']}: {succeeded} updates completed, {len(outstanding)} outstanding",
                activity_key='maintenance_cycle')


def storage_snapshot(folder, mount, *, force=False):
    """Metadata-only sizing of operational directories, at most daily."""
    path=folder/'storage.json'
    previous=read(path,{})
    if not force and time.time()-previous.get('observed_at',0)<86400:return previous
    usage=shutil.disk_usage(mount)
    categories={}
    for key,names in {'download_caches':['.publisher-review-cache','.dataark-map-source-cache'],
                      'staging':['.publisher-review','.dataark-updates','.curriculum-staging'],
                      'retained_editions':['.publisher-review-backups'],
                      'personal_backups':['bugout-backups']}.items():
        categories[key]=0
        for name in names:
            target=Path(mount)/name
            if not target.is_dir() or target.is_symlink():continue
            result=subprocess.run(['du','-sb','--',str(target)],capture_output=True,text=True,timeout=30,check=True)
            categories[key]+=int(result.stdout.split()[0])
    categories['installed_and_other']=max(0,usage.used-sum(categories.values()))
    from tools.edition_retention import reclaimable_bytes
    from app.services.reference_checks import settings
    reclaimable=reclaimable_bytes(Path(mount),folder,settings())
    value={'observed_at':time.time(),'total_bytes':usage.total,'free_bytes':usage.free,
           'categories':categories,'reclaimed_bytes':read(folder/'retention.json',{}).get('reclaimed_bytes',0)+read(folder/'abandoned-map-cleanup.json',{}).get('reclaimed_bytes',0),
           'reclaimable_bytes':reclaimable,'reclaimable_note':'Only policy-eligible recorded editions and terminal staging are automatically reclaimable; legacy directories are preserved.'}
    atomic_write(path,json.dumps(value).encode())
    return value
