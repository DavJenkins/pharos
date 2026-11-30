"""Read-only work state; scan visibility is separate from conflicting mutations."""
from pathlib import Path
from app.services.reference_checks import read

LOCKS = (Path('/var/lib/dataark/publisher-review/worker.lock'),Path('/var/lib/dataark/updates/worker.lock'))


def snapshot():
    import fcntl,time
    held=[]
    for path in LOCKS:
        locked=False
        try:
            with path.open('rb') as stream:
                try:fcntl.flock(stream,fcntl.LOCK_EX|fcntl.LOCK_NB)
                except BlockingIOError:locked=True
        except FileNotFoundError:pass
        except PermissionError:
            return {'busy':True,'active':True,'state':'unknown','label':'Unable to check library activity','progress':{'phase':'Status unavailable; reconnecting','indeterminate_reason':'Activity details are unavailable.'}}
        held.append(locked)
    from app.services.publisher_review import active_progress,STATE
    progress=active_progress() or {}
    offering=read(STATE/'progress/offerings.json',{})
    offering_active=offering.get('state')=='running' and time.time()-offering.get('observed_at',0)<120
    repair=read(STATE/'progress/link-repair.json',{})
    repairing=repair.get('state')=='verifying' and time.time()-repair.get('observed_at',0)<120
    busy=held[-1] if held else False
    scanning=bool(held and held[0] and not busy)
    active_job=progress.get('job_state') in ('queued','preparing','installing')
    if not active_job:
        if offering_active:progress=offering
        elif repairing:progress=repair
        elif scanning:
            observed=read(STATE/'scheduler/status.json',{})
            progress=observed if observed.get('state')=='checking' and time.time()-observed.get('observed_at',0)<30 else {'phase':'Checking library updates','indeterminate_reason':'No download is active; detailed check progress is unavailable.'}
            progress=dict(progress,asset='Publisher checks')
            if progress.get('total_units'):progress['percent']=round(100*progress.get('units_processed',0)/progress['total_units'])
        else:
            progress=read(Path('/var/lib/dataark/updates/status.json'),{})
            if progress.get('state') in ('idle','error','failed','completed') or not progress:
                progress={'phase':'Library task active','indeterminate_reason':'This task is not reporting phase details; no percentage is available.'}
    return {'busy':busy,'active':busy or scanning or repairing,'checking':scanning,'progress':progress if busy or scanning or repairing else None,
            'label':progress.get('asset') or progress.get('label') or 'Library maintenance',
            'active_asset_id':progress.get('asset_id') if active_job else None,
            'active_source_url':progress.get('source_url') if active_job else None,
            'message':'Browsing and unrelated source settings remain available.'}
