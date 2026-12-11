"""Explicit browser-selected PDF intake; bounded staging, reviewed publication.

Staging expires after seven days, at most 20 files / 256 MiB. Published files
use the existing manifest, content profile and configuration publication path.
No URL is fetched here; captured bytes and provenance are supplied together.
"""
import hashlib
import json
import secrets
import time
from urllib.parse import urlsplit, parse_qsl
from app.services import personal_reference as refs
from app.services import configuration

TTL=7*86400
MAX_FILES=20
MAX_BYTES=256*1024**2

def source_url(value):
    from tools.edition_discovery import public_url
    value=refs.text(value,1500);public_url(value)
    if urlsplit(value).fragment or any(k.casefold() in {'token','key','api_key','apikey','auth','password','signature','sig','credential'} for k,v in parse_qsl(urlsplit(value).query)):
        raise ValueError('Use a public source address without access tokens or a fragment')
    return value

def folder():
    if refs.STORE.is_symlink():raise ValueError('Unsafe intake storage')
    p=refs.STORE/'browser-intake'
    if p.is_symlink():raise ValueError('Unsafe intake storage')
    p.mkdir(exist_ok=True,mode=0o700);refs.secure(p)
    return p

def path(token):
    import re
    if not isinstance(token,str) or not re.fullmatch('[A-Za-z0-9_-]{32}',token):raise ValueError('Unknown intake file')
    p=folder()/(token+'.pdf')
    if p.is_symlink() or (p.exists() and not p.is_file()):raise ValueError('Unsafe intake file')
    return p

def setup(db):
    db.execute('CREATE TABLE IF NOT EXISTS browser_intake (id TEXT PRIMARY KEY, value TEXT NOT NULL, created REAL NOT NULL, bytes INTEGER NOT NULL)')
    for p in folder().glob('*.pdf'):
        if len(p.stem)==32 and not p.is_symlink() and p.is_file() and p.stat().st_mtime<time.time()-TTL:
            # Remove expired files, including a crash between file and DB writes.
            path(p.stem).unlink(missing_ok=True)
    for row in db.execute('SELECT id FROM browser_intake WHERE created<?',(time.time()-TTL,)).fetchall():
        path(row['id']).unlink(missing_ok=True)
        db.execute('DELETE FROM browser_intake WHERE id=?',(row['id'],))

def stage(data,source,title):
    source=source_url(source);title=refs.text(title,300)
    refs.validate_pdf(data,[])
    token=secrets.token_urlsafe(24);p=path(token)
    value={'id':token,'title':title,'source_url':source,'sha256':hashlib.sha256(data).hexdigest(),'bytes':len(data),'retrieved_at':time.time()}
    with refs.connect() as db:
        db.execute('BEGIN IMMEDIATE');setup(db)
        staged=list(folder().glob('*.pdf'))
        if any(p.is_symlink() or not p.is_file() for p in staged):raise ValueError('Unsafe intake storage')
        if len(staged)>=MAX_FILES or sum(p.stat().st_size for p in staged)+len(data)>MAX_BYTES:raise ValueError('Intake is full; publish or discard pending files first')
        import shutil
        if shutil.disk_usage(refs.STORE).free<len(data)+256*1024**2:raise ValueError('Insufficient intake storage')
        try:
            with p.open('xb') as f:f.write(data);f.flush();__import__('os').fsync(f.fileno())
            refs.secure(p)
            db.execute('INSERT INTO browser_intake VALUES (?,?,?,?)',(token,json.dumps(value),time.time(),len(data)))
        except BaseException:p.unlink(missing_ok=True);raise
    return {'ok':True,'message':'PDF captured. Review its title and collection in Add to Data Ark before publishing.','intake_id':token,'url':'/add-to-ark.html'}

def snapshot():
    with refs.connect() as db:
        setup(db);items=[json.loads(r['value']) for r in db.execute('SELECT value FROM browser_intake ORDER BY created DESC')]
    live=configuration.current()[1]
    collections=[{'id':r['id'],'title':r['title']} for r in live['repositories'] if r.get('category')=='content_sources' and not r.get('removed')]
    return {'items':items,'collections':collections}

def discard(token):
    with refs.connect() as db:
        db.execute('BEGIN IMMEDIATE');setup(db)
        db.execute('DELETE FROM browser_intake WHERE id=?',(token,));path(token).unlink(missing_ok=True)
    return {'message':'Unpublished intake discarded.'}

def preview(token,title,collection):
    title=refs.text(title,300)
    if collection not in {r['id'] for r in snapshot()['collections']}:raise ValueError('Choose an existing content collection')
    with refs.connect() as db:
        row=db.execute('SELECT value FROM browser_intake WHERE id=?',(token,)).fetchone()
        if not row:raise ValueError('Intake expired or was discarded; capture it again')
        item=json.loads(row['value']);p=path(token)
        if hashlib.sha256(p.read_bytes()).hexdigest()!=item['sha256']:raise ValueError('Captured PDF changed; capture it again')
        asset_id='reference-'+item['sha256'][:24]
        asset={'id':asset_id,'repository_id':collection,'category':'pdf_reference','title':title,'relative_path':'reference-manuals/'+asset_id+'.pdf','service_endpoint':'/library-files/reference-manuals/'+asset_id+'.pdf','expected_hash':item['sha256'],'update_policy':'manual','refresh_interval':'never','online_url':item['source_url'],'source_note':'Browser-selected PDF; retrieved '+__import__('datetime').datetime.fromtimestamp(item['retrieved_at'],__import__('datetime').timezone.utc).isoformat()+'. Source: '+item['source_url']+'. Caretaker reviewed; no automatic replacement.'}
        value={'intake':token,'hash':item['sha256'],'asset':asset}
        db.execute('CREATE TABLE IF NOT EXISTS public_previews (token TEXT PRIMARY KEY, expires REAL NOT NULL, claimed REAL NOT NULL DEFAULT 0, value TEXT NOT NULL)')
        db.execute('DELETE FROM public_previews WHERE expires<?',(time.time(),))
        if db.execute('SELECT COUNT(*) FROM public_previews').fetchone()[0]>=100:raise ValueError('Too many pending previews')
        review=secrets.token_urlsafe(24);db.execute('INSERT INTO public_previews(token,expires,value) VALUES (?,?,?)',(review,time.time()+1800,json.dumps(value)))
    return {'token':review,'reference':asset,'message':'Publish this PDF and source reference for everyone using this Data Ark.'}


def document(token):
    with refs.connect() as db:
        setup(db)
        row=db.execute('SELECT created FROM browser_intake WHERE id=?',(token,)).fetchone()
        if not row or row['created']<time.time()-TTL:raise ValueError('Intake expired or was discarded')
    return path(token)
