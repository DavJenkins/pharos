#!/usr/bin/env python3
"""Fixed SSH entry point for explicitly selected public PDFs; never imports private forms."""
import base64, contextlib, fcntl, hashlib, io, json, re, subprocess, sys, tempfile, urllib.request, urllib.error, shutil, concurrent.futures
from datetime import datetime,timezone
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
MAX=30*1024*1024
STATE=Path('/var/lib/dataark/browser-capture')
PUBLIC_STATUS=Path('/mnt/storage/browser-capture-status.json')
MOUNT=Path('/mnt/storage')
IDENTITY={
 'cdc-wrigley-en':['coping','disaster'], 'cdc-wrigley-es':['desastre','emocionales'],
 'cdc-backpack':['contact','emergency'], 'cdc-pet-kit':['pet','emergency'],
 'cdc-family-plan':['family','communication'], 'cook-good-cheap':['good','cheap'],
 'ma-form1-2025':['2025','massachusetts','form1'],
 'ma-form1-instructions-2025':['2025','massachusetts','instructions','resident'],
 'ss5':['ss5','socialsecurity'], 'usfs-before-you-go':['before','go'],
 'usfs-outdoor-safety':['outdoor','safety'], 'ma-electrical':['527','1200'],
 'ma-fire':['527','100'], 'ma-building-preamble':['780','preamble'],
 'ma-building-toc':['10th edition','table of contents','massachusetts residential code','scope and administration'], 'colorado-microhydro':['colorado','hydropower'],
 'recovery-workers':['workers','disaster','cleanup','OSHA'],
 'colorado':['Colorado','constitutional','convention','1907']}

def validate_pdf(data,identifier):
 if identifier not in IDENTITY:raise ValueError('Item is not approved for browser capture.')
 if not data.startswith(b'%PDF-') or len(data)>MAX:raise ValueError('Expected a PDF no larger than 30 MiB.')
 with tempfile.NamedTemporaryFile(suffix='.pdf') as f:
  f.write(data);f.flush()
  info=subprocess.check_output(['pdfinfo',f.name],text=True,stderr=subprocess.STDOUT,timeout=30)
  # SS-5 is publicly readable without a password but carries publisher
  # print/copy permissions. Keep the original bytes and restrictions intact.
  encrypted=re.search(r'^Encrypted:\s+yes',info,re.M)
  public_ss5=identifier=='ss5' and re.search(r'^Encrypted:\s+yes \(print:yes\b',info,re.M)
  if encrypted and not public_ss5:raise ValueError('This encrypted PDF is not supported. No file was installed.')
  pages=int(re.search(r'^Pages:\s+(\d+)',info,re.M)[1])
  if not 1<=pages<=2000:raise ValueError('Unexpected page count.')
  text=subprocess.check_output(['pdftotext','-f','1','-l','3',f.name,'-'],text=True,stderr=subprocess.DEVNULL,timeout=30)
  flat=re.sub('[^a-z0-9]','',text.lower())
  if any(re.sub('[^a-z0-9]','',word) not in flat for word in IDENTITY[identifier]):
   raise ValueError('Document identity/year did not match the selected reference. Nothing installed; review the PDF.')
  if re.search(r'DRAFT AS OF|DRAFT - NOT FOR FILING',text,re.I):raise ValueError('Draft forms are not accepted.')
 return pages

def target(identifier):
 if identifier=='colorado':
  path=MOUNT/'civic-reference/jurisdictions/sources.json';records=json.loads(path.read_text())
  old=next((r for r in records if r.get('id')=='colorado' and r.get('format')=='pdf'),None)
  source=json.loads((ROOT/'deploy/reference/capture-sources.json').read_text())['sources']['colorado']
  if not old or old.get('source_url')!=source['current_download_url']:raise ValueError('Colorado capture source changed; review its registration first.')
  item={**old,'url':source['current_download_url'],'title':'Colorado — historical constitutional convention proceedings (1907)','edition':'Historical proceedings published in 1907; not a current consolidated constitution.'}
  return 'jurisdictions','civic-reference/jurisdictions',item,path,records
 specs=[('family','family-resources'),('forms','forms'),('resilience',None)]
 for catalogue,folder in specs:
  for item in json.loads((ROOT/('deploy/reference/'+catalogue+'-catalogue.json')).read_text()):
   if item['id']==identifier:
    collection=folder or item['collection'];records_path=Path('/mnt/storage')/collection/'sources.json'
    records=json.loads(records_path.read_text());old=next((x for x in records if x.get('id')==identifier),None)
    if old is None:raise ValueError('Reference has no recorded inventory entry.')
    if item.get('format','pdf')!='pdf' or identifier not in IDENTITY:raise ValueError('Only approved PDF targets are supported.')
    return catalogue,collection,item,records_path,records
 raise ValueError('Unknown reference ID.')

