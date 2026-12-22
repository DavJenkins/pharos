"""Publicly readable equipment references; caretaker authorization protects changes.

Uses the existing bounded publisher fetch/validation, atomic publication and event
facilities. SQLite transactions protect configuration, document versions and
preview approval; immutable content hashes make backups and deduplication simple.
"""
from contextlib import contextmanager
import hashlib
import ipaddress
import json
import os
from pathlib import Path
import re
import secrets
import shutil
import socket
import sqlite3
import subprocess
import tempfile
import time
from urllib.request import build_opener
import zipfile

STORE = Path('/var/lib/dataark/personal-reference')
MAX_FILE = 64 * 1024**2
MAX_BACKUP = 1024**3
INTERVAL = 7 * 86400


def initialize():
    if STORE.is_symlink(): raise ValueError('Private reference storage cannot be a symlink')
    STORE.mkdir(parents=True, exist_ok=True, mode=0o700)
    STORE.chmod(0o700)
    with connect() as db:
        db.executescript('''
        CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT NOT NULL);
        INSERT OR IGNORE INTO settings VALUES ('revision','0');
        CREATE TABLE IF NOT EXISTS products (id TEXT PRIMARY KEY, value TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS documents (id TEXT PRIMARY KEY, value TEXT NOT NULL,
          hash TEXT, status TEXT NOT NULL DEFAULT 'pending', detail TEXT NOT NULL DEFAULT '',
          checked REAL, next_check REAL NOT NULL DEFAULT 0, generation INTEGER NOT NULL DEFAULT 0);
        CREATE TABLE IF NOT EXISTS versions (document TEXT NOT NULL, hash TEXT NOT NULL,
          acquired REAL NOT NULL, PRIMARY KEY(document,hash));
        CREATE TABLE IF NOT EXISTS previews (token TEXT PRIMARY KEY, revision INTEGER NOT NULL,
          expires REAL NOT NULL, value TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS jobs (id TEXT PRIMARY KEY, state TEXT NOT NULL,
          done INTEGER NOT NULL, total INTEGER NOT NULL, started REAL NOT NULL,
          updated REAL NOT NULL, message TEXT NOT NULL);
        ''')
    secure(STORE/'library.sqlite3')


def secure(path):
    path.chmod(0o700 if path.is_dir() else 0o600)
    if hasattr(os, 'geteuid') and os.geteuid() == 0:
        owner = STORE.stat()
        os.chown(path, owner.st_uid, owner.st_gid)


@contextmanager
def connect():
    if not STORE.is_dir(): raise ValueError('Personal reference storage is not installed')
    if (STORE/'library.sqlite3').is_symlink():raise ValueError('Private database cannot be a symlink')
    db = sqlite3.connect(STORE/'library.sqlite3', timeout=10)
    db.row_factory = sqlite3.Row
    try:
        with db: yield db
    finally: db.close()


def text(value, limit=300):
    if not isinstance(value, str) or not value.strip() or len(value)>limit or '\x00' in value:
        raise ValueError('Expected a bounded nonempty text value')
    return value.strip()


def identity(value):
    if not isinstance(value,str) or not re.fullmatch('[a-z0-9][a-z0-9-]{0,79}',value):
        raise ValueError('Use a lowercase ID containing letters, digits and hyphens')
    return value


