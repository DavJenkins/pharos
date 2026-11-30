#!/usr/bin/env python3
"""Export a readable content recipe, preview restoration, or restore explicitly.
Never removes content. Appliance/private configuration is a separate backup.
"""
import argparse,hashlib,json,os,shutil,subprocess,sys,tarfile,tempfile,time,ssl
from datetime import datetime,timezone
from pathlib import Path,PurePosixPath
from urllib.parse import urlsplit
import yaml
REPO=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(REPO))
COLLECTIONS={
 'software':('tools/install_software_utilities.py',[],'deploy/reference/software-utilities.json'),
 'communication':('tools/install_communication.py',[],'deploy/reference/communication.json'),
 'curriculum':('tools/install_curriculum.py',['--apply'],'deploy/reference/curriculum-catalogue.json'),
 'forms':('tools/install_forms.py',['--register'],'deploy/reference/forms-catalogue.json'),
 'family':('tools/install_family_resources.py',['--register'],'deploy/reference/family-catalogue.json'),
 'jurisdictions':('tools/install_jurisdictions.py',['--acquire'],'deploy/reference/jurisdictions.json'),
 'resilience':('tools/install_resilience.py',['--register'],'deploy/reference/resilience-catalogue.json'),
 'callsigns':('tools/install_callsigns.py',[],'deploy/reference/callsign-sources.json'),
 'radio-study':('tools/install_radio_study.py',[],'deploy/reference/radio-pools.json')}
REFERENCE_FILES=['software-utilities.json','source-tls.json','browser-capture-policy.json','ma-building-introduction.json','communication.json','capture-sources.json','edition-discovery.json','reference-checks.json','jurisdictions.json','family-catalogue.json','forms-catalogue.json','resilience-catalogue.json','resilience-settings.json','us-code-release.json','callsign-sources.json','radio-pools.json','osm-massachusetts.json','osm-usa.json','osm-usa.geojson','osm-caribbean.json','vehicle-manuals.json','honda-intermediate.pem','alaska-intermediate.pem','holiday-themes.json','curriculum-settings.json','curriculum-catalogue.json']
PUBLIC_KEYS=['system','geography','maps','categories','scenarios','repositories','assets','resource_sections','dashboard','personalization','community']
def read(path):
 value=yaml.load(Path(path).read_text(), Loader=getattr(yaml,'CSafeLoader',yaml.SafeLoader))
 if isinstance(value,dict) and value.get('format')=='dataark-project-v1':
  from app.services.configuration_project import load
  return load(path)
 return value
def write(path,data):
 path.parent.mkdir(parents=True,exist_ok=True);p=path.with_suffix(path.suffix+'.part');p.write_text(data);p.chmod(0o644);p.replace(path)
def digest(path):
 h=hashlib.sha256()
 with path.open('rb') as f:
  for b in iter(lambda:f.read(8*1024**2),b''):h.update(b)
 return h.hexdigest()
def inside(root,relative):
 p=PurePosixPath(relative)
 if p.is_absolute() or not p.parts or any(x in ('..','') for x in p.parts) or '\\' in relative:raise ValueError('Unsafe relative content path: '+relative)
 target=root.joinpath(*p.parts)
 if not target.resolve().is_relative_to(root.resolve()):raise ValueError('Content path escapes root')
 return target
# Conservative, portable recipe estimates include auxiliary source ZIPs/databases.
RECIPE_PATHS={
 'portable-reader':['kiwix-viewer'], 'osm':['maps/osm/massachusetts.pmtiles'],
 'osm-caribbean':['maps/osm/caribbean.pmtiles'], 'forms':['forms'],
 'family':['family-resources'], 'resilience':['resilience','civic-reference'],
 'jurisdictions':['civic-reference/jurisdictions'], 'callsigns':['civic-reference'],
 'radio-study':['radio-study'], 'curriculum':['curriculum'], 'communication':['communication'], 'software':['software']}
