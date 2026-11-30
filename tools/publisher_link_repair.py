"""Bounded Core Knowledge link relocation, proposed by checks and reverified as root."""
import hashlib
import html
import json
import re
import tempfile
import time
import unicodedata
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin, urlsplit

HOSTS = {'www.coreknowledge.org'}


def normalized(text):
    return re.sub('[^a-z0-9]', '', unicodedata.normalize('NFKD', text).encode('ascii', 'ignore').decode().lower())


class Links(HTMLParser):
    def __init__(self):
        super().__init__(); self.links = set()

    def handle_starttag(self, tag, attrs):
        if tag == 'a' and len(self.links) < 1000:
            href = dict(attrs).get('href')
            if href: self.links.add(html.unescape(href))


def recipe(asset, root):
    if not asset['id'].startswith('curriculum-ck-'): return None
    data = json.loads((root/'deploy/reference/curriculum-catalogue.json').read_text())
    row = next((r for r in data['records'] if 'curriculum-'+r['id'] == asset['id']), None)
    if not row or row.get('publisher') != 'Core Knowledge Foundation': return None
    contexts = row.get('contexts') or []
    if len(contexts) != 1: raise ValueError('Shared curriculum resource needs caretaker review')
    context = contexts[0]
    grades = context.get('grades', [])
    if len(grades) != 1 or not re.fullmatch('[1-8]', grades[0]): return None
    unit = re.fullmatch(r'(CKSci|CKLA) Unit ([1-9][0-9]?): (.+)', context.get('unit', ''))
    if not unit: return None
    roles = context.get('roles', [])
    if roles == ['Student material']: role, marker = 'student', r'(?:^|[_-])(?:sr|sb)(?:[_-]|\.pdf$)|student|reader'
    elif roles == ['Teacher guide']: role, marker = 'teacher', r'(?:^|[_-])tg(?:[_-]|\.pdf$)|teacher'
    elif roles == ['Supporting resource'] and 'activity' in row.get('url', '').lower(): role, marker = 'activity', r'activity[-_ ]?book'
    else: return None
    page = context.get('source_page', '')
    from tools.edition_discovery import public_url
    public_url(page, HOSTS)
    if not urlsplit(page).path.startswith('/free-resource/'): raise ValueError('Unapproved unit page')
    return {'page':page, 'prefix':unit[1]+r'[_-]?G'+grades[0]+r'[_-]?U'+unit[2]+r'[_-]',
            'title':unit[3], 'grade':grades[0], 'role':role, 'marker':marker}


def validate_pdf(data, rule):
    from tools.install_curriculum import inspect_pdf
    import subprocess
    with tempfile.TemporaryDirectory(prefix='ark-link-verify-') as folder:
        path=Path(folder)/'document.pdf';path.write_bytes(data)
        pages, license, _ = inspect_pdf(path, 'Core Knowledge Foundation')
        text=subprocess.check_output(['pdftotext','-f','1','-l','5',str(path),'-'],text=True,timeout=45)
    # Science reader covers omit the grade. The exact grade/unit filename and
    # recorded official unit page are already required by discover(). Reject
    # a contradictory printed grade when present, rather than demanding absent text.
    grades=re.findall(r'\bGRADE\s+([1-8])\b',text,re.I)
    text=normalized(text)
    if normalized(rule['title']) not in text or (grades and rule['grade'] not in grades):
        raise ValueError('Replacement title or grade does not match the installed resource')
    role_marker={'student':'', 'teacher':'teacherguide', 'activity':'activitybook'}[rule['role']]
    if role_marker and role_marker not in text: raise ValueError('Replacement has the wrong resource role')
    if rule['role']=='student' and ('teacherguide' in text[:500] or 'activitybook' in text[:500]):
        raise ValueError('Student reader was replaced with a different component')
    return {'pages':pages,'license':license}


