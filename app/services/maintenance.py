"""Cheap public maintenance projection; scans no library files on HTTP requests."""
from pathlib import Path
from urllib.parse import urlsplit
from app.services.reference_checks import read, settings
from tools.edition_retention import policy

STATE=Path('/var/lib/dataark/publisher-review')


def snapshot():
    cycle=read(STATE/'maintenance.json',{})
    config=settings()
    policy_error=None
    try:limits=policy(config)
    except ValueError as error:
        limits=policy({});policy_error=str(error)
    incidents={}
    temporary={}
    for path in STATE.glob('*.json'):
        item=read(path,{})
        if item.get('temporary_storage'):temporary=item['temporary_storage']
        if not item.get('asset_id') or (item.get('state') not in ('failed','interrupted','deferred') and not item.get('cleanup_warning')):continue
        from app.services import reference_checks as checks
        if not item.get('transaction') and (checks.source_policy(config,item.get('source_url'))!='active' or checks.warning_snoozed(config,item.get('source_url'))):continue
        host=urlsplit(item.get('source_url') or '').hostname or 'local-library'
        key=host
        incident=incidents.setdefault(key,{'publisher':host,'cause':item.get('failure_class') or 'interrupted','resources':[],
                                         'requires_caretaker':False,'next_retry_at':None,'causes':[]})
        incident['causes'].append(item.get('failure_class') or 'interrupted')
        incident['resources'].append(item['asset_id'])
        incident['requires_caretaker'] |= bool(item.get('requires_caretaker'))
        retry=item.get('next_retry_at')
        if retry:incident['next_retry_at']=min(incident['next_retry_at'] or retry,retry)
    from app.services.publisher_review import active_progress
    active=active_progress()
    from app.services import reference_checks as checks
    source_state=checks.read(checks.STATE,{}).get('sources',{})
    from app.services import browser_reviews
    browser_review_error=None
    try:
        scheduled={r['source_url']:r for r in browser_reviews.cached_snapshot()['reviews'] if not r.get('review_due',True)}
    except (OSError,ValueError,KeyError,TypeError,AttributeError) as error:
        from app.services.reporting import transition
        transition('browser_review_policy',error)
        scheduled={}
        browser_review_error='Browser-review schedule unavailable; check policy configuration and permissions.'
    if browser_review_error is None:
        from app.services.reporting import transition
        transition('browser_review_policy')
    informational=[]
    for url,item in source_state.items():
        if item.get('status')!='error' or checks.source_policy(checks.settings(),url)!='active' or checks.warning_snoozed(checks.settings(),url):continue
        if url in scheduled and browser_reviews.known_block(item):
            informational.append({'source_url':url,'next_review_at':scheduled[url]['next_due'],'reason':'Automated access blocked; existing verified review remains current.'})
            continue
        host=urlsplit(url).hostname or 'publisher'
        cause=item.get('failure_kind') or ('HTTP '+str(item['http_status']) if item.get('http_status') else 'source unavailable')
        key=host
        incident=incidents.setdefault(key,{'publisher':host,'cause':cause,'resources':[],'requires_caretaker':False,'next_retry_at':None,'causes':[]})
        incident['causes'].append(cause)
        incident['resources'].extend(item.get('asset_ids') or [url])
        incident['requires_caretaker'] |= cause=='browser_challenge' or item.get('http_status') in (401,403,404,410)
        from tools.check_reference_sources import retry_seconds
        retry=item.get('attempted_at',0)+retry_seconds(checks.settings(),item)
        if retry:incident['next_retry_at']=min(incident['next_retry_at'] or retry,retry)
    for asset,item in read(Path('/var/lib/dataark/updates/source-failures.json'),{}).items():
        host=urlsplit(item.get('source_url') or '').hostname or 'archive-publisher'
        incident=incidents.setdefault(host,{'publisher':host,'resources':[],'requires_caretaker':False,'next_retry_at':None,'causes':[]})
        incident['resources'].append(asset);incident['causes'].append(item.get('failure_class') or 'archive update')
        incident['requires_caretaker'] |= bool(item.get('requires_caretaker'))
        retry=item.get('next_retry_at')
        if retry:incident['next_retry_at']=min(incident['next_retry_at'] or retry,retry)
    for incident in incidents.values():
        incident['resources']=sorted(set(incident['resources']))
        incident['cause']=', '.join(sorted(set(incident['causes'])))
    return {'archive_cycle':read(Path('/var/lib/dataark/updates/cycle.json'),{}),'archive_updates':read(Path('/var/lib/dataark/updates/status.json'),{}),'active':active,'cycle':cycle,'informational':informational,'incidents':list(incidents.values()),
            'temporary_storage':temporary,'storage':read(STATE/'storage.json',{}),'retention':limits,'policy_error':policy_error,'browser_review_error':browser_review_error,
            'reboot_policy':{'unattended':'disabled','reason':'No approved unattended OS/reboot policy; explicit caretaker restart remains available.'}}
