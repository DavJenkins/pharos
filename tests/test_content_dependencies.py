from pathlib import Path
import tempfile
import unittest
from app.services.content_dependencies import assess


class DependencyTests(unittest.TestCase):
    def test_reader_and_explicit_requirements_report_only_installed_resources(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder);(root/'archive.zim').write_bytes(b'zim');(root/'encrypted.gpg').write_bytes(b'data')
            data={'assets':[{'id':'archive','relative_path':'archive.zim','requires_assets':['reader-package']},
                {'id':'encrypted','relative_path':'encrypted.gpg','requires_capabilities':['gnupg']},
                {'id':'missing','relative_path':'not-installed.zim'},
                {'id':'removed','relative_path':'archive.zim','removed':True}]}
            warnings=assess(data,root,{'kiwix':False,'gnupg':False})
            self.assertEqual(set(warnings),{'archive','encrypted'});self.assertEqual(len(warnings['archive']),2)
            data['assets'].append({'id':'reader-package','relative_path':'reader.exe'});(root/'reader.exe').write_bytes(b'reader')
            self.assertEqual(assess(data,root,{'kiwix':True,'gnupg':True}),{})

    def test_precomputed_inventory_avoids_additional_disk_scan(self):
        data={'assets':[{'id':'archive','relative_path':'archive.zim'}]}
        self.assertEqual(assess(data,Path('/nonexistent'),{'kiwix':True},installed_ids={'archive'}),{})


if __name__=='__main__':unittest.main()
