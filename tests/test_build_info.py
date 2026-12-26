from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from tools import write_build_info

class BuildInfoTests(unittest.TestCase):
    def test_bootstrap_checkout_uses_verified_upstream_revision(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder);(root/'config').mkdir();(root/'config/installed-software.json').write_text('{"revision":"'+('b'*40)+'"}')
            def git(*args):return 'ark-local' if args[0]=='branch' else 'a'*40
            with patch.object(write_build_info,'ROOT',root),patch.object(write_build_info,'git',side_effect=git):
                self.assertEqual(write_build_info.build_info()['revision'],'b'*40)
    def test_fingerprint_tracks_code_and_excludes_private_configuration(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder);(root/'app').mkdir();source=root/'app/example.py';source.write_text('first')
            with patch.object(write_build_info,'ROOT',root),patch.object(write_build_info,'git',return_value='example-revision'):
                first=write_build_info.build_info()
                (root/'private-password.json').write_text('not part of the code fingerprint')
                self.assertEqual(first['source_fingerprint'],write_build_info.build_info()['source_fingerprint'])
                source.write_text('second')
                self.assertNotEqual(first['source_fingerprint'],write_build_info.build_info()['source_fingerprint'])
            self.assertTrue(first['published_at'].endswith('+00:00'))

class DeploymentIdentityTests(unittest.TestCase):
    def test_checkpoint_and_software_date_survive_dashboard_republication(self):
        import json
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder);(root/'app').mkdir();source=root/'app/example.py';source.write_text('first')
            with patch.object(write_build_info,'ROOT',root),patch.object(write_build_info,'git',return_value='stale-checkout'):
                original=write_build_info.build_info({'revision':'c'*40,'branch':'prototype','source_date':'2026-12-22T12:00:00-05:00','deployment_kind':'prototype_checkpoint'})
                write_build_info.write(original,root/'web')
                source.write_text('second');published=write_build_info.build_info()
                self.assertEqual(published['revision'],'c'*40);self.assertEqual(published['deployed_at'],original['deployed_at'])
                self.assertEqual(published['source_date'],original['source_date']);self.assertNotEqual(published['source_fingerprint'],original['source_fingerprint'])
                self.assertEqual(json.loads((root/'web/assets/build-info.json').read_text()),original)

    def test_signed_package_identity_is_not_replaced_by_old_checkout(self):
        import json
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder);target=root/'app/static/assets/build-info.json';target.parent.mkdir(parents=True)
            value={'revision':'d'*40,'branch':'release: one','software_package_manifest_sha256':'e'*64,'published_at':'2026-12-22T00:00:00+00:00','source_date':None,'source_fingerprint':None};target.write_text(json.dumps(value))
            with patch.object(write_build_info,'ROOT',root),patch.object(write_build_info,'git',return_value='old-checkout'):
                published=write_build_info.build_info()
            self.assertEqual(published['revision'],'d'*40);self.assertEqual(published['deployed_at'],value['published_at']);self.assertEqual(published['deployment_kind'],'signed_release')
            self.assertEqual(published['software_package_manifest_sha256'],'e'*64)

    def test_explicit_identity_requires_full_checkpoint_and_timezone(self):
        with tempfile.TemporaryDirectory() as folder,patch.object(write_build_info,'ROOT',Path(folder)),patch.object(write_build_info,'git',return_value=''):
            value={'revision':'a'*40,'branch':'prototype','deployment_kind':'prototype_checkpoint','source_date':'2026-12-22T00:00:00+00:00'}
            for key,bad in [('revision','short'),('source_date','2026-12-22T00:00:00'),('deployment_kind','unknown')]:
                with self.subTest(field=key),self.assertRaises(ValueError):write_build_info.build_info(dict(value,**{key:bad}))

if __name__=='__main__':unittest.main()