def now():return datetime.now(timezone.utc).isoformat()

def save_status(identifier,value):
 from tools.install_family_resources import atomic
 STATE.mkdir(parents=True,exist_ok=True);STATE.chmod(0o700)
 p=STATE/'update-checks.json';data=json.loads(p.read_text()) if p.exists() else {}
 data[identifier]=value;encoded=(json.dumps(data,ensure_ascii=False,indent=2)+'\n').encode()
 atomic(p,encoded);p.chmod(0o600);atomic(PUBLIC_STATUS,encoded)

def compare_download(data,old,identifier):
 validate_pdf(data,identifier)
 digest=hashlib.sha256(data).hexdigest()
 return {'state':'current' if digest==old['sha256'] else 'changed','candidate_sha256':digest,
         'installed_sha256':old['sha256'],'checked_at':now(),
         'message':'Publisher file matches installed copy.' if digest==old['sha256'] else 'Publisher PDF has changed. Review and capture the replacement; changed bytes do not prove a newer edition.'}

def inspect_source(identifier):
 _,_,item,_,records=target(identifier);old=next(x for x in records if x.get('id')==identifier)
 if old['status']!='installed':return None
 try:
  with urllib.request.urlopen(urllib.request.Request(item['url'],headers={'User-Agent':'Mozilla/5.0 (Data Ark reference update check)'}),timeout=35) as response:
   data=response.read(MAX+1)
  result=compare_download(data,old,identifier)
 except Exception as e:
  verified=old.get('acquisition',{}).get('verified_at',old.get('checked_at')) if old.get('acquisition') else None
  policy=json.loads((ROOT/'deploy/reference/browser-capture-policy.json').read_text())
  days=policy.get('review_intervals_days',{}).get(identifier,policy['manual_review_after_days'])
  from app.services.browser_reviews import review
  scheduled=review(old,{},days)
  result={'state':'blocked' if isinstance(e,urllib.error.HTTPError) and e.code==403 else 'unknown',
          'installed_sha256':old['sha256'],'checked_at':now(),
          'browser_verified_at':verified,**scheduled,
          'message':('Automated check could not verify the publisher file. Installed copy remains available; browser review is due. ' if scheduled['review_due'] else 'Automated publisher check was blocked or inconclusive. Recent browser verification still stands; no review is due. ')+str(e)[:200]}
 return result

def check_updates():
 results={}
 # Explicit request only, not a timer; a failed check never removes a local file.
 def one(identifier):
  try:return identifier,inspect_source(identifier)
  except ValueError:return identifier,None
 with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
  for identifier,result in pool.map(one,IDENTITY):
   if result is not None:save_status(identifier,result);results[identifier]=result
 return {'ok':True,'updates':results,'message':'Publisher checks finished; blocked checks are not announcements of a new edition.'}

def preserve_previous(old,collection,payload,data):
 """Compare-and-swap guard plus verified recovery copy, before any replacement."""
 digest=hashlib.sha256(data).hexdigest()
 path=MOUNT/collection/old['filename']
 if not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest()!=old['sha256']:
  raise ValueError('Installed file does not match its recorded hash; replacement refused.')
 if digest==old['sha256']:return None
 if payload.get('expected_sha256')!=old['sha256']:
  raise ValueError('Installed copy changed or replacement was not explicitly selected. Refresh the capture page.')
 if shutil.disk_usage(STATE.parent).free<len(data)+256*1024*1024:
  raise ValueError('Not enough system-disk space to preserve the previous verified copy.')
 from tools.install_family_resources import atomic
 folder=STATE/'history'/old['id'];folder.mkdir(parents=True,exist_ok=True);STATE.chmod(0o700)
 backup=folder/(old['sha256']+'.pdf')
 if backup.exists() and hashlib.sha256(backup.read_bytes()).hexdigest()!=old['sha256']:
  raise ValueError('Existing recovery copy failed verification.')
 if not backup.exists():atomic(backup,path.read_bytes());backup.chmod(0o600)
 atomic(folder/(old['sha256']+'.json'),(json.dumps(old,ensure_ascii=False,indent=2)+'\n').encode())
 return str(backup)