def validate(config):
    if not isinstance(config,dict) or not {'schema','products','documents'}<=set(config) or set(config)-{'schema','products','documents','$schema','description'} or config['schema']!=1:
        raise ValueError('Expected schema, products and documents, with optional $schema and description')
    schema='/assets/schemas/personal-reference.schema.json'
    if config.get('$schema',schema)!=schema:raise ValueError('Use the bundled Personal Reference schema')
    description=text(config.get('description','Private equipment references; review before acquisition. Never publish this household configuration.'),1500)
    if not isinstance(config['products'],list) or not isinstance(config['documents'],list) or len(config['products'])>500 or len(config['documents'])>2000:
        raise ValueError('Reference configuration exceeds its item limits')
    products={};documents={}
    for p in config['products']:
        if not isinstance(p,dict) or not {'id','title','category'}<=set(p) or set(p)-{'id','title','category','manufacturer','model','year','parent_id','identification','vin','type'}:
            raise ValueError('Unsupported product fields')
        key=identity(p['id'])
        if key in products: raise ValueError('Duplicate product ID')
        value={k:text(str(v) if k=='year' and type(v) is int else v,1000 if k=='identification' else 300) for k,v in p.items()}
        if 'type' in value and value['type'] not in ('equipment','vehicle'):raise ValueError('Equipment type must be equipment or vehicle')
        if 'vin' in value:
            from app.services.vehicle_reference import normalize_vin
            value['vin']=normalize_vin(value['vin'])
        products[key]=value
    for p in products.values():
        if p.get('parent_id') and (p['parent_id'] not in products or p['parent_id']==p['id']):raise ValueError('Unknown parent product')
        seen={p['id']};parent=p.get('parent_id')
        while parent:
            if parent in seen:raise ValueError('Product hierarchy contains a cycle')
            seen.add(parent);parent=products[parent].get('parent_id')
    for d in config['documents']:
        if not isinstance(d,dict) or not {'id','title','products','mode'}<=set(d) or set(d)-{'id','title','products','mode','url','publisher','kind','validation_text','applicability','source_page'}:
            raise ValueError('Unsupported document fields')
        key=identity(d['id'])
        if key in documents:raise ValueError('Duplicate document ID')
        if d['mode'] not in ('managed','manual'):raise ValueError('Choose managed or manual acquisition')
        if not isinstance(d['products'],list) or not d['products'] or len(d['products'])>50 or len(set(d['products']))!=len(d['products']) or any(x not in products for x in d['products']):raise ValueError('Unknown or duplicate document product')
        value={k:text(v,1500 if k in ('url','source_page','applicability') else 300) for k,v in d.items() if k not in ('products','validation_text')}
        value['products']=d['products']
        words=d.get('validation_text',[])
        if not isinstance(words,list) or len(words)>20:raise ValueError('Invalid identity checks')
        value['validation_text']=[text(w,120) for w in words]
        from tools.edition_discovery import public_url
        for field in ('url','source_page'):
            if value.get(field):public_url(value[field])
        if d['mode']=='managed' and (not value.get('url') or not words or not value.get('applicability')):raise ValueError('Managed documents need a publisher URL, applicability evidence and text checks')
        documents[key]=value
    return {'$schema':schema,'description':description,'schema':1,'products':list(products.values()),'documents':list(documents.values())}


def configuration(db):
    description=db.execute("SELECT value FROM settings WHERE key='description'").fetchone()
    return {'$schema':'/assets/schemas/personal-reference.schema.json','description':description[0] if description else 'Private household references; not public Ark defaults.','schema':1,'products':[json.loads(x[0]) for x in db.execute('SELECT value FROM products ORDER BY id')],
            'documents':[json.loads(x[0]) for x in db.execute('SELECT value FROM documents ORDER BY id')]}


def preview(config):
    config=validate(config)
    with connect() as db:
        db.execute('DELETE FROM previews WHERE expires<?',(time.time(),))
        revision=int(db.execute("SELECT value FROM settings WHERE key='revision'").fetchone()[0])
        token=secrets.token_urlsafe(24)
        db.execute('INSERT INTO previews VALUES (?,?,?,?)',(token,revision,time.time()+1800,json.dumps(config)))
    return {'token':token,'configuration':config,'message':'Review these changes. No documents have been acquired.'}


def approve(token):
    with connect() as db:
        db.execute('BEGIN IMMEDIATE')
        plan=db.execute('SELECT * FROM previews WHERE token=?',(token,)).fetchone()
        revision=int(db.execute("SELECT value FROM settings WHERE key='revision'").fetchone()[0])
        if not plan or plan['expires']<time.time() or plan['revision']!=revision:raise ValueError('Preview expired or configuration changed. Preview again.')
        config=validate(json.loads(plan['value']))
        db.execute("INSERT OR REPLACE INTO settings VALUES ('description',?)",(config['description'],))
        for p in config['products']:db.execute('INSERT OR REPLACE INTO products VALUES (?,?)',(p['id'],json.dumps(p)))
        for d in config['documents']:
            old=db.execute('SELECT * FROM documents WHERE id=?',(d['id'],)).fetchone()
            if old and old['hash'] and json.loads(old['value'])['mode']=='manual' and d['mode']!='manual':raise ValueError('A manually supplied document cannot become an automatic update target')
            if old:
                if json.loads(old['value'])!=d:db.execute('UPDATE documents SET value=?,generation=generation+1,next_check=0 WHERE id=?',(json.dumps(d),d['id']))
            else:db.execute('INSERT INTO documents(id,value) VALUES (?,?)',(d['id'],json.dumps(d)))
        db.execute("UPDATE settings SET value=? WHERE key='revision'",(str(revision+1),))
        db.execute('DELETE FROM previews WHERE token=?',(token,))
    notify('configuration_published')
    return {'message':'Reference configuration saved. Existing documents were retained.'}


