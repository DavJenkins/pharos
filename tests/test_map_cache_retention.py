from pathlib import Path
import tempfile
import unittest

from tools.map_cache_retention import prune_map_caches


class MapCacheRetention(unittest.TestCase):
    def test_keeps_selected_and_latest_other_without_touching_library(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            for edition in ('2026-11-03', '2026-12-02', '2026-12-07'):
                cache = root / '.publisher-review-cache' / edition
                cache.mkdir(parents=True)
                (cache / '0-126.bin').write_bytes(b'cache')
            installed = root / 'maps/usa.pmtiles'
            installed.parent.mkdir()
            installed.write_bytes(b'installed')
            self.assertEqual(prune_map_caches(root, '2026-12-07', apply=False), ['2026-11-03'])
            self.assertTrue((root / '.publisher-review-cache/2026-11-03').exists())
            self.assertEqual(prune_map_caches(root, '2026-12-07'), ['2026-11-03'])
            self.assertEqual(installed.read_bytes(), b'installed')
            self.assertEqual(prune_map_caches(root, '2026-12-07'), [])

    def test_preserves_unknown_files_and_links(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            parent = root / '.publisher-review-cache'
            for name in ('2026-11-03', '2026-12-02', '2026-12-07'):
                folder = parent / name
                folder.mkdir(parents=True)
                (folder / 'source.json').write_text('{}')
            (parent / '2026-11-03/owner-file').write_text('preserve')
            outside = root / 'outside'
            outside.mkdir()
            (parent / '2026-10-01').symlink_to(outside, target_is_directory=True)
            self.assertEqual(prune_map_caches(root, '2026-12-07'), [])
            self.assertTrue((parent / '2026-11-03/owner-file').exists())
            self.assertTrue(outside.exists())

    def test_rejects_symlink_cache_parent(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / 'other').mkdir()
            (root / '.publisher-review-cache').symlink_to(root / 'other', target_is_directory=True)
            with self.assertRaisesRegex(ValueError, 'symlink'):
                prune_map_caches(root, '2026-12-07')
