"""Complete DEJ application bundles backed by the existing content recipe.

The registry is public configuration, never a source of credentials or entitlements.

"""

import hashlib

import html

import json

import os

from pathlib import Path,PurePosixPath

import re

import shutil

import tempfile

from urllib.parse import urlsplit

from urllib.request import Request,urlopen





def digest(data):return hashlib.sha256(data).hexdigest()



def relative(value):

 p=PurePosixPath(value)

 if not value or p.is_absolute() or any(x in ('..','.') for x in p.parts) or '\\' in value or ':' in value:raise ValueError('Invalid offering path')

 return p



def transform(data,profile):
 if not profile:return data
 if profile=='ark-local-manifest':
  manifest=json.loads(data);manifest['start_url']='./index.html';manifest['description']='A forgiving keyboard and communication aid served locally by your Data Ark. Speech requires an offline voice on your device.'
  return (json.dumps(manifest,indent=2)+'\n').encode()
 if profile not in ('ark-no-ping','ark-public-ping'):raise ValueError('Unknown offering transformation')
 text=data.decode('utf-8');pattern=r'(window\.COMMUNICATE_PING_CONFIG\s*=\s*Object\.freeze\(\{\s*)enabled:\s*(?:true|false),\s*endpoint:\s*(?:null|[\'\"][^\'\"]*[\'\"]),'
 text,n=re.subn(pattern,r'\1enabled: false, endpoint: null,',text)
 if n!=1:raise ValueError('Published app PING configuration was not found exactly once')
 if profile=='ark-public-ping':
  text=text.replace('enabled: false, endpoint: null,',"enabled: true, endpoint: 'https://www.dejsoftware.com/api/communicate-ping',",1)
  old="  if ((!loopback&&!hostedPreview&&!hostedProduction) || !config.endpoint || endpoint.origin!==location.origin) return;"
  new="  const publicReceiver=endpoint.protocol==='https:'&&endpoint.hostname==='www.dejsoftware.com'&&!endpoint.port&&endpoint.pathname==='/api/communicate-ping'&&!endpoint.search&&!endpoint.hash&&!endpoint.username&&!endpoint.password;\n  if ((!loopback&&!hostedPreview&&!hostedProduction&&!publicReceiver) || !config.endpoint || (endpoint.origin!==location.origin&&!publicReceiver)) return;"
  if text.count(old)==1:text=text.replace(old,new,1)
  elif text.count(new)!=1 and text.count(new.replace('\n','\r\n'))!=1:raise ValueError('Published PING origin guard changed; explicit profile review required')
  if text.count("new URL('./',location.href)")!=1:raise ValueError('Published app update path changed; profile review required')
  text=text.replace("new URL('./',location.href)","new URL('index.html',location.href)",1)
 return text.encode('utf-8')


def fetch(item,progress=None):

 url=item['url'];parts=urlsplit(url)

 if parts.scheme!='https' or parts.hostname not in {'dejsoftware.com','www.dejsoftware.com','github.com','release-assets.githubusercontent.com','objects.githubusercontent.com','gnupg.org','www.gnupg.org','files.gpg4win.org','www.gpg4win.org','f-droid.org'} or parts.username or parts.password:raise ValueError('Unapproved offering source')

 with urlopen(Request(url,headers={'User-Agent':'DataArk-offerings/1'}),timeout=45) as response:

  final=urlsplit(response.url)

  if final.scheme!='https' or final.hostname not in {'dejsoftware.com','www.dejsoftware.com','github.com','release-assets.githubusercontent.com','objects.githubusercontent.com','gnupg.org','www.gnupg.org','files.gpg4win.org','www.gpg4win.org','f-droid.org'} or final.username or final.password:raise ValueError('Unapproved offering redirect')

  chunks=[];received=0;size=int(item.get('source_bytes',item['bytes']))
  while True:
   block=response.read(min(1024*1024,size+1-received))
   if not block:break
   chunks.append(block);received+=len(block)
   if progress:progress('Downloading verified source',received,size,'bytes')
   if received>size:break
  data=b''.join(chunks)

 expected=item.get('source_sha256',item['sha256']);size=item.get('source_bytes',item['bytes'])

 if len(data)!=size or digest(data)!=expected:raise ValueError('Offering source changed; verified bundle metadata required')

 return transform(data,item.get('transform'))



def verified(path,item):

 if not path.is_file() or path.is_symlink() or path.stat().st_size!=item['bytes']:return False
 with path.open('rb') as stream:return hashlib.file_digest(stream,'sha256').hexdigest()==item['sha256']