@contextlib.contextmanager
def browser_download(address,data):
 """Supply only the selected bytes to the CLI installer, with no test framework."""
 original=urllib.request.urlopen
 def selected(request,*args,**kwargs):
  requested=request.full_url if isinstance(request,urllib.request.Request) else str(request)
  if requested!=address:raise ValueError('Installer requested a different publisher than the selected browser download.')
  response=io.BytesIO(data);response.url=address
  return response
 urllib.request.urlopen=selected
 try:yield
 finally:urllib.request.urlopen=original


def install(payload):
 identifier=payload.get('id');catalogue,collection,item,records_path,records=target(identifier)
 if payload.get('source_url')!=item['url']:raise ValueError('Publisher URL does not match the current recipe. Refresh the extension target list.')
 data=base64.b64decode(payload['data'],validate=True);pages=validate_pdf(data,identifier)
 from tools import install_family_resources as family,install_forms as forms,install_resilience as resilience,install_jurisdictions as jurisdictions
 module={'family':family,'forms':forms,'resilience':resilience,'jurisdictions':jurisdictions}[catalogue]
 old=next(x for x in records if x.get('id')==identifier)
 replacing=old['status']=='installed' and old['sha256']!=hashlib.sha256(data).hexdigest()
 backup=preserve_previous(old,collection,payload,data) if old['status']=='installed' else None
 if old['status']=='installed' and not replacing:
  record=old  # Re-publish after a lost acknowledgement/deploy failure; never rewrite the PDF.
 elif catalogue=='jurisdictions':
  destination=MOUNT/collection/old['filename']
  if destination.is_symlink() or not destination.resolve().is_relative_to((MOUNT/collection).resolve()):raise ValueError('Unsafe registered destination.')
  family.atomic(destination,data)
  record=dict(old,status='installed',bytes=len(data),sha256=hashlib.sha256(data).hexdigest(),pages=pages,checked_at=now())
 else:
  with contextlib.redirect_stdout(sys.stderr),browser_download(item['url'],data):
   record=module.download(item)
 if record['status']!='installed' or record['sha256']!=hashlib.sha256(data).hexdigest():raise ValueError('Installer validation failed.')
 if catalogue=='jurisdictions':
  record.update(title=item['title'],url=item['url'],document_kind='historical constitutional convention proceedings (1907)',scope=item['edition'])
 record['acquisition']={**old.get('acquisition',{}),'method':'user-selected browser download via paired SSH helper','verified_at':now(),'captured_url':str(payload.get('captured_url',''))[:2048], 'checks':'PDF parser, identity/year checks, SHA-256; not a publisher digital signature'}
 if replacing:
  record['acquisition'].update(previous_sha256=old['sha256'],previous_copy=backup)
  record['edition']='Browser-verified replacement captured '+now()[:10]+'. Pinned catalogue reference: '+item.get('edition','unspecified')+'. Consult the PDF for its revision; changed bytes alone do not establish a newer edition.'
 records=[record if x.get('id')==identifier else x for x in records]
 family.atomic(records_path,(json.dumps(records,ensure_ascii=False,indent=2)+'\n').encode())
 with contextlib.redirect_stdout(sys.stderr):
  if catalogue=='family':module.write_index(records)
  elif catalogue=='forms':module.index(records)
  elif catalogue=='jurisdictions':module.publish(records)
  else:module.index(collection,records)
  # Older resilience registration reconstructs its repository; preserve all preexisting artwork/order.
  from app.services.manifest import load_manifest,atomic_write
  from tools.library_removal import serialize
  before=load_manifest(ROOT/'dataark.yaml');module.register([record] if catalogue=='jurisdictions' else records);after=load_manifest(ROOT/'dataark.yaml')
  for key in ['repositories','assets']:
   rank={x['id']:i for i,x in enumerate(before[key])};after[key].sort(key=lambda x:rank.get(x['id'],len(rank)))
  for repo in after['repositories']:
   old=next((x for x in before['repositories'] if x['id']==repo['id']),{})
   if 'artwork' in old:repo['artwork']=old['artwork']
  atomic_write(ROOT/'dataark.yaml',serialize(after).encode())
  gap=ROOT/'deploy/reference/content-gaps.json';report=json.loads(gap.read_text())
  row=next((x for x in report['unavailable_entries'] if x['id']==identifier),None)
  if row:
   report['unavailable_entries'].remove(row);row.update(resolution='Imported from explicitly selected browser download; PDF identity/year validated.',local_url='/library-files/'+collection+'/'+record['filename'],sha256=record['sha256'],pages=pages)
   report.setdefault('resolved_entries',[]).append(row);report['updated_at']=record['checked_at'];module.atomic(gap,(json.dumps(report,ensure_ascii=False,indent=2)+'\n').encode())
  finish_publication(identifier,record['sha256'])
 return {'ok':True,'message':record['title']+(' updated' if replacing else ' verified and installed')+' on the Ark ('+str(pages)+' pages).','url':'/library-files/'+collection+'/'+record['filename']}

