"""Prune only recorded completed rollback editions under publisher/content locks.

Registered historical publications and legacy directories absent from this ledger
are preserved. A durable pending-delete list makes interrupted cleanup repeatable.
"""
import json
import re
import shutil
import time
from app.services.manifest import atomic_write
from tools.maintenance_policy import read

DEFAULTS={'rollback_editions':2, 'map_cache_editions':2, 'staging_max_age_days':7,
          'reserve_gib':20}


def policy(config):
    supplied=config.get('retention', {})
    if not isinstance(supplied,dict) or set(supplied)-set(DEFAULTS):
        raise ValueError('Unknown retention policy fields')
    value=dict(DEFAULTS, **supplied)
    for key,maximum in [('rollback_editions',20),('map_cache_editions',10),
                        ('staging_max_age_days',365),('reserve_gib',1024)]:
        if type(value[key]) is not int or not 1<=value[key]<=maximum:
            raise ValueError('Retention '+key+' must be a positive bounded whole number')
    return value


def safe_tree(path, parent):
    if not path.exists():return 0
    if path.is_symlink() or not path.is_dir() or path.resolve().parent!=parent.resolve():
        raise ValueError('Unsafe retained-edition directory')
    size=0
    for item in path.rglob('*'):
        if item.is_symlink():raise ValueError('Retained edition contains a symbolic link')
        if item.is_file():size+=item.stat().st_size
    return size


def retain_completed(value, mount, state, config):
    limits=policy(config)
    if value.get('kind') not in ('map','callbook') or value.get('state') not in ('installed','kept') or value.get('transaction'):
        return
    path=state/'retention.json'
    ledger=read(path, {'assets':{},'pending':[],'reclaimed_bytes':0})
    jobs=ledger['assets'].setdefault(value['asset_id'],[])
    if value['job'] not in jobs:jobs.insert(0,value['job'])
    obsolete=jobs[limits['rollback_editions']:]
    ledger['assets'][value['asset_id']]=jobs[:limits['rollback_editions']]
    ledger['pending']=list(dict.fromkeys(ledger.get('pending',[])+obsolete))
    atomic_write(path,json.dumps(ledger).encode())
    for job in list(ledger['pending']):
        if not re.fullmatch(r'[a-f0-9]{32}',job):raise ValueError('Invalid retention job')
        # A current recovery journal always wins over storage reclamation.
        active=[read(p,{}) for p in state.glob('*.json')]
        if any(v.get('job')==job and v.get('transaction') for v in active):continue
        for parent in (mount/'.publisher-review-backups',state/'configuration-backups'):
            target=parent/job
            if parent.is_symlink():raise ValueError('Retention parent cannot be a symlink')
            size=safe_tree(target,parent)
            if target.exists():shutil.rmtree(target)
            ledger['reclaimed_bytes']=ledger.get('reclaimed_bytes',0)+size
        ledger['pending'].remove(job)
        atomic_write(path,json.dumps(ledger).encode())


def cleanup_staging(mount, state, config):
    cutoff=time.time()-policy(config)['staging_max_age_days']*86400
    reclaimed=0
    for record in state.glob('*.json'):
        value=read(record,{})
        job=value.get('job','')
        if (not re.fullmatch(r'[a-f0-9]{32}',job) or value.get('transaction') or
            value.get('state') not in ('installed','kept','failed') or
            value.get('updated_at',time.time())>cutoff):continue
        for parent in (mount/'.publisher-review',state/'payloads'):
            if parent.is_symlink():raise ValueError('Staging parent cannot be a symlink')
            path=parent/job
            size=safe_tree(path,parent)
            if path.exists():shutil.rmtree(path)
            reclaimed+=size
    return reclaimed


def resume_cleanup(mount, state, config):
    for asset,jobs in read(state/'retention.json',{}).get('assets',{}).items():
        if jobs:
            retain_completed({'asset_id':asset,'job':jobs[0],'kind':'map','state':'installed'},mount,state,config)


def reclaimable_bytes(mount, state, config):
    """Conservative known-eligible bytes; excludes unclassified legacy data."""
    limits=policy(config)
    ledger=read(state/'retention.json',{})
    jobs=set(ledger.get('pending',[]))
    for values in ledger.get('assets',{}).values():jobs.update(values[limits['rollback_editions']:])
    records=[read(p,{}) for p in state.glob('*.json')]
    protected={v.get('job') for v in records if v.get('transaction')}
    size=0
    for job in jobs-protected:
        if not re.fullmatch(r'[a-f0-9]{32}',job):continue
        for parent in (mount/'.publisher-review-backups',state/'configuration-backups'):
            size+=safe_tree(parent/job,parent)
    cutoff=time.time()-limits['staging_max_age_days']*86400
    for value in records:
        job=value.get('job','')
        if job in protected or not re.fullmatch(r'[a-f0-9]{32}',job) or value.get('state') not in ('installed','kept','failed') or value.get('updated_at',time.time())>cutoff:continue
        for parent in (mount/'.publisher-review',state/'payloads'):
            size+=safe_tree(parent/job,parent)
    return size
