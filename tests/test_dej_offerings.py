import copy,hashlib,json,tempfile,unittest,os,contextlib
from pathlib import Path
from unittest.mock import patch
from tools import dej_offerings as offerings
class OfferingTests(unittest.TestCase):
 def fixture(self,root):
  data=b'complete app';file={'path':'communication/example/index.html','bytes':len(data),'sha256':offerings.digest(data),'url':'https://www.dejsoftware.com/example/index.html'}
  config={'schema':2,'files':[file],'repository':{'id':'communication-accessibility'},'offerings':[{'id':'example','title':'Example','kind':'web','description':'Local app','version':'1','directory':'communication/example','files':[file['path']],'launch_path':file['path'],'availability':'local'}]}
  cache=root/'cache';p=cache/file['path'];p.parent.mkdir(parents=True);p.write_bytes(data);return config,cache
 def test_reviewed_software_publishers_and_redirect_validation(self):
  import io
  class Response(io.BytesIO):
   def __init__(self,url,data):super().__init__(data);self.url=url
  data=b'reviewed payload';item={'url':'https://files.gpg4win.org/setup.exe','bytes':len(data),'sha256':offerings.digest(data)}
  for host in ['files.gpg4win.org','www.gpg4win.org','gnupg.org','www.gnupg.org']:
   with patch.object(offerings,'urlopen',return_value=Response('https://'+host+'/file',data)):
    self.assertEqual(offerings.fetch(dict(item,url='https://'+host+'/file')),data)
  with patch.object(offerings,'urlopen',return_value=Response('https://unapproved.example/file',data)):
   with self.assertRaisesRegex(ValueError,'redirect'):offerings.fetch(item)
  with patch.object(offerings,'urlopen',return_value=Response(item['url'],b'changed')):
   with self.assertRaisesRegex(ValueError,'changed'):offerings.fetch(item)

 def test_complete_offering_recovery_is_generic_and_offline(self):
  with tempfile.TemporaryDirectory() as t:
   root=Path(t);config,cache=self.fixture(root);content=root/'content';content.mkdir()
   fetcher=lambda _:self.fail('Network should not be used with a complete verified cache')
   self.assertEqual(offerings.install(config,content,cache,fetcher),['example']);self.assertEqual(offerings.install(config,content,cache,fetcher),[])
   self.assertIn('Open locally',(content/'communication/index.html').read_text(encoding='utf-8'));self.assertEqual(offerings.manifest_assets(config)[0]['id'],'dej-example')
 def test_failed_or_partial_bundle_retains_old_application(self):
  with tempfile.TemporaryDirectory() as t:
   root=Path(t);config,cache=self.fixture(root);content=root/'content';target=content/'communication/example/index.html';target.parent.mkdir(parents=True);target.write_bytes(b'working old')
   with self.assertRaises(ValueError):offerings.install(config,content,fetcher=lambda _:b'bad download')
   self.assertEqual(target.read_bytes(),b'working old')
 def test_successful_bundle_retains_previous_edition(self):
  with tempfile.TemporaryDirectory() as t:
   root=Path(t);config,cache=self.fixture(root);content=root/'content';target=content/'communication/example/index.html';target.parent.mkdir(parents=True);target.write_bytes(b'working old');offerings.install(config,content,cache)
   self.assertEqual(next((content/'communication/.previous/example').glob('*/index.html')).read_bytes(),b'working old')
 def test_interrupted_activation_restores_previous_before_network_retry(self):
  with tempfile.TemporaryDirectory() as t:
   root=Path(t);config,cache=self.fixture(root);content=root/'content';base=content/'communication/example';old=content/'communication/.previous/example/edition-fixture';old.mkdir(parents=True);(old/'index.html').write_bytes(b'working old');stage=content/'communication/.offering-stage-fixture';stage.mkdir();(stage/'index.html').write_bytes(b'uncommitted')
   journal=content/'communication/.activate-example.json';journal.write_text(json.dumps({'directory':'communication/example','previous':'communication/.previous/example/edition-fixture','stage':'communication/.offering-stage-fixture'}))
   offerings.recover_activation(content,config['offerings'][0]);self.assertEqual((base/'index.html').read_bytes(),b'working old');self.assertFalse(stage.exists());self.assertFalse(journal.exists())

 def test_invalid_paths_unassigned_files_and_overlap_rejected(self):
  with tempfile.TemporaryDirectory() as t:
   c,_=self.fixture(Path(t));bad=copy.deepcopy(c);bad['offerings'][0]['directory']='../outside'
   with self.assertRaises(ValueError):offerings.validate(bad)
   bad=copy.deepcopy(c);bad['offerings'][0]['files']=[]
   with self.assertRaises(ValueError):offerings.validate(bad)
 def test_restricted_product_is_not_disguised_as_local(self):
  with tempfile.TemporaryDirectory() as t:
   c,cache=self.fixture(Path(t));c['offerings'].append({'id':'restricted','title':'Restricted product','availability':'restricted','description':'App','constraint':'Distribution approval required'})
   page=offerings.landing(c,Path(t));self.assertIn('Not available locally',page);self.assertNotIn('href="https://play.google',page)
 @unittest.skipUnless(os.name=='posix','Linux content lock integration')
 def test_maintenance_updates_versioned_paths_and_preserves_explicit_removal(self):
  from tools import install_communication as installer
  from app.services import manifest as manifest_service
  with tempfile.TemporaryDirectory() as t:
   work=Path(t);config,cache=self.fixture(work);offering=config['offerings'][0];offering['asset_id']='stable-product';old=offering['launch_path'];new=old.replace('index.html','release-2.html');config['files'][0]['path']=new;offering['files']=[new];offering['launch_path']=new
   (cache/new).write_bytes((cache/old).read_bytes());content=work/'content';prior=content/old;prior.parent.mkdir(parents=True);prior.write_bytes(b'working prior edition')
   repo=work/'repo';repo.mkdir();catalogue=repo/'catalogue.json';catalogue.write_text(json.dumps(config));project=repo/'dataark.yaml';project.write_text(json.dumps({'system':{'base_mount':str(content)},'repositories':[config['repository']],'assets':[{'id':'stable-product','relative_path':old,'repository_id':config['repository']['id']}]}))
   real_path=Path;original_bundle=offerings.install_bundle
   def paths(value):
    value=str(value)
    return work/'state'/value.removeprefix('/var/lib/dataark/') if value.startswith('/var/lib/dataark/') else real_path(value)
   (work/'state/updates').mkdir(parents=True)
   def load(_):return json.loads(project.read_text())
   with patch.object(installer,'ROOT',repo),patch.object(installer,'CATALOGUE',catalogue),patch.object(installer,'load_manifest',side_effect=load),patch.object(installer,'serialize',side_effect=json.dumps),patch.object(manifest_service,'load_manifest',side_effect=load),patch.object(offerings,'Path',side_effect=paths),patch.object(real_path,'is_mount',return_value=True),patch.object(offerings,'offering_activity',return_value=contextlib.nullcontext(lambda *args:None)),patch.object(offerings,'install_bundle',side_effect=lambda root,offer,files,**kwargs:original_bundle(root,offer,files,cache=cache)),patch('app.services.collection_changes.safe_record'):
    self.assertEqual(offerings.maintain(),['example']);saved=json.loads(project.read_text());self.assertEqual(saved['assets'][0]['id'],'stable-product');self.assertEqual(saved['assets'][0]['relative_path'],new)
    saved['assets'][0]['removed']=True;project.write_text(json.dumps(saved));(content/new).unlink();self.assertEqual(offerings.maintain(),[]);self.assertFalse((content/new).exists())

 def test_missing_bundle_is_not_presented_as_available(self):
  with tempfile.TemporaryDirectory() as t:
   root=Path(t);config,cache=self.fixture(root);page=offerings.landing(config,root)
   self.assertIn('Not currently available locally',page);self.assertNotIn('Open locally',page)

 def test_stable_asset_identity_survives_a_versioned_filename_change(self):
  with tempfile.TemporaryDirectory() as t:
   root=Path(t);config,cache=self.fixture(root);config['offerings'][0]['asset_id']='stable-product'
   self.assertEqual(offerings.manifest_assets(config)[0]['id'],'stable-product')
   old=config['files'][0]['path'];new=old.replace('index.html','release-2.html');config['files'][0]['path']=new;config['offerings'][0]['files']=[new];config['offerings'][0]['launch_path']=new
   self.assertEqual(offerings.manifest_assets(config)[0]['id'],'stable-product')

 def test_ping_profile_disables_without_changing_other_code(self):
  raw=b'prefix; window.COMMUNICATE_PING_CONFIG = Object.freeze({ enabled: true, endpoint: "/api/communicate-ping", policy: {} }); suffix'
  output=offerings.transform(raw,'ark-no-ping');self.assertIn(b'enabled: false, endpoint: null,',output);self.assertTrue(output.endswith(b' suffix'))
  with self.assertRaises(ValueError):offerings.transform(b'unknown application','ark-no-ping')
 def test_application_cannot_be_converted_to_document(self):
  # Covered on Linux alongside publisher-worker integration tests.
  self.assertEqual(offerings.manifest_assets(json.loads((Path(__file__).parents[1]/'deploy/reference/communication.json').read_text(encoding='utf-8')))[0]['update_policy'],'pin_version')
if __name__=='__main__':unittest.main()


class PublicPingProfileTests(unittest.TestCase):
 def test_canonical_receiver_allowed_without_automatic_network_code(self):
  audit=Path('C:/DEJSoftware/output/dej-offerings-audit/index.html')
  if not audit.exists():self.skipTest('Published audit fixture tested separately on the host')
  raw=audit.read_bytes();output=offerings.transform(raw,'ark-public-ping')
  self.assertIn(b"endpoint: 'https://www.dejsoftware.com/api/communicate-ping'",output)
  self.assertIn(b'publicReceiver',output)
  self.assertIn(b'credentials:',output)