def validate(config):

 if config.get('schema')!=2 or not config.get('offerings'):raise ValueError('Unsupported offering registry')
 collection=config.get('content_directory','communication')
 if collection not in ('communication','software'):raise ValueError('Invalid software collection')

 files={f['path']:f for f in config['files']}

 if len(files)!=len(config['files']):raise ValueError('Duplicate offering file')

 claimed=set();ids=set()

 for item in config['offerings']:

  if item['id'] in ids or not re.fullmatch('[a-z0-9-]+',item['id']):raise ValueError('Invalid offering identity')

  ids.add(item['id'])

  if item.get('availability')=='restricted':continue

  base=relative(item['directory'])

  if len(base.parts)<2 or base.parts[0]!=collection:raise ValueError('Offering outside approved software collections')

  for name in item['files']:

   path=relative(name)

   if path.parts[:len(base.parts)]!=base.parts or name not in files or name in claimed:raise ValueError('Overlapping or unregistered offering payload')

   claimed.add(name);f=files[name]
   u=urlsplit(f['url'])
   if u.scheme!='https' or u.username or u.password:raise ValueError('Offering sources must be public HTTPS URLs')

   if not re.fullmatch('[a-f0-9]{64}',f['sha256']) or not 0<f['bytes']<=(512 if base.parts[0]=='software' else 128)*1024**2:raise ValueError('Invalid offering integrity metadata')

  if item['launch_path'] not in item['files']:raise ValueError('Offering launch target missing')

 if claimed!=set(files):raise ValueError('Unassigned offering files')

 return files



def recover_activation(root,offering):
 collection=relative(offering['directory']).parts[0]
 journal=root/collection/('.activate-'+offering['id']+'.json')
 if not journal.exists():return
 if journal.is_symlink() or journal.stat().st_size>16384:raise ValueError('Invalid offering activation checkpoint')
 record=json.loads(journal.read_text());base=root/relative(offering['directory'])
 if record.get('directory')!=offering['directory']:raise ValueError('Offering activation target changed')
 old_name=record.get('previous');stage_name=record.get('stage')
 if old_name is not None and not re.fullmatch(re.escape(collection)+r'/[.]previous/'+re.escape(offering['id'])+r'/edition-[a-z0-9_]+',old_name):raise ValueError('Invalid previous offering checkpoint')
 prefix=Path(offering['directory']).parent.as_posix()+'/.offering-stage-'
 if not isinstance(stage_name,str) or not stage_name.startswith(prefix) or '/' in stage_name[len(prefix):] or not re.fullmatch('[a-z0-9_]+',stage_name[len(prefix):]):raise ValueError('Invalid offering stage checkpoint')
 old=root/old_name if old_name else None;stage=root/stage_name
 if base.is_symlink() or stage.is_symlink() or old and old.is_symlink():raise ValueError('Symlink in activation checkpoint')
 if not base.exists() and old and old.is_dir():os.replace(old,base)
 if stage.exists():shutil.rmtree(stage)
 journal.unlink()


def install_bundle(root,offering,files,cache=None,fetcher=fetch,progress=None):
 base=root/relative(offering['directory']);items=[files[n] for n in offering['files']]
 for parent in [root,*base.parents]:
  if parent==root.parent:break
  if parent.is_symlink():raise ValueError('Offering destination cannot be a symlink')
 if base.is_symlink():raise ValueError('Offering destination cannot be a symlink')
 recover_activation(root,offering)
 if all(verified(root/f['path'],f) for f in items):return False
 base.parent.mkdir(parents=True,exist_ok=True)
 stage=Path(tempfile.mkdtemp(prefix='.offering-stage-',dir=base.parent));old=None
 collection=relative(offering['directory']).parts[0]
 journal=root/collection/('.activate-'+offering['id']+'.json')
 try:
  for item in items:
   source=root/item['path'];cached=cache/item['path'] if cache else None
   if progress:progress('Verifying '+Path(item['path']).name,0,item['bytes'],'bytes')
   if verified(source,item):data=source.read_bytes()
   elif cached and verified(cached,item):data=cached.read_bytes()
   else:
    if progress:progress('Waiting for publisher: '+Path(item['path']).name,0,item.get('source_bytes',item['bytes']),'bytes')
    data=fetch(item,progress) if fetcher is fetch else fetcher(item)
   if len(data)!=item['bytes'] or digest(data)!=item['sha256']:raise ValueError('Offering bundle verification failed')
   target=stage/Path(item['path']).relative_to(offering['directory']);target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(data)
  if progress:progress('Activating complete bundle',len(items),len(items),'files')
  if base.exists():
   history=root/collection/'.previous'/offering['id']
   for parent in [history,history.parent]:
    if parent.is_symlink():raise ValueError('Offering history cannot be a symlink')
   history.mkdir(parents=True,exist_ok=True)
   old=Path(tempfile.mkdtemp(prefix='edition-',dir=history));old.rmdir()
  from app.services.manifest import atomic_write
  atomic_write(journal,json.dumps({'directory':offering['directory'],'previous':str(old.relative_to(root)).replace('\\','/') if old else None,'stage':stage.relative_to(root).as_posix()}).encode())
  if old:os.replace(base,old)
  try:os.replace(stage,base)
  except BaseException:
   if old:os.replace(old,base)
   raise
  journal.unlink()
  return True
 finally:
  if stage.exists():shutil.rmtree(stage)