def snapshot():
    with connect() as db:
        config=configuration(db)
        records={r['id']:dict(r) for r in db.execute('SELECT * FROM documents')}
        for d in config['documents']:
            r=records[d['id']]
            d.update(available=bool(r['hash']),status=r['status'],detail=r['detail'],last_checked=r['checked'],next_check=r['next_check'],sha256=r['hash'])
            d['versions']=[dict(v) for v in db.execute('SELECT hash,acquired FROM versions WHERE document=? ORDER BY acquired DESC',(d['id'],))]
        job=db.execute('SELECT * FROM jobs ORDER BY started DESC LIMIT 1').fetchone()
        config['job']=dict(job) if job else None
        return config


def blob_path(digest):
    if not isinstance(digest,str) or not re.fullmatch('[a-f0-9]{64}',digest):raise ValueError('Invalid document hash')
    folder=STORE/'documents'
    if folder.is_symlink():raise ValueError('Private document folder cannot be a symlink')
    path=folder/(digest+'.pdf')
    if path.is_symlink():raise ValueError('Private documents cannot be symlinks')
    return path


def validate_pdf(data,words):
    if not data.startswith(b'%PDF-') or len(data)>MAX_FILE:raise ValueError('Choose a PDF up to 64 MiB')
    with tempfile.TemporaryDirectory(prefix='ark-reference-') as folder:
        path=Path(folder)/'document.pdf';path.write_bytes(data)
        subprocess.run(['pdfinfo',str(path)],stdout=subprocess.DEVNULL,stderr=subprocess.PIPE,check=True,timeout=15)
        result=subprocess.check_output(['pdftotext','-f','1','-l','20',str(path),'-'],stderr=subprocess.DEVNULL,timeout=20).decode('utf-8',errors='replace')
    normalized=' '.join(result.casefold().split())
    if any(' '.join(word.casefold().split()) not in normalized for word in words):raise ValueError('Document does not match its configured identity checks')


def save_blob(data):
    digest=hashlib.sha256(data).hexdigest();path=blob_path(digest)
    path.parent.mkdir(exist_ok=True,mode=0o700);secure(path.parent)
    if not path.exists():
        if shutil.disk_usage(STORE).free<len(data)+256*1024**2:raise ValueError('Private storage needs more free space')
        with tempfile.NamedTemporaryFile(dir=path.parent,delete=False) as f:temp=Path(f.name);f.write(data);f.flush();os.fsync(f.fileno())
        try:secure(temp);os.replace(temp,path)
        finally:temp.unlink(missing_ok=True)
    elif hashlib.sha256(path.read_bytes()).hexdigest()!=digest:raise ValueError('Private document integrity check failed')
    return digest


def upload(document,data):
    with connect() as db:
        row=db.execute('SELECT * FROM documents WHERE id=?',(identity(document),)).fetchone()
        if not row or json.loads(row['value'])['mode']!='manual':raise ValueError('Choose a configured manual document')
        spec=json.loads(row['value'])
    validate_pdf(data,spec.get('validation_text',[]));digest=save_blob(data)
    with connect() as db:
        db.execute('BEGIN IMMEDIATE')
        current=db.execute('SELECT * FROM documents WHERE id=?',(document,)).fetchone()
        if current['generation']!=row['generation']:raise ValueError('Document settings changed. Upload again.')
        db.execute('INSERT OR IGNORE INTO versions VALUES (?,?,?)',(document,digest,time.time()))
        db.execute("UPDATE documents SET hash=?,status='installed',detail='Manually supplied; automatic replacement disabled' WHERE id=?",(digest,document))
    notify('document_uploaded');return {'message':'Manual PDF saved. Earlier versions are retained.','sha256':digest}