def bound_recipes(recipes, root):
 for item in recipes:
  if item['id']=='indexes':
   item.update(installed_bytes=0,temporary_bytes=0,update_headroom_bytes=0);continue
  paths=[inside(root,p) for p in RECIPE_PATHS.get(item['id'],[])]
  if not paths or any(not p.exists() or p.is_symlink() for p in paths):continue
  files={p for base in paths for p in ([base] if base.is_file() else base.rglob('*')) if p.is_file() and not p.is_symlink()}
  size=sum(p.stat().st_size for p in files)
  if not size:continue
  # 25% growth allowance and two complete footprints for downloads/extraction.
  size=(size*5+3)//4
  item.update(installed_bytes=size,temporary_bytes=2*size,update_headroom_bytes=max(16*1024**2,size//5),estimate_basis='Observed source collection including auxiliary files, plus 25% growth; review on a new publisher edition')
 return recipes

def apply_public_profile(c,folder,variant_preferences=None):
 public=read(inside(folder,c['manifest']));live=read(REPO/'dataark.yaml') if (REPO/'dataark.yaml').exists() else public
 for key in PUBLIC_KEYS:
  if key=='system':continue
  if key in public:live[key]=public[key]
  else:live.pop(key,None)
 from app.services.collection_variants import recovery_archives
 excluded=recovery_archives(c,{'variant_preferences':variant_preferences or {}})
 for asset in live.get('assets',[]):
  if asset['id'] in excluded:asset.update(removed=True,update_policy='manual',refresh_interval='never')
 for group in c.get('variant_groups',[]):
  chosen=next((v for v in group['variants'] if v['asset_id'] not in excluded),None)
  repo=next((r for r in live['repositories'] if r['id']==group['id']),None)
  if chosen and repo:repo['preferred_variant']=chosen['id']
 write(REPO/'dataark.yaml',yaml.safe_dump(live,sort_keys=False,allow_unicode=True))

def profile_ownership(folder):
 """Root exports must not strand generated files outside their owner's control."""
 folder=Path(folder)
 if folder.is_symlink():raise ValueError('Generated profile directory cannot be a symlink')
 if getattr(os,'geteuid',lambda:1)()!=0:return
 owner=folder.stat()
 paths=list(folder.rglob('*'))
 if any(p.is_symlink() for p in paths):raise ValueError('Generated profile cannot contain symlinks')
 for path in paths:
  current=path.stat()
  if (current.st_uid,current.st_gid)!=(owner.st_uid,owner.st_gid):os.chown(path,owner.st_uid,owner.st_gid)

def export(folder):
 folder=Path(folder);folder.mkdir(parents=True,exist_ok=True)
 profile_ownership(folder)
 try:return _export(folder)
 finally:profile_ownership(folder)

def _export(folder):
 manifest=read(REPO/'dataark.yaml');root=Path(manifest['system']['base_mount'])
 if not root.is_mount():raise ValueError('Content SSD is not mounted; existing selections were not changed.')
 if not any(inside(root,a['relative_path']).is_file() for a in manifest['assets']):raise ValueError('The content drive is empty. Keep the saved profile and use restore; do not replace selections with an empty inventory.')
 folder.mkdir(parents=True,exist_ok=True)
 public={k:manifest[k] for k in PUBLIC_KEYS if k in manifest};write(folder/'public-manifest.yaml',yaml.safe_dump(public,sort_keys=False,allow_unicode=True))
 files=[];coverage=[];archives=[];installed=[]
 try:pending={i['id']:i for i in json.loads(Path('/var/lib/dataark/updates/pending-plan.json').read_text()).get('archives',[])}
 except (OSError,ValueError,KeyError):pending={}
 repositories={r['id']:r for r in manifest['repositories']}
 for a in manifest['assets']:
  p=inside(root,a['relative_path']);present=p.is_file()
  if present:installed.append(a['id'])
  lock={'id':a['id'],'title':a.get('title',a['id']),'path':a['relative_path'],'selected':present,'bytes':p.stat().st_size if present else None,'sha256':a.get('expected_hash'),'source':a.get('download_url') or a.get('online_url'),'repository':a.get('repository_id')}
  coverage.append(lock)
  if a['relative_path'].endswith('.zim'):
   plan=pending.get(a['id'],{})
   size=lock['bytes'] or (plan.get('bytes') if plan.get('filename')==a['relative_path'] and plan.get('sha256')==a.get('expected_hash') else None)
   archives.append({'id':a['id'],'title':lock['title'],'enabled':not a.get('removed',False) and repositories[a['repository_id']].get('enabled',True),'path':a['relative_path'],'url':a.get('download_url'),'bytes':size,'sha256':lock['sha256']})
  elif present and ((a.get('repository_id') in ('preparedness','vehicle-manuals','curriculum') and a.get('download_url')) or a['relative_path'].startswith('reference-manuals/')):
   record={'id':a['id'],'title':a.get('title',a['id']),'path':a['relative_path'],'bytes':lock['bytes'],'sha256':lock['sha256']}
   if a.get('download_url'):record['url']=a['download_url']
   else:record['local_only']=True
   files.append(record)
 state_path=root/'maps/status.json';state=json.loads(state_path.read_text()) if state_path.is_file() else {'files':{},'items':[]}
 mapfiles=[]
 for item in state.get('items',[]):
  meta=state.get('files',{}).get(item['id'],{});p=inside(root,'maps/'+item['path'])
  if p.is_file():mapfiles.append({'id':item['id'],'path':'maps/'+item['path'],'url':item['url'],'bytes':p.stat().st_size,'sha256':meta.get('sha256')})
 snapshots=[]
 for relative in ['software/sources.json','communication/sources.json','maps/status.json','preparedness/sources.json','vehicles/sources.json','forms/sources.json','family-resources/sources.json','resilience/sources.json','civic-reference/sources.json','civic-reference/jurisdictions/sources.json','civic-reference/us-code-source.json','civic-reference/callsigns-source.json','radio-study/source.json','curriculum/sources.json','curriculum/coverage.json']:
  p=inside(root,relative)
  if p.is_file():
   name='snapshots/'+relative;write(folder/name,p.read_text());snapshots.append(name)
 owned={a['relative_path'] for a in manifest['assets']}
 # Report large unregistered root archives, rather than silently treating stale copies as selected.
 unmanaged=[{'path':p.name,'bytes':p.stat().st_size,'note':'Not registered; preserve separately or add an explicit source recipe.'} for p in root.glob('*.zim') if p.name not in owned]
 recipe={'schema':1,'name':'Data Ark content selection','exported_at':datetime.now(timezone.utc).isoformat(),'source_repository':'https://github.com/DavJenkins/pharos','source_commit':subprocess.check_output(['git','-c','safe.directory='+str(REPO),'-C',str(REPO),'rev-parse','HEAD'],text=True).strip(),'content_root':str(root),'manifest':'public-manifest.yaml','reserve_gib':10,'download_rate_kib':0,'notes':['This file and referenced catalogues describe public content, not passwords, networking or private backups.','enabled=false preserves an uninstalled choice without downloading it.','Pinned archives require the recorded hash. Rolling publisher datasets and regenerated HTML may differ from the export.','No content is deleted by restoration. Source availability and network access are required unless files are supplied separately.'],'archives':archives,'direct_files':files,'map_files':mapfiles,'recipes':[{'id':'portable-reader','enabled':True,'url':next(a['download_url'] for a in manifest['assets'] if a['id']=='kiwix-windows-reader'),'target':'kiwix-viewer','files':[{'path':str(p.relative_to(root/'kiwix-viewer')),'bytes':p.stat().st_size} for p in sorted((root/'kiwix-viewer').rglob('*')) if p.is_file()],'note':'Keep the entire extracted Windows reader folder.'},{'id':'osm','enabled':True,'configuration':'deploy/reference/osm-massachusetts.json'},{'id':'osm-caribbean','enabled':True,'configuration':'deploy/reference/osm-caribbean.json'},{'id':'forms','enabled':True,'catalogue':COLLECTIONS['forms'][2]},{'id':'family','enabled':True,'catalogue':COLLECTIONS['family'][2],'requires':['forms']},{'id':'resilience','enabled':True,'catalogue':COLLECTIONS['resilience'][2],'settings':'deploy/reference/resilience-settings.json','us_code_release':'deploy/reference/us-code-release.json'},{'id':'jurisdictions','enabled':True,'catalogue':COLLECTIONS['jurisdictions'][2],'requires':['resilience']},{'id':'callsigns','enabled':True,'configuration':COLLECTIONS['callsigns'][2],'note':'FCC complete ZIP is a rolling source. Preserved source ZIP restores the old snapshot; otherwise a new snapshot is imported.'},{'id':'radio-study','enabled':True,'configuration':COLLECTIONS['radio-study'][2]},{'id':'curriculum','enabled':True,'catalogue':COLLECTIONS['curriculum'][2],'note':'Original curriculum PDFs and explicit coverage; licenses retained.'},{'id':'software','enabled':repositories.get('software-utilities',{}).get('enabled',False),'catalogue':COLLECTIONS['software'][2]},{'id':'communication','enabled':True,'catalogue':COLLECTIONS['communication'][2]},{'id':'indexes','enabled':True}],'snapshots':snapshots,'unmanaged_archives':unmanaged}
 from app.services.collection_variants import groups
 recipe['variant_groups']=groups(manifest)
 bound_recipes(recipe['recipes'],root)
 write(folder/'content.yaml','# Public content recipe. Edit enabled flags and source catalogues; keep this folder with the source repository.\n'+yaml.safe_dump(recipe,sort_keys=False,allow_unicode=True));write(folder/'content-lock.json',json.dumps({'assets':coverage,'unmanaged_archives':unmanaged},indent=2)+'\n')
 if folder.resolve()==(REPO/'config/content').resolve():mirror(recipe,folder,root/'DATA-ARK-CONFIG')
 print('Exported',len(coverage),'registered asset records,',len(mapfiles),'installed map files; excluded private bugout/system-volume data.')
 if unmanaged:print('Unregistered archives need a separate decision:',', '.join(x['path'] for x in unmanaged))
 return recipe
def portable_files(c,folder):
 from tools.content_types import portable_sources
 yield from portable_sources()
 # Modular recovery snapshot derives from the saved desired profile, never SSD inventory.
 from app.services import configuration_project as project
 manifest=read(inside(folder,c['manifest']))
 if isinstance(manifest,dict) and all(key in manifest for key in ('system','repositories','assets')):
  # This is a derived export, not the editable project. Never reuse a stale
  # generated tree or relax the manual-edit protection on real projects.
  with tempfile.TemporaryDirectory(prefix='.project-snapshot-',dir=folder) as temporary:
   snapshot=Path(temporary);parts=project.write(snapshot,project.public(manifest))
   for name in parts:yield project.inside(snapshot,name),'config/library/'+name
   yield snapshot/'.layout.json','config/library/.layout.json'
  original=inside(folder,c['manifest'])
  if original.name=='ark.yaml':
   prefix=Path(c['manifest']).parent.as_posix()
   for name in project.disk_files(original.parent):
    if name!='ark.yaml':yield project.inside(original.parent,name),'config/content/'+prefix+'/'+name
 for name in ['content.yaml','content-lock.json',c['manifest']]+c.get('snapshots',[]):
  path=inside(folder,name)
  if path.is_file():yield path,'config/content/'+name
 policy=REPO/'config/recovery-presets.json'
 if policy.is_file():yield policy,'config/recovery-presets.json'
 for name in REFERENCE_FILES:
  path=REPO/'deploy/reference'/name
  if path.is_file():yield path,'deploy/reference/'+name

def sync_reference_recipe(profile,manifest,root):
 """Keep explicitly registered reference files in the desired recovery recipe."""
 profile=Path(profile)
 if not profile.is_file():return
 recipe=read(profile);files={item['id']:item for item in recipe.get('direct_files',[])};changed=False
 for asset in manifest.get('assets',[]):
  if not asset.get('relative_path','').startswith('reference-manuals/') or asset.get('removed'):continue
  path=inside(root,asset['relative_path'])
  if not path.is_file():continue
  record={**files.get(asset['id'],{}),'id':asset['id'],'title':asset['title'],'path':asset['relative_path'],'bytes':path.stat().st_size,'sha256':asset['expected_hash']}
  if asset.get('download_url'):record.update(url=asset['download_url']);record.pop('local_only',None)
  else:record.pop('url',None);record['local_only']=True
  if files.get(asset['id'])!=record:files[asset['id']]=record;changed=True
 if changed:
  recipe['direct_files']=list(files.values());validate(recipe);write(profile,yaml.safe_dump(recipe,sort_keys=False,allow_unicode=True))


def mirror(c,folder,target):
 for path,name in portable_files(c,folder):
  out=inside(target,name);out.parent.mkdir(parents=True,exist_ok=True);part=out.with_suffix(out.suffix+'.part');shutil.copyfile(path,part);part.replace(out)
 write(target/'README.txt','Data Ark content configuration mirror\nAuthoritative copy: /opt/dataark/config/content on the Pi system drive.\nThis public mirror travels with the content drive. YAML/JSON files describe selections and source editions, not passwords or library payloads.\nKeep with the source repository: https://github.com/DavJenkins/pharos\nGuide: http://dataark/docs/20-Administration/ContentRestoration.html\nUse the system-drive profile to rebuild a replacement content drive. Do not export an empty inventory over it.\n')
 write(target/'index.html','<!doctype html><html><meta charset="utf-8"><title>Data Ark content configuration</title><h1>Data Ark content configuration</h1><p>Portable public mirror. The authoritative copy is /opt/dataark/config/content on the Pi system drive.</p><ul><li><a href="config/content/content.yaml">Content choices and restore recipes (YAML)</a></li><li><a href="config/content/public-manifest.yaml">Public library manifest (YAML)</a></li><li><a href="config/content/content-lock.json">Observed versions and hashes (JSON)</a></li></ul><a href="/docs/20-Administration/ContentRestoration.html">Restore and shipping guide</a></html>')
 print('Mirrored public configuration to',target)

def validate(c):
 if c.get('schema')!=1:raise ValueError('Unsupported content profile schema')
 ids=set()
 for item in c.get('archives',[])+c.get('direct_files',[])+c.get('map_files',[]):
  inside(Path('/tmp/profile-validation'),item['path'])
  u=urlsplit(item.get('url') or '')
  if type(item.get('local_only',False)) is not bool:raise ValueError('local_only must be true or false')
  if item.get('local_only'):
   if item.get('url') or type(item.get('bytes')) is not int or item['bytes']<0 or not item.get('sha256'):raise ValueError('Local-only references require bytes/hash and no download URL')
  elif u.scheme!='https' or not u.hostname or u.username or u.password:raise ValueError('Expected public HTTPS source for '+item['id'])
  if item['id'] in ids:raise ValueError('Duplicate content id');
  ids.add(item['id'])
  if item.get('sha256') and (len(item['sha256'])!=64 or any(x not in '0123456789abcdef' for x in item['sha256'])):raise ValueError('Bad checksum')
 for r in c.get('recipes',[]):
  from tools.content_types import read_registry
  if r.get('type',r['id']) not in read_registry()['types']:raise ValueError('Unknown recipe type '+r.get('type',r['id']))
 if type(c.get('reserve_gib')) not in (int,float) or c['reserve_gib']<1:raise ValueError('Reserve must be at least 1 GiB')
 if type(c.get('download_rate_kib',0)) is not int or c.get('download_rate_kib',0)<0:raise ValueError('Bad download rate')
def selected(c,only):
 only=list(only)
 known={'archives','direct_files','map_files'}|{i['id'] for key in ['archives','direct_files','map_files','recipes'] for i in c.get(key,[])}
 if set(only)-known:raise ValueError('Unknown selection: '+', '.join(sorted(set(only)-known)))
 for i in c.get('recipes',[]):
  if i['id'] in only:
   for dependency in i.get('requires',[]):
    if dependency not in only:only.append(dependency)
 from app.services.collection_variants import recovery_archives
 excluded=recovery_archives(c,{})
 jobs=[]
 for group in ['archives','direct_files','map_files']:
  for i in c.get(group,[]):
   if i.get('enabled',True) and not (group=='archives' and i['id'] in excluded) and (not only or group in only or i['id'] in only):jobs.append((group,i))
 for i in c.get('recipes',[]):
  if i.get('enabled',True) and (not only or i['id'] in only):jobs.append(('recipe',i))
 return jobs
def staging_path(root,relative):
 directory=root/'.dataark-restoration'
 if directory.is_symlink():raise ValueError('Restore staging directory cannot be a symlink')
 directory.mkdir(mode=0o700,exist_ok=True);directory.chmod(0o700)
 path=directory/(hashlib.sha256(relative.encode()).hexdigest()+'.part')
 if path.is_symlink():raise ValueError('Restore staging file cannot be a symlink')
 return path

def download(item,root,c,verify_existing=False,progress=None):
 target=inside(root,item['path']);target.parent.mkdir(parents=True,exist_ok=True)
 if progress:progress('checking_existing')
 if target.is_file() and (not item.get('bytes') or target.stat().st_size==item['bytes']):
  if not verify_existing or not item.get('sha256') or digest(target)==item['sha256']:return 'present (size checked'+('; checksum checked' if verify_existing and item.get('sha256') else '')+')'
 if item.get('local_only'):raise ValueError('This reference was supplied locally. Restore its file from a reference backup or another content-drive copy: '+item['id'])
 size=item.get('bytes') or 2*1024**3
 if shutil.disk_usage(root).free-size<c['reserve_gib']*1024**3:raise RuntimeError('Insufficient free space above reserve')
 part=staging_path(root,item['path'])
 ready=part.is_file() and bool(item.get('sha256')) and (not item.get('bytes') or part.stat().st_size==item['bytes']) and digest(part)==item['sha256']
 if part.is_file() and item.get('bytes') and part.stat().st_size>=item['bytes'] and not ready:
  part.rename(part.with_name(part.name+'.rejected-'+str(time.time_ns())))
 args=['curl','--fail','--location','--proto','=https','--proto-redir','=https','--speed-time','120','--speed-limit','1024','--retry','2','--connect-timeout','30','--max-filesize',str(size),'--continue-at','-','--output',str(part)]
 if c.get('download_rate_kib'):args+=['--limit-rate',str(c['download_rate_kib'])+'K']
 from tools.source_tls import extra_ca
 with tempfile.TemporaryDirectory(prefix='dataark-download-ca-') as temporary:
  certificate=extra_ca(item['url'],REPO)
  if certificate:
   roots=Path(ssl.get_default_verify_paths().cafile);bundle=Path(temporary)/'ca.pem'
   bundle.write_bytes(roots.read_bytes()+b'\n'+certificate.read_bytes())
   args+=['--cacert',str(bundle)]
  if not ready:
   if progress:progress('downloading')
   subprocess.run(args+[item['url']],check=True)
 if progress:progress('verifying')
 if item.get('bytes') and part.stat().st_size!=item['bytes']:raise ValueError('Downloaded size mismatch; staged file retained')
 if item.get('sha256') and digest(part)!=item['sha256']:raise ValueError('Downloaded checksum mismatch; original file retained')
 if target.suffix=='.zim':
  with part.open('rb') as f:
   if f.read(4)!=b'ZIM\x04':raise ValueError('Not a ZIM archive')
 if progress:progress('publishing')
 part.chmod(0o644);part.replace(target);return 'restored'
def recipe(item,c,root,folder,progress=None):
 from tools.content_types import Context, dispatch
 context=Context(root,c,folder)
 if progress:context.progress=progress
 return dispatch(item.get('type',item['id']), 'restore', item, context)

def _legacy_recipe(item,c,root,folder):
 name=item['id']
 if name in COLLECTIONS:
  repositories={'software':['software-utilities'],'communication':['communication-accessibility'],'curriculum':['curriculum'],'jurisdictions':['civic-reference'],'forms':['forms-templates'],'family':['family-resources','food-preservation','sanitation','drinking-water','shelter-winter','first-aid-care','growing-food','repairs','navigation-field','emergency-comms','animals-emergency','disaster-recovery','disability-preparedness'],'resilience':['resilience','civic-reference'],'callsigns':['civic-reference'],'radio-study':['radio-study']}
  manifest=read(REPO/'dataark.yaml');assets=[a for a in manifest.get('assets',[]) if a.get('repository_id') in repositories[name]]
  if name=='resilience':assets=[a for a in assets if not a['id'].startswith(('callbook-','jurisdiction-'))]
  if name=='jurisdictions':assets=[a for a in assets if a['id'].startswith('jurisdiction-')]
  if name=='callsigns':assets=[a for a in assets if a['id'].startswith('callbook-')]
  indexes={'software':['software/index.html','software/sources.json'],'communication':['communication/index.html','communication/sources.json'],'curriculum':['curriculum/index.html','curriculum/sources.json','curriculum/coverage.json'],'jurisdictions':['civic-reference/jurisdictions/index.html','civic-reference/jurisdictions/sources.json'],'forms':['forms/index.html','forms/sources.json','forms/cc-by-4.0.txt'],'family':['family-resources/index.html','family-resources/sources.json'],'resilience':['resilience/index.html','civic-reference/index.html'],'callsigns':['civic-reference/callsigns-source.json'],'radio-study':['radio-study/source.json']}
  complete=bool(assets) and all(inside(root,a['relative_path']).is_file() for a in assets) and all(inside(root,p).is_file() for p in indexes[name])
  if complete and name in ('communication','software'):
   metadata=json.loads((root/name/'sources.json').read_text());complete=all(inside(root,f['path']).is_file() and inside(root,f['path']).stat().st_size==f['bytes'] and digest(inside(root,f['path']))==f['sha256'] for f in metadata['files'])
  if complete and name=='radio-study':
   metadata=json.loads((root/'radio-study/source.json').read_text());complete=all(inside(root/'radio-study',f['path']).is_file() for f in metadata['files'])
  if complete:print('Existing complete collection reused:',name,flush=True);return

  script,args,_=COLLECTIONS[name]
  if name=='resilience':
   meta=REPO/'deploy/reference/us-code-release.json';m=json.loads(meta.read_text());target=root/'civic-reference/us-code-source.zip'
   if not target.exists():download({'id':'usc-source','path':'civic-reference/us-code-source.zip','url':m['url'],'sha256':m['sha256']},root,c);write(root/'civic-reference/us-code-source.json',json.dumps(m,indent=2)+'\n')
  from tools.content_lock import inherited_descriptor
  descriptor=inherited_descriptor()
  subprocess.run(['/usr/bin/python3',str(REPO/script)]+args,check=True,pass_fds=() if descriptor is None else (descriptor,));return
 if name=='portable-reader':
  target=inside(root,item['target'])
  expected=item.get('files',[])
  if expected and all(inside(target,f['path']).is_file() and inside(target,f['path']).stat().st_size==f['bytes'] for f in expected):return
  download({'id':name,'path':'.restore-cache/kiwix-windows.zip','url':item['url']},root,c)
  import zipfile
  with zipfile.ZipFile(root/'.restore-cache/kiwix-windows.zip') as z:
   if sum(x.file_size for x in z.infolist())>2*1024**3:raise ValueError('Reader ZIP too large')
   candidates=[x.filename for x in z.infolist() if x.filename.endswith('kiwix-desktop.exe')]
   if len(candidates)!=1:raise ValueError('Reader executable not uniquely found')
   prefix=str(PurePosixPath(candidates[0]).parent);prefix='' if prefix=='.' else prefix+'/'
   for member in z.infolist():
    if member.is_dir() or not member.filename.startswith(prefix):continue
    if (member.external_attr>>16)&0o170000==0o120000:raise ValueError('ZIP symlink rejected')
    out=inside(target,member.filename[len(prefix):]);out.parent.mkdir(parents=True,exist_ok=True);tmp=out.with_suffix(out.suffix+'.restore-part')
    with z.open(member) as src,tmp.open('wb') as dst:shutil.copyfileobj(src,dst)
    tmp.replace(out)
  return
 if name in ('osm','osm-caribbean'):
  m=json.loads((REPO/item['configuration']).read_text());target=inside(root,m.get('path','maps/osm/massachusetts.pmtiles'))
  if target.is_file():return
  if not shutil.which('pmtiles'):raise RuntimeError('Install the documented pmtiles CLI first')
  target.parent.mkdir(parents=True,exist_ok=True);part=target.with_suffix('.restore-part')
  region='--region='+str(inside(REPO,m['region'])) if m.get('region') else '--bbox='+','.join(map(str,m['bbox']))
  subprocess.run(['pmtiles','extract',m['source'],str(part),region,'--maxzoom='+str(m['maxzoom']),'--download-threads=2'],check=True)
  subprocess.run(['pmtiles','verify',str(part)],check=True)
  if m.get('sha256') and digest(part)!=m['sha256']:raise ValueError('Map checksum mismatch; review extractor/source edition before accepting')
  part.replace(target);return
 if name=='indexes':
  sys.path.insert(0,str(REPO))
  statefile=folder/'snapshots/maps/status.json'
  if statefile.is_file():
   from tools.map_worker import publish as publish_maps
   state=json.loads(statefile.read_text());publish_maps(root/'maps',state['items'],state,'Configured Massachusetts reference maps');write(root/'maps/status.json',json.dumps(state,indent=2)+'\n')
  prep=folder/'snapshots/preparedness/sources.json'
  if prep.is_file():
   import html
   rows=json.loads(prep.read_text());links=''.join('<li><a href="'+html.escape(r['filename'],quote=True)+'">'+html.escape(r['title'])+'</a> — '+html.escape(r.get('edition',''))+'</li>' for r in rows if r.get('status')=='installed' and (root/'preparedness'/r['filename']).is_file());write(root/'preparedness/index.html','<!doctype html><html><meta charset="utf-8"><title>Preparedness</title><a href="/">Library</a><h1>Emergency preparedness and CERT</h1><ul>'+links+'</ul><a href="sources.json">Source dates and coverage</a></html>');write(root/'preparedness/sources.json',prep.read_text())
  from tools.publish_content import publish
  publish(root)
  subprocess.run(['bash',str(REPO/'deploy/deploy-web.sh')],check=True)
  if any(x.get('enabled') for x in c.get('archives',[])) and shutil.which('docker'):
   subprocess.run(['docker','restart','kiwix-serve'],check=True)
def main():
 p=argparse.ArgumentParser(description=__doc__);sub=p.add_subparsers(dest='action',required=True)
 e=sub.add_parser('export');e.add_argument('--output',type=Path,default=REPO/'config/content')
 for action in ['plan','restore','mirror']:
  a=sub.add_parser(action);a.add_argument('--profile',type=Path,default=REPO/'config/content/content.yaml');a.add_argument('--only',action='append',default=[])
  if action=='restore':a.add_argument('--apply',action='store_true');a.add_argument('--verify-existing',action='store_true')
 b=sub.add_parser('bundle');b.add_argument('--profile',type=Path,default=REPO/'config/content/content.yaml');b.add_argument('--output',type=Path,required=True)
 a=p.parse_args()
 if a.action=='export':export(a.output);return
 c=read(a.profile);validate(c);folder=a.profile.parent
 if a.action=='bundle':
  a.output.parent.mkdir(parents=True,exist_ok=True)
  with tarfile.open(a.output,'w:gz') as t:

   for path,name in portable_files(c,folder):t.add(path,arcname=name,recursive=False)
  print('Content configuration bundle:',a.output,'— keep with the matching source repository. No library payloads or private settings included.');return
 if a.action=='mirror':
  root=Path(c['content_root'])
  if not root.is_mount():raise SystemExit('Content SSD must be mounted')
  mirror(c,folder,root/'DATA-ARK-CONFIG');return
 jobs=selected(c,a.only);root=Path(c['content_root']);print('Content root:',root,'\nNo removal operations are defined.')
 for kind,i in jobs:print(kind+': '+i['id']+(' -> '+i.get('path','') if kind!='recipe' else ''))
 if a.action=='plan' or not a.apply:print('Preview only. Use restore --apply to download/regenerate.');return
 raise SystemExit('Optional restoration now requires an approved preset plan. Use tools/recovery_queue.py plan, create --accept-plan PLAN_ID, then run. See docs/20-Administration/RecoveryQueue.md.')
if __name__=='__main__':main()