def version_label(offering):
 value=offering.get('display_version',offering['version'])
 return 'Web build '+value[:12] if re.fullmatch('[a-f0-9]{64}',value) else value


def landing(config,root):
 e=html.escape;sections=[];files={f['path']:f for f in config['files']}
 for offer in config['offerings']:
  title=e(offer['title']);description=e(offer['description']);body='<p>'+description+'</p>'
  if offer.get('availability')=='restricted':body+='<p><strong>Not available locally.</strong> '+e(offer['constraint'])+'</p>'
  elif not all((root/name).is_file() and not (root/name).is_symlink() and (root/name).stat().st_size==files[name]['bytes'] for name in offer['files']):
   body+='<p><strong>Not currently available locally.</strong> The complete bundle is missing or needs repair. <a href="/library.html">Manage Library</a></p>'
  else:
   local='/library-files/'+offer['launch_path'];label=offer.get('launch_label','Open locally');body+='<p><a class="button" href="'+e(local,quote=True)+'"'+(' download' if offer['kind']=='installer' else '')+'>'+e(label)+'</a></p><p>Locally available · '+e(version_label(offer))+'</p>'
  if config.get('content_directory')=='software' and offer.get('availability')!='restricted':
   supporting=[name for name in offer['files'] if name!=offer['launch_path'] and (root/name).is_file()]
   if supporting:body+='<details><summary>Supporting files, source &amp; notices</summary><ul>'+''.join('<li><a href="/library-files/'+e(name,quote=True)+'">'+e(Path(name).name)+'</a></li>' for name in supporting)+'</ul></details>'
  body+='<p>'+e(offer.get('instructions',''))+'</p>'
  docs=offer.get('documentation')
  if docs:body+='<p><a href="'+e(docs,quote=True)+'">Local documentation</a></p>'
  if offer.get('external_url'):body+='<details><summary>Optional off-Ark resource — Internet required</summary><p><a rel="noreferrer" href="'+e(offer['external_url'],quote=True)+'">Publisher information ↗</a></p></details>'
  sections.append('<section id="'+e(offer['id'],quote=True)+'"><h2>'+title+'</h2>'+body+'</section>')
 page='<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>DEJ Software | Pharos Data Ark</title><link rel="stylesheet" href="/assets/css/ark-pages.css"></head><body><main class="ark-page"><a href="/">Dashboard</a><h1>DEJ Software</h1><p>Applications and installation packages served by this Data Ark. Local offerings need no Internet connection to launch or download.</p>'+''.join(sections)+'<p><a href="sources.json">Versions, integrity and source provenance</a></p></main></body></html>'
 page=page.replace('<title>DEJ Software |', '<title>'+e(config.get('title','DEJ Software'))+' |').replace('<h1>DEJ Software</h1>','<h1>'+e(config.get('title','DEJ Software'))+'</h1>')
 page=page.replace('<a href="/">Dashboard</a>','<nav aria-label="Software navigation"><a href="/">Dashboard</a><a href="/software.html">Software &amp; Utilities</a></nav>',1)
 from tools.inject_brand_links import application_brand
 return application_brand(page).replace('</body>','<script src="/assets/js/background-sign-link.js"></script></body>')


def install(config,root,cache=None,fetcher=fetch):

 files=validate(config);changed=[]

 for offering in config['offerings']:

  if offering.get('availability')!='restricted' and install_bundle(root,offering,files,cache,fetcher):changed.append(offering['id'])

 from app.services.manifest import atomic_write

 atomic_write(root/config.get('content_directory','communication')/'index.html',landing(config,root).encode())

 atomic_write(root/config.get('content_directory','communication')/'sources.json',(json.dumps(config,indent=2)+'\n').encode())

 return changed