def discover(asset, old_url, root, fetcher=None, validator=validate_pdf):
    rule=recipe(asset, root)
    if not rule: return None
    from tools.edition_discovery import fetch, PublisherRedirect, public_url
    from urllib.request import build_opener
    if fetcher is None:
        opener=build_opener(PublisherRedirect(HOSTS)).open
        fetcher=lambda url,limit:fetch(url,HOSTS,limit,opener)
    page=fetcher(rule['page'],2*1024**2)
    parser=Links();parser.feed(page.decode('utf-8',errors='replace'))
    candidates=set()
    for href in parser.links:
        url=urljoin(rule['page'],href)
        try:public_url(url,HOSTS)
        except ValueError:continue
        parts=urlsplit(url)
        if parts.query or parts.fragment or not parts.path.startswith('/wp-content/uploads/') or not parts.path.lower().endswith('.pdf'):continue
        name=parts.path.rsplit('/',1)[-1]
        if url!=old_url and re.match(rule['prefix'],name,re.I) and re.search(rule['marker'],name,re.I):candidates.add(url)
    if len(candidates)!=1:raise ValueError('No unique matching publisher download; caretaker review needed')
    url=candidates.pop();data=fetcher(url,50*1024**2)
    if not data.startswith(b'%PDF-'):raise ValueError('Replacement is not a PDF')
    info=validator(data,rule)
    return {'url':url,'sha256':hashlib.sha256(data).hexdigest(),'bytes':len(data),'source_page':rule['page'],
            'asset_id':asset['id'], **info}


def recover(journal, allowed):
    from app.services.manifest import atomic_write
    if not journal.exists():return
    record=json.loads(journal.read_text())
    if record['state']!='prepared':return
    for entry in record['files']:
        target=Path(entry['target']);backup=journal.parent/entry['backup']
        if target not in allowed or backup.parent!=journal.parent:raise ValueError('Invalid link-repair checkpoint')
        data=backup.read_bytes()
        if hashlib.sha256(data).hexdigest()!=entry['sha256']:raise ValueError('Damaged link-repair checkpoint')
        atomic_write(target,data)
    atomic_write(journal,json.dumps(dict(record,state='rolled_back')).encode())


def commit(changes, journal):
    from app.services.manifest import atomic_write
    journal.parent.mkdir(parents=True,exist_ok=True,mode=0o700)
    record={'state':'prepared','files':[]}
    for index,(path,data) in enumerate(changes.items()):
        original=path.read_bytes();name=str(index)+'.before';atomic_write(journal.parent/name,original)
        record['files'].append({'target':str(path),'backup':name,'sha256':hashlib.sha256(original).hexdigest()})
    atomic_write(journal,json.dumps(record).encode())
    try:
        for path,data in changes.items():atomic_write(path,data)
    except Exception:
        recover(journal,set(changes));raise
    atomic_write(journal,json.dumps(dict(record,state='committed')).encode())


