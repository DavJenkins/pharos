"""Closing the public board must not disable private backup retention."""
import contextlib
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from app.services import community, personal_reference
from tools import backup_community


class PrivateBackupPolicyTests(unittest.TestCase):
    def test_disabled_board_keeps_snapshot_and_retention_policy(self):
        policy=json.loads(community.CONFIG.read_text())
        policy.update(enabled=False,backup_copies=1)
        with tempfile.TemporaryDirectory() as name:
            root=Path(name);config=root/'community.json'
            config.write_text(json.dumps(policy));store=root/'references';store.mkdir()
            (store/'library.sqlite3').touch()
            (root/'board-2000-01-01.sqlite3').write_bytes(b'old')
            (root/'personal-references-2000-01-01.zip').write_bytes(b'old')
            def save(path):path.write_bytes(b'snapshot');return path
            with patch.object(community,'CONFIG',config), patch.object(personal_reference,'STORE',store), patch.object(backup_community,'snapshot',side_effect=save), patch.object(personal_reference,'backup',side_effect=save) as private_backup, patch.object(backup_community,'cleanup'), contextlib.redirect_stdout(io.StringIO()):
                with self.assertRaises(community.BoardError):community.settings()
                backup_community.main(root)
                private_backup.assert_called_once()
            self.assertFalse((root/'board-2000-01-01.sqlite3').exists())
            self.assertFalse((root/'personal-references-2000-01-01.zip').exists())
            self.assertEqual(len(list(root.glob('board-*.sqlite3'))),1)
            self.assertEqual(len(list(root.glob('personal-references-*.zip'))),1)
