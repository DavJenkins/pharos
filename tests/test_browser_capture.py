import importlib.util,json,subprocess,tempfile,unittest,hashlib,urllib.error
from pathlib import Path
from unittest.mock import patch

def load(name,path):
 spec=importlib.util.spec_from_file_location(name,path);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);return m
ROOT=Path(__file__).resolve().parents[1]
server=load('capture_server',ROOT/'tools/import_browser_reference.py')
host=load('capture_host',ROOT/'tools/browser-capture/native_host.py')

class CaptureTests(unittest.TestCase):
 def test_publication_failure_is_actionable_logged_and_not_marked_current(self):
  with tempfile.TemporaryDirectory() as directory:
   root=Path(directory)
   def fail(command,**kwargs):
    kwargs['stdout'].write(('é'*40000+'\nModuleNotFoundError: tools; password=private-value\n').encode());kwargs['stdout'].flush()
    raise subprocess.CalledProcessError(1,command)
   with patch.object(server,'STATE',root),patch.object(server,'save_status') as status,patch.object(server.subprocess,'run',side_effect=fail),patch('app.services.collection_changes.safe_record') as event:
    with self.assertRaisesRegex(RuntimeError,'Retry captured files'):server.finish_publication('recovery-workers','a'*64)
   self.assertEqual(status.call_args.args[1]['state'],'publication_failed')
   self.assertNotIn('private-value',(root/'publication.log').read_text())
   self.assertLess((root/'publication.log').stat().st_size,65536)
   self.assertEqual(event.call_args.args[0],'failed')
 def test_successful_publication_marks_current_only_after_all_commands(self):
  order=[]
  with patch.object(server.subprocess,'run',side_effect=lambda *a,**k:order.append('command')),patch.object(server,'save_status',side_effect=lambda *a:order.append(a[1]['state'])),patch('app.services.collection_changes.safe_record') as event:
   server.finish_publication('recovery-workers','a'*64)
  self.assertEqual(order,['command']*4+['current'])
  self.assertEqual(event.call_args.args[0],'installed')
 def test_general_intake_helper_accepts_only_selected_download_folder(self):
  with tempfile.TemporaryDirectory() as tmp:
   root=Path(tmp);downloads=root/'Downloads';downloads.mkdir();file=downloads/'selected.pdf';file.write_bytes(b'%PDF-selected')
   config={'download_directories':[str(downloads)]}
   message={'operation':'intake','filename':str(file),'url':'https://publisher.example/guide.pdf','title':'A guide'}
   with patch.object(host,'run_ark',return_value={'ok':True}) as run:
    self.assertTrue(host.import_file(message,config)['ok']);self.assertEqual(run.call_args.args[0]['operation'],'intake');self.assertEqual(run.call_args.args[0]['source_url'],message['url'])
   other=root/'unselected.pdf';other.write_bytes(b'%PDF-other');message['filename']=str(other)
   with patch.object(host,'run_ark') as run:
    with self.assertRaises(ValueError):host.import_file(message,config)
    run.assert_not_called()
 def test_historical_jurisdiction_comparison_preserves_pdf_and_other_registrations(self):
  from tools import install_jurisdictions as jurisdictions, library_removal as removal
  from copy import deepcopy
  with tempfile.TemporaryDirectory() as tmp:
   root=Path(tmp);collection='civic-reference/jurisdictions';folder=root/collection;folder.mkdir(parents=True)
   data=b'%PDF-historical fixture';pdf=folder/'colorado.pdf';pdf.write_bytes(data);before=pdf.stat().st_mtime_ns
   old={'id':'colorado','name':'Colorado','status':'installed','format':'pdf','filename':'colorado.pdf','sha256':hashlib.sha256(data).hexdigest()}
   item={'id':'colorado','title':'Colorado historical proceedings (1907)','url':'https://archives.colorado.gov/approved.pdf','edition':'Historical proceedings, not a current constitution.'}
   source=folder/'sources.json';source.write_text(json.dumps([old]));(root/'deploy/reference').mkdir(parents=True);(root/'deploy/reference/content-gaps.json').write_text('{"unavailable_entries":[]}');(root/'dataark.yaml').write_text('{}')
   manifest={'assets':[{'id':'jurisdiction-colorado'},{'id':'another-resource'}],'repositories':[{'id':'civic-reference'}]}
   with patch.object(server,'ROOT',root),patch.object(server,'MOUNT',root),patch.object(server,'target',return_value=('jurisdictions',collection,item,source,[old])),patch.object(server,'validate_pdf',return_value=770),patch.object(server,'save_status') as status,patch.object(jurisdictions,'publish'),patch.object(jurisdictions,'register') as register,patch.object(removal,'serialize',side_effect=json.dumps),patch('app.services.manifest.load_manifest',side_effect=lambda *a:deepcopy(manifest)),patch.object(server.subprocess,'run'):
    answer=server.install({'id':'colorado','source_url':item['url'],'data':__import__('base64').b64encode(data).decode(),'captured_url':item['url'],'expected_sha256':old['sha256']})
   self.assertTrue(answer['ok']);self.assertEqual(pdf.read_bytes(),data);self.assertEqual(pdf.stat().st_mtime_ns,before)
   selected=register.call_args.args[0];self.assertEqual(len(selected),1);self.assertEqual(selected[0]['id'],'colorado')
   self.assertIn('1907',selected[0]['document_kind']);self.assertIn('not a current',selected[0]['scope'])
   self.assertEqual(status.call_args.args[1]['state'],'current')
 def test_helper_probe_does_not_import_a_file(self):
  with patch.object(host,'run_ark',return_value={'ok':True}) as run:
   self.assertTrue(host.import_file({'operation':'ping'},{} )['ok'])
   run.assert_called_once_with({'operation':'ping'},{})
 def test_osha_and_historical_colorado_have_distinct_identity_checks(self):
  with patch.object(server.subprocess,'check_output',side_effect=['Pages: 2\nEncrypted: no\n','OSHA Keeping Workers Safe During Disaster Cleanup']):
   self.assertEqual(server.validate_pdf(b'%PDF-test','recovery-workers'),2)
  with patch.object(server.subprocess,'check_output',side_effect=['Pages: 770\nEncrypted: no\n','Colorado Constitutional Convention 1907']):
   self.assertEqual(server.validate_pdf(b'%PDF-test','colorado'),770)
  with patch.object(server.subprocess,'check_output',side_effect=['Pages: 30\nEncrypted: no\n','Colorado current constitution']):
   with self.assertRaises(ValueError):server.validate_pdf(b'%PDF-test','colorado')
 def test_comparison_distinguishes_bytes_from_edition(self):
  data=b'%PDF-original';old={'sha256':hashlib.sha256(data).hexdigest()}
  with patch.object(server,'validate_pdf',return_value=4):
   self.assertEqual(server.compare_download(data,old,'ma-form1-2025')['state'],'current')
   result=server.compare_download(b'%PDF-revised',old,'ma-form1-2025')
   self.assertEqual(result['state'],'changed');self.assertIn('do not prove',result['message'])
 def test_forbidden_check_retains_installed_record(self):
  old={'id':'ss5','status':'installed','sha256':'a'*64};original=dict(old)
  with patch.object(server,'target',return_value=('forms','forms',{'url':'https://example.gov/form'},None,[old])),patch.object(server.urllib.request,'urlopen',side_effect=urllib.error.HTTPError('url',403,'Forbidden',{},None)):
   result=server.inspect_source('ss5')
  self.assertEqual(result['state'],'blocked');self.assertEqual(old,original)
 def test_recent_browser_verification_not_reopened_by_forbidden_check(self):
  old={'id':'ss5','status':'installed','sha256':'a'*64,'acquisition':{'verified_at':server.now()}}
  with patch.object(server,'target',return_value=('forms','forms',{'url':'https://example.gov/form'},None,[old])),patch.object(server.urllib.request,'urlopen',side_effect=urllib.error.HTTPError('url',403,'Forbidden',{},None)):
   self.assertFalse(server.inspect_source('ss5')['review_due'])
 def test_replacement_requires_current_hash_and_keeps_verified_previous(self):
  with tempfile.TemporaryDirectory() as tmp:
   root=Path(tmp);mount=root/'mount';folder=mount/'forms/government';folder.mkdir(parents=True)
   file=folder/'ss5.pdf';file.write_bytes(b'%PDF-original');digest=hashlib.sha256(file.read_bytes()).hexdigest()
   old={'id':'ss5','filename':'government/ss5.pdf','sha256':digest}
   with patch.object(server,'MOUNT',mount),patch.object(server,'STATE',root/'state'):
    with self.assertRaises(ValueError):server.preserve_previous(old,'forms',{'expected_sha256':'b'*64},b'%PDF-revised')
    self.assertEqual(file.read_bytes(),b'%PDF-original')
    backup=server.preserve_previous(old,'forms',{'expected_sha256':digest},b'%PDF-revised')
    self.assertEqual(Path(backup).read_bytes(),b'%PDF-original');self.assertEqual(file.read_bytes(),b'%PDF-original')
    file.write_bytes(b'tampered')
    with self.assertRaises(ValueError):server.preserve_previous(old,'forms',{'expected_sha256':digest},b'%PDF-revised')
 def test_wrong_year_and_wrong_document_are_rejected(self):
  for text in ['2024 Massachusetts Form 1','2025 Federal Form 1040','2025 Massachusetts Form 1 DRAFT AS OF May']:
   with self.subTest(text=text),patch.object(server.subprocess,'check_output',side_effect=['Pages: 4\nEncrypted: no\n',text]):
    with self.assertRaises(ValueError):server.validate_pdf(b'%PDF-fixture','ma-form1-2025')
 def test_matching_identity_and_year(self):
  with patch.object(server.subprocess,'check_output',side_effect=['Pages: 4\nEncrypted: no\n','2025 Massachusetts Form 1 Resident Income Tax Return']):
   self.assertEqual(server.validate_pdf(b'%PDF-fixture','ma-form1-2025'),4)
 def test_html_and_unknown_id_rejected_before_parser(self):
  with patch.object(server.subprocess,'check_output') as parse:
   for data,id in [(b'<html>Access denied</html>','ss5'),(b'%PDF-test','../../etc/passwd')]:
    with self.assertRaises(ValueError):server.validate_pdf(data,id)
   parse.assert_not_called()
 def test_encrypted_pdf_rejected(self):
  with patch.object(server.subprocess,'check_output',return_value='Pages: 4\nEncrypted: yes\n'):
   with self.assertRaises(ValueError):server.validate_pdf(b'%PDF-test','ss5')
 def test_public_ss5_permissions_preserved_and_identity_checked(self):
  info='Pages: 5\nEncrypted: yes (print:yes copy:no change:no addNotes:yes algorithm:AES)\n'
  data=b'%PDF-public-original'
  with patch.object(server.subprocess,'check_output',side_effect=[info,'SS-5 Application for Social Security Card']):
   self.assertEqual(server.validate_pdf(data,'ss5'),5)
  self.assertEqual(data,b'%PDF-public-original')
  with patch.object(server.subprocess,'check_output',side_effect=[info,'Unrelated document']):
   with self.assertRaises(ValueError):server.validate_pdf(data,'ss5')
  with patch.object(server.subprocess,'check_output',return_value=info):
   with self.assertRaises(ValueError):server.validate_pdf(data,'ma-form1-2025')
 def test_building_contents_uses_actual_publisher_identifiers(self):
  info='Pages: 3\nEncrypted: no\n'
  valid='10th Edition - Table of Contents CHAPTER 1: SCOPE AND ADMINISTRATION CHAPTER 51: MASSACHUSETTS RESIDENTIAL CODE'
  for text in [valid,valid.replace('10th','9th'),valid.replace('MASSACHUSETTS RESIDENTIAL CODE','OTHER CODE')]:
   with patch.object(server.subprocess,'check_output',side_effect=[info,text]):
    if text==valid:self.assertEqual(server.validate_pdf(b'%PDF-fixture','ma-building-toc'),3)
    else:
     with self.assertRaises(ValueError):server.validate_pdf(b'%PDF-fixture','ma-building-toc')
 def test_native_file_boundary_and_fixed_command(self):
  with tempfile.TemporaryDirectory() as tmp:
   root=Path(tmp);downloads=root/'Downloads';downloads.mkdir();pdf=downloads/'form.pdf';pdf.write_bytes(b'%PDF-fixture');outside=root/'private.pdf';outside.write_bytes(b'%PDF-private')
   (root/'targets.json').write_text(json.dumps([{'id':'ma-form1-2025','url':'https://example.gov/form.pdf'}]))
   config={'download_directories':[str(downloads)],'ark_host':'192.168.40.123','ssh_key':'local-key','ssh_executable':'ssh'}
   message={'id':'ma-form1-2025','url':'https://example.gov/form.pdf','filename':str(pdf),'expected_sha256':'a'*64}
   with patch.object(host,'ROOT',root),patch.object(host.subprocess,'run',return_value=subprocess.CompletedProcess([],0,'{"ok":true,"message":"installed"}','')) as run:
    for bad in [{**message,'filename':str(outside)},{**message,'url':'https://evil.test/form.pdf'}]:
     with self.assertRaises(ValueError):host.import_file(bad,config)
    run.assert_not_called();self.assertTrue(host.import_file(message,config)['ok'])
    args=run.call_args.args[0];self.assertEqual(args[-1],'/usr/bin/python3 /opt/dataark/tools/import_browser_reference.py');self.assertNotIn(str(pdf),args)
    self.assertIn('StrictHostKeyChecking=yes',args)
    self.assertEqual(json.loads(run.call_args.kwargs['input'])['expected_sha256'],'a'*64)
    pdf.write_bytes(b'<html>403</html>')
    with self.assertRaises(ValueError):host.import_file(message,config)

