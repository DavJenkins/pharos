import copy,json,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
from types import SimpleNamespace
from tools import dej_offerings as bundles
from tools import install_software_utilities as software
from deploy.bootstrap_platform import DebianAdapter

class SoftwareUtilitiesTests(unittest.TestCase):
    def test_reader_relocation_preserves_content_and_dej_category(self):
        data={'repositories':[{'id':'technical-qa','description':'old'},{'id':'communication-accessibility'},{'id':'software-utilities'}], 'assets':[{'id':'kiwix-windows-reader','repository_id':'technical-qa','relative_path':'kiwix-viewer/kiwix-desktop.exe','removed':True,'custom':'retained'},{'id':'qa','repository_id':'technical-qa'}]}
        before=copy.deepcopy(data['assets'][0]);result=software.relocate_reader(data)
        self.assertEqual(result['assets'][0],dict(before,repository_id='software-utilities'))
        self.assertEqual(result['assets'][1]['repository_id'],'technical-qa')
        self.assertEqual(result['repositories'][0]['id'],'software-utilities')
        self.assertIn({'id':'communication-accessibility'},result['repositories'])

    def test_crypto_baseline_is_independent_of_content_or_package_choices(self):
        calls=[];DebianAdapter(lambda command:calls.append(command)).packages([])
        for name in ('gnupg','gpgv','openssl','ca-certificates','coreutils'):self.assertIn(name,calls[1])
        self.assertEqual(calls[0],['apt-get','update'])

    def test_wrong_publisher_key_is_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder);names=['software/test/key.asc','software/test/app','software/test/app.sig']
            for name in names:
                (root/name).parent.mkdir(parents=True,exist_ok=True);(root/name).write_bytes(b'test')
            config={'schema':2,'title':'Test','content_directory':'software','files':[{'path':name,'url':'https://f-droid.org/repo/test','bytes':4,'sha256':bundles.digest(b'test')} for name in names],'offerings':[{'id':'test','title':'Test','kind':'installer','version':'1','directory':'software/test','files':names,'launch_path':names[1]}], 'verification':{'signature_checks':[{'key':names[0],'file':names[1],'signature':names[2],'fingerprint':'A'*40}]}}
            def run(command,**kwargs):return SimpleNamespace(stdout='[GNUPG:] VALIDSIG '+'B'*40+' 2026-11-29\n')
            with patch.object(software.subprocess,'run',side_effect=run):
                with self.assertRaisesRegex(ValueError,'publisher signing key'):software.verify_publisher(config,root)
            def run(command,**kwargs):return SimpleNamespace(stdout='[GNUPG:] VALIDSIG '+'B'*40+' 2026-11-29 0 0 4 0 1 10 00 '+'A'*40+'\n')
            with patch.object(software.subprocess,'run',side_effect=run):software.verify_publisher(config,root)
            (root/names[1]).write_bytes(b'tampered')
            with self.assertRaisesRegex(ValueError,'Unverified'):software.verify_publisher(config,root)

    def test_software_bundle_restore_is_offline_and_keeps_previous(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder);cache=root/'cache';content=root/'content';relative='software/tool/setup.exe';data=b'verified full installer'
            (cache/relative).parent.mkdir(parents=True);(cache/relative).write_bytes(data)
            (content/relative).parent.mkdir(parents=True);(content/relative).write_bytes(b'prior installer')
            item={'path':relative,'bytes':len(data),'sha256':bundles.digest(data),'url':'https://publisher.example/setup.exe'}
            offering={'id':'tool','title':'Tool','kind':'installer','version':'1','directory':'software/tool','files':[relative],'launch_path':relative,'description':'Offline tool'}
            config={'schema':2,'title':'Software & Utilities','content_directory':'software','files':[item],'offerings':[offering]}
            def forbidden(_):raise AssertionError('Network was used')
            self.assertEqual(bundles.install(config,content,cache,forbidden),['tool'])
            self.assertEqual(next((content/'software/.previous/tool').glob('*/setup.exe')).read_bytes(),b'prior installer')
            self.assertTrue((content/'software/sources.json').exists());self.assertFalse((content/'communication').exists())
            self.assertIn('<h1>Software &amp; Utilities</h1>',(content/'software/index.html').read_text())

if __name__=='__main__':unittest.main()