def document_path(document,digest=None):
    with connect() as db:
        row=db.execute('SELECT * FROM documents WHERE id=?',(identity(document),)).fetchone()
        if not row:raise ValueError('Unknown document')
        digest=digest or row['hash']
        if not db.execute('SELECT 1 FROM versions WHERE document=? AND hash=?',(document,digest)).fetchone():raise ValueError('Unknown document version')
    path=blob_path(digest)
    if not path.is_file():raise ValueError('Saved document is missing; restore its private backup')
    return path




def public_preview(document, public_title):
    """Review a sanitized publisher reference, never the household association."""
    from urllib.parse import urlsplit,parse_qsl
    with connect() as db:
        row=db.execute('SELECT * FROM documents WHERE id=?',(identity(document),)).fetchone()
        if not row or not row['hash']:raise ValueError('Acquire or upload the reference first')
        spec=json.loads(row['value'])
        from tools.edition_discovery import public_url
        source=spec.get('url') if spec['mode']=='managed' else None
        if source:
            public_url(source)
            if any(k.casefold() in {'token','key','api_key','apikey','auth','password','signature','sig','credential'} for k,v in parse_qsl(urlsplit(source).query)):raise ValueError('Use a public publisher address without access tokens')
        title=text(public_title,300)
        asset_id='reference-'+hashlib.sha256((source or row['hash']).encode()).hexdigest()[:24]
        value={'document':document,'generation':row['generation'],'hash':row['hash'],'asset':{'id':asset_id,'repository_id':'repairs','category':'pdf_reference','title':title,'relative_path':'reference-manuals/'+asset_id+'.pdf','service_endpoint':'/library-files/reference-manuals/'+asset_id+'.pdf','expected_hash':row['hash'],'update_policy':'manual','refresh_interval':'never','source_note':'Reference document supplied by the caretaker.'}}
        if source:value['asset'].update(download_url=source,online_url=source)
        db.execute('CREATE TABLE IF NOT EXISTS public_previews (token TEXT PRIMARY KEY, expires REAL NOT NULL, claimed REAL NOT NULL DEFAULT 0, value TEXT NOT NULL)')
        db.execute('DELETE FROM public_previews WHERE expires<?',(time.time(),))
        if db.execute('SELECT COUNT(*) FROM public_previews').fetchone()[0]>=100:raise ValueError('Too many pending reference previews; finish or wait for existing previews to expire')
        token=secrets.token_urlsafe(24);db.execute('INSERT INTO public_previews(token,expires,value) VALUES (?,?,?)',(token,time.time()+1800,json.dumps(value)))
    return {'token':token,'reference':value['asset'],'message':'This reference PDF and the metadata shown here will be available to everyone using the library.'}


def claim_public_preview(token):
    if not isinstance(token,str) or not re.fullmatch('[A-Za-z0-9_-]{32}',token):raise ValueError('Preview this reference first')
    with connect() as db:
        db.execute('BEGIN IMMEDIATE')
        if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='public_previews'").fetchone():raise ValueError('Preview this reference first')
        plan=db.execute('SELECT * FROM public_previews WHERE token=?',(token,)).fetchone();now=time.time()
        if not plan or plan['expires']<now:raise ValueError('Preview expired; review this reference again')
        if plan['claimed'] and now-plan['claimed']<360:raise ValueError('Reference publication is already running; wait before retrying')
        value=json.loads(plan['value'])
        if 'intake' in value:
            from app.services import browser_intake
            row=db.execute('SELECT value,created FROM browser_intake WHERE id=?',(value['intake'],)).fetchone()
            if not row or row['created']<now-browser_intake.TTL:raise ValueError('Intake expired; capture it again')
            path=browser_intake.path(value['intake'])
            data=path.read_bytes()
            if hashlib.sha256(data).hexdigest()!=value['hash']:raise ValueError('Captured PDF changed; capture it again')
            validate_pdf(data,[])
            db.execute('UPDATE public_previews SET claimed=? WHERE token=?',(now,token))
            return value,path
        row=db.execute('SELECT * FROM documents WHERE id=?',(value['document'],)).fetchone()
        if not row or row['hash']!=value['hash'] or row['generation']!=value['generation']:raise ValueError('The private document changed; review its current edition again')
        spec=json.loads(row['value'])
        source=spec.get('url') if spec['mode']=='managed' else None
        if source!=value['asset'].get('download_url'):raise ValueError('The reference source changed; review it again')
        db.execute('UPDATE public_previews SET claimed=? WHERE token=?',(now,token))
    path=document_path(value['document'])
    if hashlib.sha256(path.read_bytes()).hexdigest()!=value['hash']:raise ValueError('The saved publisher PDF failed its checksum')
    validate_pdf(path.read_bytes(),spec.get('validation_text',[]))
    return value,path