def finish_publication(identifier,sha256):
 """Retryable publication after verification, with one bounded private failure log."""
 from tools.install_family_resources import atomic
 from tools.service_logs_helper import redact
 from app.services.collection_changes import safe_record
 commands=[['/usr/bin/python3','tools/build_content_gap_report.py'],[str(ROOT/'venv/bin/python'),'tools/content_profile.py','export'],[str(ROOT/'venv/bin/python'),'tools/publish_content.py'],['bash','deploy/deploy-web.sh']]
 with tempfile.TemporaryFile(mode='w+b') as diagnostic:
  try:
   for command in commands:
    subprocess.run(command,cwd=ROOT,check=True,stdout=diagnostic,stderr=subprocess.STDOUT,timeout=120)
  except (subprocess.CalledProcessError,subprocess.TimeoutExpired,OSError) as error:
   diagnostic.flush();diagnostic.seek(0,2);size=diagnostic.tell();diagnostic.seek(max(0,size-60000))
   text=redact(diagnostic.read().decode('utf-8',errors='replace'))[-60000:]
   STATE.mkdir(parents=True,exist_ok=True);STATE.chmod(0o700)
   log=STATE/'publication.log';atomic(log,('Browser capture publication failed: '+identifier+'\n'+text).encode()[:64000]);log.chmod(0o600)
   message='PDF verified and saved, but publishing did not finish. Choose Retry captured files above; no new download is needed. Diagnostic: /var/lib/dataark/browser-capture/publication.log'
   save_status(identifier,{'state':'publication_failed','installed_sha256':sha256,'candidate_sha256':sha256,'checked_at':now(),'message':message})
   safe_record('failed',collection_id='browser-capture',operation_id=identifier,action='publication',error_type=type(error).__name__,title='Browser capture verified; publication failed. Retry captured files; see publication.log.',activity_key='browser-capture:'+identifier)
   raise RuntimeError(message) from None
 save_status(identifier,{'state':'current','installed_sha256':sha256,'candidate_sha256':sha256,'checked_at':now(),'message':'Browser file verified; installed copy is current as of this check.'})
 safe_record('installed',collection_id='browser-capture',operation_id=identifier,action='publication',title='Browser capture verified and published.',activity_key='browser-capture:'+identifier)


def main():
 try:
  raw=sys.stdin.buffer.read(MAX*4//3+16385)
  if len(raw)>MAX*4//3+16384:raise ValueError('Request too large.')
  payload=json.loads(raw)
  if payload.get('operation')=='ping':
   print(json.dumps({'ok':True,'message':'Paired Ark capture helper is available.'}));return
  if payload.get('operation')=='intake':
   from tools.publish_reference import private_account
   from app.services import browser_intake
   data=base64.b64decode(payload['data'],validate=True)
   if len(data)>MAX:raise ValueError('PDF exceeds the browser capture limit')
   with private_account():answer=browser_intake.stage(data,payload['source_url'],payload['title'])
   print(json.dumps(answer));return
  if not Path('/mnt/storage').is_mount():raise ValueError('Content drive is not mounted.')
  with Path('/var/lib/dataark/updates/browser-capture.lock').open('a') as lock:
   fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
   answer=check_updates() if payload.get('operation')=='check_updates' else install(payload)
  print(json.dumps(answer))
 except Exception as e:
  print(json.dumps({'ok':False,'error':str(e)}));sys.exit(1)
if __name__=='__main__':main()