if __name__=='__main__':unittest.main()


class CaptureRuntimeDependencyTests(unittest.TestCase):
 def test_selected_browser_response_is_scoped_and_restored_even_on_error(self):
  import urllib.request
  original=urllib.request.urlopen
  with self.assertRaisesRegex(RuntimeError,'test failure'):
   with server.browser_download('https://publisher.example/selected.pdf',b'%PDF-selected'):
    with urllib.request.urlopen('https://publisher.example/selected.pdf') as response:self.assertEqual(response.read(),b'%PDF-selected')
    with self.assertRaisesRegex(ValueError,'different publisher'):urllib.request.urlopen('https://other.example/other.pdf')
    raise RuntimeError('test failure')
  self.assertIs(urllib.request.urlopen,original)

 def test_ping_does_not_import_unittest(self):
  import sys
  script="import sys,runpy;sys.path.insert(0,"+repr(str(ROOT))+");"+"\nclass RefuseTests:\n def find_spec(self,fullname,*args):\n  if fullname=='unittest' or fullname.startswith('unittest.'):raise ImportError('Production must not depend on unittest')\nsys.meta_path.insert(0,RefuseTests())\nrunpy.run_path("+repr(str(ROOT/'tools/import_browser_reference.py'))+",run_name='__main__')"
  result=subprocess.run([sys.executable,'-I','-c',script],input=json.dumps({'operation':'ping'}),text=True,capture_output=True,timeout=10)
  self.assertEqual(result.returncode,0,result.stderr);self.assertTrue(json.loads(result.stdout)['ok'])