def finish_public_preview(token, success):
    with connect() as db:
        if success:db.execute('DELETE FROM public_previews WHERE token=?',(token,))
        else:db.execute('UPDATE public_previews SET claimed=0 WHERE token=?',(token,))


def label_photo(product, data, read_ocr=True):
    """Normalize a private label photo into the existing versioned PDF backup store."""
    import io
    from PIL import Image, ImageOps, UnidentifiedImageError
    if len(data)>12*1024**2:raise ValueError('Choose a JPEG or PNG up to 12 MiB')
    with connect() as db:
        row=db.execute('SELECT value FROM products WHERE id=?',(identity(product),)).fetchone()
        if not row:raise ValueError('Unknown equipment')
    try:
        with Image.open(io.BytesIO(data)) as original:
            if original.format not in ('JPEG','PNG') or original.width*original.height>20_000_000:raise ValueError('Choose a JPEG or PNG up to 20 megapixels')
            image=ImageOps.exif_transpose(original).convert('RGB');image.thumbnail((2400,2400))
            # New pixel-only image strips location, EXIF and other embedded metadata.
            clean=Image.new('RGB',image.size,'white');clean.paste(image)
            output=io.BytesIO();clean.save(output,format='PDF',resolution=150)
    except (UnidentifiedImageError,OSError,Image.DecompressionBombError) as error:
        raise ValueError('Choose a readable JPEG or PNG label photo') from None
    pdf=output.getvalue();validate_pdf(pdf,[]);digest=save_blob(pdf)
    document='label-'+hashlib.sha256(product.encode()).hexdigest()[:24]
    spec={'id':document,'title':'Equipment label photo','products':[product],'mode':'manual','kind':'Equipment label photo','applicability':'Owner-supplied label photograph; model identification still requires confirmation.','validation_text':[]}
    with connect() as db:
        db.execute('BEGIN IMMEDIATE')
        old=db.execute('SELECT value FROM documents WHERE id=?',(document,)).fetchone()
        if old and json.loads(old['value'])!=spec:raise ValueError('Label record conflicts with an existing document')
        db.execute('INSERT OR IGNORE INTO documents(id,value) VALUES (?,?)',(document,json.dumps(spec)))
        db.execute('INSERT OR IGNORE INTO versions VALUES (?,?,?)',(document,digest,time.time()))
        db.execute("UPDATE documents SET hash=?,status='installed',detail='Label photo saved as PDF; earlier photos retained' WHERE id=?",(digest,document))
        db.execute("UPDATE settings SET value=CAST(value AS INTEGER)+1 WHERE key='revision'")
    result={'message':'Label photo saved. Confirm its model before choosing a manual.','document':document,'ocr_available':bool(shutil.which('tesseract')),'text':'','suggested_model':''}
    if read_ocr and result['ocr_available']:
        with tempfile.TemporaryDirectory(dir=STORE,prefix='.label-') as folder:
            path=Path(folder)/'label.png';clean.save(path)
            try:
                raw=subprocess.check_output(['tesseract',str(path),'stdout','--psm','11'],stderr=subprocess.DEVNULL,timeout=25,env={**os.environ,'OMP_THREAD_LIMIT':'1'}).decode('utf-8',errors='replace')[:8000]
                result['text']=raw
                match=re.search(r'(?im)\bmodel(?:\s*(?:no\.?|number|#))?\s*[:#.-]?\s*([A-Z0-9][A-Z0-9./-]{3,79})',raw)
                if match:result['suggested_model']=match[1]
            except (OSError,subprocess.SubprocessError):result['message']+=' Automatic reading was unavailable; read the saved photo.'
    notify('label_photo_uploaded');return result