def process_pending():
    """Root-only scheduler path: never trusts an unprivileged proposal's URL or hash."""
    import fcntl
    from tools import publisher_review as worker
    from app.services import reference_checks as checks
    from app.services.manifest import load_manifest,atomic_write
    from tools.library_removal import serialize
    root=worker.ROOT;journal=worker.STATE/'link-repair/current.json'
    allowed={root/'dataark.yaml',root/'deploy/reference/curriculum-catalogue.json',checks.CONFIG,checks.STATE}
    from contextlib import contextmanager
    @contextmanager
    def locks():
        with worker.locked(),(checks.STATE.parent/'worker.lock').open('a') as a,worker.UPDATES_LOCK.open('a') as b,worker.source_settings_lock():
            fcntl.flock(a,fcntl.LOCK_EX|fcntl.LOCK_NB);fcntl.flock(b,fcntl.LOCK_EX|fcntl.LOCK_NB);yield
    if journal.exists() and json.loads(journal.read_text()).get('state')=='prepared':
        with locks():recover(journal,allowed)
    state=checks.read(checks.STATE,{'sources':{}})
    pending=next(((url,row) for url,row in state['sources'].items() if row.get('link_repair',{}).get('state')=='proposed' and row['link_repair'].get('retry_at',0)<=time.time()),None)
    if not pending:return
    old,row=pending;proposal=row['link_repair'];manifest=load_manifest(root/'dataark.yaml');config=checks.settings()
    if not config.get('enabled'):return
    asset=next((a for a in manifest['assets'] if a['id']==proposal.get('asset_id') and not a.get('removed') and a.get('update_policy')!='pin_version' and checks.source(a,config)==old),None)
    if not asset or checks.source_policy(config,old)!='active':return
    progress=worker.STATE/'progress/link-repair.json'
    progress.parent.mkdir(parents=True,exist_ok=True)
    import shutil
    shutil.chown(progress.parent,group='admin');progress.parent.chmod(0o750)
    atomic_write(progress,json.dumps({'state':'verifying','asset':asset.get('title',asset['id']),'phase':'Verifying a replacement publisher link','indeterminate_reason':'Checking the official unit page and PDF identity; this phase has no measurable total.','started_at':time.time(),'observed_at':time.time()}).encode());progress.chmod(0o640);shutil.chown(progress,group='admin')
    try:
        candidate=discover(asset,old,root)
        if not candidate:raise ValueError('No supported publisher relocation recipe')
    except Exception as error:
        with locks():
            state=checks.read(checks.STATE,{'sources':{}});current=state['sources'].get(old,{})
            if current.get('link_repair')==proposal:
                current['link_repair']=dict(proposal,retry_at=time.time()+3600,detail=str(error)[:300]);atomic_write(checks.STATE,json.dumps(state,indent=2).encode())
        return
    finally:
        atomic_write(progress,json.dumps({'state':'idle','observed_at':time.time()}).encode());progress.chmod(0o640);shutil.chown(progress,group='admin')
    with locks():
        manifest=load_manifest(root/'dataark.yaml');config=checks.settings();state=checks.read(checks.STATE,{'sources':{}})
        current=next((a for a in manifest['assets'] if a['id']==asset['id']),None)
        if not config.get('enabled') or not current or checks.source(current,config)!=old or current.get('removed') or current.get('update_policy')=='pin_version' or checks.source_policy(config,old)!='active':return
        if state['sources'].get(old,{}).get('link_repair')!=proposal:return
        url=candidate['url'];current['download_url']=url
        config.setdefault('source_overrides',{})[current['id']]=url
        config.setdefault('source_policies',{})[url]=dict(config.get('source_policies',{}).get(old,{}),state='active',updated_at=time.time())
        if not any(a['id']!=current['id'] and checks.source(a,config)==old for a in manifest['assets']):config['source_policies'][old]={'state':'retired','updated_at':time.time()}
        changed=current.get('expected_hash')!=candidate['sha256']
        state['sources'][old]['link_repair']=dict(candidate,state='repaired',repaired_at=time.time())
        state['sources'][url]={'status':'changed' if changed else 'unchanged','pending_change':changed,'baseline':current.get('expected_hash') or candidate['sha256'],'fingerprint':candidate['sha256'],'fingerprint_kind':'bytes','checked_at':time.time(),'attempted_at':time.time(),'consecutive_failures':0,'detail':'Publisher link repaired automatically from its verified unit page.','relocation':candidate}
        catalogue_path=root/'deploy/reference/curriculum-catalogue.json';catalogue=json.loads(catalogue_path.read_text())
        for record in catalogue['records']:
            if 'curriculum-'+record['id']==current['id']:record['url']=url
        changes={root/'dataark.yaml':serialize(manifest).encode(),catalogue_path:json.dumps(catalogue,ensure_ascii=False,indent=2).encode(),checks.CONFIG:json.dumps(config,indent=2).encode(),checks.STATE:json.dumps(state,indent=2).encode()}
        # The durable recovery-copy request precedes the metadata transaction.
        atomic_write(worker.profile_sync_marker(),json.dumps({'pending':True,'requested_at':time.time()}).encode())
        commit(changes,journal)
        from app.services.collection_changes import safe_record
        safe_record('configuration_published',action='publisher_link_repair',collection_id=current['id'],title=current['title'])
