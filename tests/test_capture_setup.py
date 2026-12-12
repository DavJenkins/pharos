import base64,hashlib,io,re,tempfile,unittest,zipfile
from pathlib import Path
from tools.capture_windows_setup import build,ROOT

class WindowsSetupPackageTests(unittest.TestCase):
 def archive(self,names=None):
  stream=io.BytesIO()
  with zipfile.ZipFile(stream,'w') as z:
   for name in names or ['install.ps1','content.js']:z.writestr(name,b'public package fixture')
  return stream.getvalue()
 def test_embeds_exact_payload_and_hash_without_config_or_key(self):
  archive=self.archive();script=build(archive).decode()
  self.assertIn(hashlib.sha256(archive).hexdigest(),script)
  encoded=re.search(r"FromBase64String\('([^']+)'\)",script)[1]
  self.assertEqual(base64.b64decode(encoded),archive)
  self.assertEqual(script.splitlines().count('# DATAARK-SETUP'),1)
  self.assertNotIn('Invoke-WebRequest',script);self.assertNotIn('Set-ExecutionPolicy',script)
  self.assertIn('Strict', (ROOT/'tools/browser-capture/native_host.py').read_text())
 def test_actual_package_is_fixed_public_file_list(self):
  path=ROOT/'app/static/assets/downloads/dataark-browser-capture.zip'
  with zipfile.ZipFile(path) as z:
   names=set(z.namelist())
   self.assertEqual(len(names),10)
   self.assertFalse(names&{'config.json','native-host.json','id_rsa','setup-bootstrap.ps1'})
   for name in names:self.assertEqual(name,Path(name).name)
 def test_bootstrap_preserves_pairing_and_requires_explicit_chrome_loading(self):
  script=build(self.archive()).decode()
  self.assertIn('$priorConfiguration',script)
  self.assertIn('Load unpacked',script)
  self.assertIn('ReparsePoint',script)
  self.assertIn('Copy-Item -LiteralPath $saved',script)
  self.assertNotIn('ExtensionInstallForcelist',script)

 def test_signed_update_includes_public_capture_files_but_never_pairing(self):
  from tools.software_update import allowed
  for name in ['source/tools/browser-capture/setup-bootstrap.ps1','source/tools/browser-capture/install.ps1','web/assets/downloads/dataark-capture-setup.cmd','source/app/static/assets/downloads/dataark-browser-capture.zip']:
   self.assertTrue(allowed(name),name)
  for name in ['source/tools/browser-capture/config.json','source/tools/browser-capture/id_rsa','web/assets/downloads/anything.cmd','web/assets/downloads/config.json']:
   self.assertFalse(allowed(name),name)