def manual_candidates(url):
    """Read an explicitly chosen publisher page; suggest links, never install them."""
    from html.parser import HTMLParser
    from urllib.parse import urljoin,urlsplit
    from tools.edition_discovery import public_url
    url=text(url,1500)
    try:data=publisher_fetch(url)
    except (OSError,ValueError,subprocess.SubprocessError) as error:
        from tools.check_reference_sources import failure_detail
        raise ValueError(failure_detail(error)) from None
    if data.startswith(b'%PDF-'):return {'candidates':[{'url':url,'title':'PDF at this address'}],'message':'Review model coverage before saving.'}
    if len(data)>2*1024**2:raise ValueError('Manufacturer page exceeds 2 MiB; choose a specific manuals page')
    class Links(HTMLParser):
        def __init__(self):super().__init__();self.items=[];self.href=None;self.label=[]
        def handle_starttag(self,tag,attrs):
            if tag=='a':self.href=dict(attrs).get('href');self.label=[]
        def handle_data(self,value):
            if self.href:self.label.append(value)
        def handle_endtag(self,tag):
            if tag=='a' and self.href:
                address=urljoin(url,self.href);self.href=None
                if len(self.items)>=30 or len(address)>1500 or not urlsplit(address).path.lower().endswith('.pdf'):return
                try:public_url(address)
                except ValueError:return
                if not any(item['url']==address for item in self.items):self.items.append({'url':address,'title':' '.join(' '.join(self.label).split())[:200] or 'Publisher PDF'})
    parser=Links();parser.feed(data.decode('utf-8',errors='replace'))
    return {'candidates':parser.items,'message':'Links found on the chosen page; not verified model matches.' if parser.items else 'No direct PDF links found. Use the manufacturer search or upload a PDF.'}


def inspect_manual(product,url,match_text):
    """Explicit, bounded inspection; does not register or install a candidate."""
    with connect() as db:
        if not db.execute('SELECT 1 FROM products WHERE id=?',(identity(product),)).fetchone():raise ValueError('Unknown equipment')
    match_text=text(match_text,120)
    try:
        data=publisher_fetch(text(url,1500));validate_pdf(data,[])
    except (OSError,ValueError,subprocess.SubprocessError) as error:
        from tools.check_reference_sources import failure_detail
        raise ValueError(failure_detail(error)) from None
    with tempfile.TemporaryDirectory(dir=STORE,prefix='.inspect-') as folder:
        path=Path(folder)/'manual.pdf';path.write_bytes(data)
        excerpt=subprocess.check_output(['pdftotext','-f','1','-l','20',str(path),'-'],stderr=subprocess.DEVNULL,timeout=20).decode('utf-8',errors='replace')
    normalized=' '.join(excerpt.casefold().split());needle=' '.join(match_text.casefold().split())
    return {'matched':needle in normalized,'check_text':match_text,'excerpt':excerpt[:12000], 'bytes':len(data), 'message':'Review the manufacturer and model coverage. A text match alone does not prove applicability.'}


def publisher_fetch(url):
    from tools.edition_discovery import public_url,PublisherRedirect,fetch
    def check(address):
        host=public_url(address)
        answers=socket.getaddrinfo(host,443,type=socket.SOCK_STREAM)
        if not answers or any(not ipaddress.ip_address(x[4][0]).is_global for x in answers):raise ValueError('Publisher address resolves to a private network')
    class Redirect(PublisherRedirect):
        def redirect_request(self,request,fp,code,msg,headers,newurl):
            check(newurl);return super().redirect_request(request,fp,code,msg,headers,newurl)
    check(url)
    return fetch(url,None,MAX_FILE,build_opener(Redirect(None)).open)