def manifest_assets(config):

 files=validate(config);previous={a['relative_path']:a for a in config.get('assets',[])};assets=[]

 repository=config['repository']['id']

 for offering in config['offerings']:

  if offering.get('availability')=='restricted':continue

  file=files[offering['launch_path']]

  row=dict(previous.get(file['path'],{}))

  row.update(id=offering.get('asset_id',row.get('id','dej-'+offering['id'])),repository_id=repository,category='utilities_binaries',title=offering['title']+' — '+version_label(offering),relative_path=file['path'],service_endpoint='/library-files/'+file['path'],download_url=file['url'],expected_hash=file['sha256'],update_policy='pin_version',version_pin=offering['version'],refresh_interval='1d',source_note='Complete verified offering bundle; maintained and restored through its central software registry, never converted into a reference snapshot.')

  assets.append(row)

 return assets



def maintain(catalogue=None):
 """Reconcile approved complete versions, including newly configured products."""
 from tools.install_communication import CATALOGUE,ROOT,register
 from app.services.manifest import load_manifest,atomic_write
 from tools.content_lock import acquire
 from app.services.collection_changes import safe_record
 import copy,time
 config=json.loads((Path(catalogue) if catalogue else CATALOGUE).read_text(encoding='utf-8'))
 collection=config.get('content_directory','communication')
 if collection not in ('communication','software'):raise ValueError('Invalid software collection')
 if config.get('schema')!=2:return
 manifest=load_manifest(ROOT/'dataark.yaml');root=Path(manifest['system']['base_mount'])
 if not root.is_mount():return
 repository=next((r for r in manifest['repositories'] if r['id']==config['repository']['id']),None)
 if repository is None or not repository.get('enabled',True):return
 registered={a['id']:a for a in manifest['assets']};desired={a['relative_path']:a for a in manifest_assets(config)}
 files=validate(config);changed=[]
 try:installed=json.loads((root/collection/'sources.json').read_text())
 except (OSError,ValueError):installed={}
 if installed.get('schema')!=2:installed={'schema':2,'repository':config['repository'],'offerings':[],'files':[]}
 with offering_activity() as report, Path('/var/lib/dataark/updates/worker.lock').open('a') as lock:
  try:acquire(lock)
  except BlockingIOError:return
  for offering in config['offerings']:
   if offering.get('availability')=='restricted':continue
   asset=registered.get(desired[offering['launch_path']]['id'])
   if asset and asset.get('removed'):continue
   def progress(phase,done,total,unit):report(offering,phase,done,total,unit)
   replaced=install_bundle(root,offering,files,progress=progress)
   one=dict(config,offerings=[offering],files=[files[n] for n in offering['files']])
   metadata=register(one,ROOT/'dataark.yaml',already_locked=True,preserve_removed=True)
   if replaced or metadata:
    changed.append(offering['id'])
    safe_record('installed',collection_id=desired[offering['launch_path']]['id'],title=offering['title']+' — '+version_label(offering),action='bundle_reconciliation')
    marker=Path('/var/lib/dataark/publisher-review/source-settings/pending-profile.json');marker.parent.mkdir(parents=True,exist_ok=True)
    atomic_write(marker,json.dumps({'pending':True,'requested_at':time.time()}).encode())
   # Keep each installed offering's provenance current, even if a later product
   # fails its independent download. Never label an unverified version installed.
   old=next((o for o in installed.get('offerings',[]) if o['id']==offering['id']),{})
   old_files=set(old.get('files',[]));installed.setdefault('offerings',[])
   installed['offerings']=[o for o in installed['offerings'] if o['id']!=offering['id']]+[copy.deepcopy(offering)]
   installed['files']=[f for f in installed.get('files',[]) if f['path'] not in old_files]+[files[n] for n in offering['files']]
   installed.update(schema=2,repository=config['repository'],title=config.get('title','DEJ Software'),content_directory=collection)
   atomic_write(root/collection/'sources.json',(json.dumps(installed,indent=2)+'\n').encode())
   atomic_write(root/collection/'index.html',landing(installed,root).encode())
 return changed


from contextlib import contextmanager
@contextmanager
def offering_activity():
 from app.services.manifest import atomic_write
 import time
 path=Path('/var/lib/dataark/publisher-review/progress/offerings.json');path.parent.mkdir(parents=True,exist_ok=True)
 last=[0];started=time.time()
 def report(offering,phase,done,total,unit):
  now=time.time()
  if done and done<total and now-last[0]<1:return
  last[0]=now
  atomic_write(path,json.dumps({'state':'running','phase':phase,'asset':offering['title'],'asset_id':offering.get('asset_id'),'units_processed':done,'total_units':total,'unit':unit,'percent':round(100*done/total) if total else None,'started_at':started,'observed_at':now}).encode())
 try:yield report
 finally:
  if last[0]:atomic_write(path,json.dumps({'state':'idle','observed_at':time.time()}).encode())
