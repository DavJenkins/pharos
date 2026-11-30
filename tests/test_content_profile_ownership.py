"""Root-run maintenance must leave generated profiles writable by their owner."""
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from tools import content_profile as profile


@unittest.skipUnless(hasattr(os,'geteuid') and os.geteuid()==0,'Requires isolated root test runner')
class ProfileOwnershipTests(unittest.TestCase):
    def test_owner_restored_even_when_export_fails(self):
        with tempfile.TemporaryDirectory() as name:
            folder=Path(name)/'profile';folder.mkdir();os.chown(folder,1000,1000)
            stale=folder/'old.json';stale.write_text('{}')
            def fail(target):
                self.assertEqual(stale.stat().st_uid,1000)
                (target/'new').mkdir();(target/'new'/'partial.json').write_text('{}')
                raise ValueError('simulated publisher failure')
            with patch.object(profile,'_export',side_effect=fail):
                with self.assertRaisesRegex(ValueError,'simulated publisher failure'):profile.export(folder)
            for path in folder.rglob('*'):self.assertEqual((path.stat().st_uid,path.stat().st_gid),(1000,1000))

    def test_symlink_cannot_redirect_ownership(self):
        with tempfile.TemporaryDirectory() as name:
            root=Path(name);folder=root/'profile';folder.mkdir();os.chown(folder,1000,1000)
            outside=root/'outside';outside.write_text('not profile data');(folder/'link').symlink_to(outside)
            with self.assertRaisesRegex(ValueError,'symlinks'):profile.profile_ownership(folder)
            self.assertEqual(outside.stat().st_uid,0)