def queue(force=False):
    now=time.time()
    with connect() as db:
        db.execute('BEGIN IMMEDIATE')
        if db.execute("SELECT 1 FROM jobs WHERE state IN ('queued','running') AND updated>?",(now-1800,)).fetchone():raise ValueError('A reference update is already running')
        db.execute("UPDATE jobs SET state='interrupted',message='Previous worker stopped; installed documents retained' WHERE state IN ('queued','running')")
        db.execute('DELETE FROM jobs WHERE id IN (SELECT id FROM jobs ORDER BY started DESC LIMIT -1 OFFSET 99)')
        candidates=[r['id'] for r in db.execute('SELECT id,value,next_check FROM documents') if json.loads(r['value'])['mode']=='managed' and (force or r['next_check']<=now)]
        job=secrets.token_hex(12)
        db.execute('INSERT INTO jobs VALUES (?,?,?,?,?,?,?)',(job,'queued',0,len(candidates),now,now,'Reference update queued'))
    return {'id':job,'documents':candidates,'message':'Reference update queued'}


def update(job,fetcher=publisher_fetch):
    try:_update(job,fetcher)
    except Exception:
        with connect() as db:
            changed=db.execute("UPDATE jobs SET state='failed',message='Reference check stopped; installed documents retained',updated=? WHERE id=? AND state IN ('queued','running')",(time.time(),job['id'])).rowcount
        if changed:notify('maintenance_failed')
        raise


def _update(job,fetcher):
    started=time.monotonic();failures=0
    with connect() as db:
        claim=db.execute("UPDATE jobs SET state='running',updated=? WHERE id=? AND state='queued'",(time.time(),job['id']))
        if claim.rowcount!=1:raise ValueError('Reference job is no longer queued')
    for index,doc_id in enumerate(job['documents']):
        if time.monotonic()-started>300:break
        with connect() as db:
            row=db.execute('SELECT * FROM documents WHERE id=?',(doc_id,)).fetchone()
            db.execute('UPDATE jobs SET message=?,done=?,updated=? WHERE id=?',('Checking reference '+str(index+1)+' of '+str(len(job['documents'])),index,time.time(),job['id']))
        if not row:continue
        spec=json.loads(row['value'])
        if spec['mode']!='managed':continue
        now=time.time()
        try:
            data=fetcher(spec['url']);validate_pdf(data,spec['validation_text']);digest=save_blob(data)
            with connect() as db:
                db.execute('BEGIN IMMEDIATE')
                current=db.execute('SELECT generation FROM documents WHERE id=?',(doc_id,)).fetchone()
                if current[0]!=row['generation']:continue
                db.execute('INSERT OR IGNORE INTO versions VALUES (?,?,?)',(doc_id,digest,now))
                db.execute("UPDATE documents SET hash=?,status='installed',detail=?,checked=?,next_check=? WHERE id=?",(digest,'Publisher verified; earlier editions retained',now,now+INTERVAL,doc_id))
        except (OSError,ValueError,subprocess.SubprocessError) as error:
            failures+=1
            from tools.check_reference_sources import failure_detail
            detail=failure_detail(error)
            with connect() as db:db.execute("UPDATE documents SET status='attention',detail=?,checked=?,next_check=? WHERE id=? AND generation=?",(detail[:500],now,now+86400,doc_id,row['generation']))
        with connect() as db:db.execute('UPDATE jobs SET done=?,updated=? WHERE id=?',(index+1,time.time(),job['id']))
    with connect() as db:
        progress=db.execute('SELECT done,total FROM jobs WHERE id=?',(job['id'],)).fetchone()
        complete=progress['done']==progress['total']
        db.execute('UPDATE jobs SET state=?,message=?,updated=? WHERE id=?',('complete' if complete else 'partial',('Reference check finished' if complete else 'Check paused at its time limit; unchecked references remain due')+'; '+str(failures)+' need attention',time.time(),job['id']))
    notify('maintenance_completed')


def maintain():
    if not (STORE/'library.sqlite3').is_file():return
    try:job=queue()
    except ValueError:return
    update(job)


def notify(action):
    # Never send household names, model numbers, source URLs or filenames to HA/logs.
    try:
        from app.services.library_events import emit
        emit('operation_completed',action='personal_reference',outcome=action)
    except (ImportError,OSError):pass


