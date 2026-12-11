"""Read-only schedule and result projection for non-Kiwix publisher checks."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CONFIG = ROOT / 'deploy/reference/reference-checks.json'
STATE = Path('/var/lib/dataark/reference-checks/state.json')

def read(path, fallback):
    try:
        value = json.loads(path.read_text())
        return value if isinstance(value, dict) else fallback
    except (OSError, ValueError):
        return fallback

def settings():
    return read(CONFIG, {'enabled': False, 'interval': '7d'})

def source(asset, config=None):
    # Complete application offerings are maintained by their registry, never
    # treated as standalone documents or compared to generated HTML snapshots.
    if asset.get('category')=='utilities_binaries':
        for name in ('communication.json','software-utilities.json'):
            registry=read(ROOT/'deploy/reference'/name,{})
            if registry.get('schema')==2 and any(o.get('launch_path')==asset.get('relative_path') for o in registry.get('offerings',[])):
                return None
    if asset.get('update_source', {}).get('kind') == 'kiwix_zim':
        return None
    override=(settings() if config is None else config).get('source_overrides',{}).get(asset['id'])
    if override:return override
    if asset.get('source_check_url'):
        return asset['source_check_url']
    if asset['id'] == 'callbook-callsigns-sqlite':
        return 'https://data.fcc.gov/download/pub/uls/complete/l_amat.zip'
    if asset['id'] == 'osm-massachusetts':
        return read(ROOT / 'deploy/reference/osm-usa.json', {}).get('source')
    return asset.get('download_url')

def source_policy(config, url):
    return config.get('source_policies',{}).get(url,{}).get('state','active')


def warning_snoozed(config,url,now=None):
    import time
    try:return float(config.get('source_policies',{}).get(url,{}).get('snoozed_until',0)) > (time.time() if now is None else now)
    except (TypeError,ValueError):return False


def connection_failure(record):
    details = [record.get('detail', ''), *record.get('issues', [])]
    return record.get('failure_kind') == 'connection' or any(
        marker in detail.casefold()
        for detail in details if isinstance(detail, str)
        for marker in ('temporary failure in name resolution', 'network is unreachable',
                       'no route to host', 'network is down', 'no network connectivity')
    )


def connection_deferred(record):
    return record.get('status') == 'error' and connection_failure(record)


def failure_category(record):
    import re
    if record.get('failure_kind')=='browser_challenge':return 'access_blocked'
    code=record.get('http_status')
    if code is None:
        match=re.search(r'HTTP ([0-9]{3})',record.get('detail',''))
        code=int(match[1]) if match else None
    if code in (404,410):return 'not_found'
    if code==429 or isinstance(code,int) and 500<=code<600:return 'temporary'
    if code in (401,403):return 'access_blocked'
    if connection_failure(record):return 'connection'
    return 'validation' if record.get('status')=='error' else None


def retry_seconds(config, record):
    from tools.update_worker import interval_seconds
    base=interval_seconds(config.get('interval','7d'))
    failures=max(0,int(record.get('consecutive_failures',0)))
    if connection_deferred(record):
        return 0
    if failure_category(record)=='temporary':
        return max(min(7*86400,int(record.get('retry_after_seconds',0) or 0)),min(86400,3600*2**min(max(0,failures-1),5)))
    if record.get('status') == 'error' and failures == 1:
        return min(base, 3600)
    return min(max(base,30*86400),base*2**min(max(0,failures-1),5))


def projection(asset, repository, config, state, now):
    from tools.update_worker import interval_seconds
    from datetime import datetime, timezone
    if asset.get('update_source', {}).get('kind') == 'kiwix_zim':
        return None
    if asset.get('removed'):
        return {'summary': 'Removed from the Ark · Checks paused', 'enabled': False}
    url = source(asset)
    if not url:
        return {'summary': 'Generated locally · Rebuilt with its collection', 'enabled': False}
    interval = config.get('interval', '7d')
    seconds = interval_seconds(interval)
    enabled = bool(config.get('enabled') and repository.get('enabled', True) and seconds)
    record = state.get('sources', {}).get(url, {})
    policy_state=source_policy(config,url)
    enabled=enabled and policy_state=='active'
    seconds=retry_seconds(config,record)
    edition=record.get('edition_discovery',{})
    candidate=edition.get('candidate')
    attempt = record.get('attempted_at')
    def date(value):
        try:
            return datetime.fromtimestamp(float(value), timezone.utc).isoformat(timespec='seconds') if value else None
        except (ValueError, TypeError, OverflowError, OSError):
            return None
    last = date(attempt)
    deferred = connection_deferred(record) or connection_deferred(edition)
    due = date(attempt + seconds) if enabled and last and seconds and not deferred else None
    from app.services import browser_reviews
    manual = next((r for r in browser_reviews.cached_snapshot()['reviews'] if r['source_url'] == url), None)
    manual = manual if manual and browser_reviews.known_block(record) else None
    from tools.publisher_review import automatic_candidate
    can_update = policy_state == 'active' and automatic_candidate(asset['id'], url, record, asset)
    blocked_reason = ('The latest publisher check did not provide a verified update. '+record.get('detail','')+' Automatic checks will retry; use Source settings to correct the link. The installed copy remains available.' if record.get('status') == 'error' else
                      'No verified publisher change is waiting to install. The installed copy remains available.')
    return {'policy': 'source_check', 'interval': interval, 'enabled': enabled,
            'can_update': bool(can_update), 'update_blocked_reason': None if can_update else blocked_reason,
            'warning_snoozed':warning_snoozed(config,url,now), 'warning_snoozed_until':date(config.get('source_policies',{}).get(url,{}).get('snoozed_until')), 'source_state':policy_state, 'consecutive_failures':record.get('consecutive_failures',0), 'failure_category':failure_category(record), 'browser_review': manual,
            'last_checked': last, 'last_success': date(record.get('checked_at')),
            'next_due': due, 'due_now': enabled and (not last or attempt + seconds <= now),
            'history_available': not state.get('unreadable', False),
            'result': policy_state if policy_state!='active' else 'edition_available' if candidate else 'deferred' if deferred else 'error' if edition.get('status')=='error' else ('browser_review_due' if manual['review_due'] else 'browser_review_scheduled') if manual else record.get('status', 'awaiting'), 'detail': ('Publisher checks '+policy_state+' by the caretaker. Installed copy retained; freshness is not established.') if policy_state!='active' else 'Publisher check deferred after a connection failure. Saved copy available.' if deferred else (edition.get('detail','')+' '+record.get('detail','')).strip() if candidate or edition.get('status')=='error' else ('Browser review due. Saved copy remains available.' if manual['review_due'] else 'Verified offline copy retained; browser review scheduled.') if manual else record.get('detail', ''),
            'available_edition': candidate, 'edition_check': edition,
            'pending_change': policy_state=='active' and bool(record.get('pending_change') or candidate), 'source_url': url,
            'pinned_version': asset.get('version_pin'),
            'link_repair':record.get('link_repair'),
            'scope': 'Checks recorded sources and configured edition families; supported editions update automatically and earlier editions are retained.'}