def backup(target):
    """A private, self-contained snapshot; no public recovery mirror entry."""
    with connect() as db:
        db.execute('BEGIN')
        value={'configuration':configuration(db),'documents':[dict(r) for r in db.execute('SELECT id,hash,status,detail,checked,next_check FROM documents')],
               'versions':[dict(r) for r in db.execute('SELECT * FROM versions ORDER BY document,acquired')]}
        hashes={r['hash'] for r in value['versions']}
        if sum(blob_path(h).stat().st_size for h in hashes)>MAX_BACKUP-4*1024**2:raise ValueError('Private reference backup exceeds 1 GiB; use the private appliance backup procedure')
        with zipfile.ZipFile(target,'w',zipfile.ZIP_STORED) as z:
            z.writestr('catalogue.json',json.dumps(value))
            for digest in sorted(hashes):z.write(blob_path(digest),'documents/'+digest+'.pdf')
    target.chmod(0o600);return target


def restore(source):
    """Validated, additive private restore; never deletes existing documents."""
    with zipfile.ZipFile(source) as z:
        names=z.namelist()
        if any(i.flag_bits&1 for i in z.infolist()):raise ValueError('Encrypted ZIP archives are not supported here')
        if len(names)!=len(set(names)) or len(names)>10001 or sum(i.file_size for i in z.infolist())>MAX_BACKUP+4*1024**2:raise ValueError('Invalid or oversized reference backup')
        if 'catalogue.json' not in names or z.getinfo('catalogue.json').file_size>4*1024**2:raise ValueError('Invalid backup catalogue')
        value=json.loads(z.read('catalogue.json'));config=validate(value['configuration'])
        doc_ids={d['id'] for d in config['documents']};hashes=set()
        for v in value['versions']:
            if set(v)!={'document','hash','acquired'} or v['document'] not in doc_ids or not isinstance(v['acquired'],(int,float)):raise ValueError('Invalid version record')
            blob_path(v['hash']);hashes.add(v['hash'])
        expected={'catalogue.json'}|{'documents/'+h+'.pdf' for h in hashes}
        if set(names)!=expected:raise ValueError('Unexpected backup files')
        for d in value['documents']:
            if d['id'] not in doc_ids or d['hash'] and not any(v['document']==d['id'] and v['hash']==d['hash'] for v in value['versions']):raise ValueError('Invalid current document version')
        with tempfile.TemporaryDirectory(dir=STORE,prefix='.restore-') as folder:
            stage=Path(folder)
            for digest in hashes:
                name='documents/'+digest+'.pdf'
                if z.getinfo(name).file_size>MAX_FILE:raise ValueError('Backup document exceeds limit')
                data=z.read(name)
                if hashlib.sha256(data).hexdigest()!=digest:raise ValueError('Backup document checksum mismatch')
                validate_pdf(data,[]);(stage/(digest+'.pdf')).write_bytes(data)
            # All input is verified before changing configuration or document pointers.
            for digest in hashes:save_blob((stage/(digest+'.pdf')).read_bytes())
            with connect() as db:
                db.execute('BEGIN IMMEDIATE')
                if db.execute('SELECT COUNT(*) FROM products').fetchone()[0]==0:
                    db.execute("INSERT OR REPLACE INTO settings VALUES ('description',?)",(config['description'],))
                for p in config['products']:db.execute('INSERT OR IGNORE INTO products VALUES (?,?)',(p['id'],json.dumps(p)))
                for d in config['documents']:
                    previous=db.execute('SELECT value FROM documents WHERE id=?',(d['id'],)).fetchone()
                    if previous and d['mode']=='manual' and json.loads(previous['value'])['mode']!='manual':raise ValueError('A manual backup conflicts with an automatic document; review its configuration first')
                    db.execute('INSERT OR IGNORE INTO documents(id,value) VALUES (?,?)',(d['id'],json.dumps(d)))
                for v in value['versions']:db.execute('INSERT OR IGNORE INTO versions VALUES (?,?,?)',(v['document'],v['hash'],v['acquired']))
                for d in value['documents']:
                    # Restoring never overwrites a newer document already present.
                    db.execute("UPDATE documents SET hash=?,status='installed',detail='Restored from private backup' WHERE id=? AND hash IS NULL",(d['hash'],d['id']))
                db.execute("UPDATE settings SET value=CAST(value AS INTEGER)+1 WHERE key='revision'")
    return {'message':'Private references restored; existing documents retained.'}
