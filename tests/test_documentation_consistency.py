import tempfile,unittest
from pathlib import Path
from tools.public_downloads import refresh_guide_count
class PublicationConsistency(unittest.TestCase):
    def test_counts_are_derived_and_unrelated_numbers_preserved(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder)/'repo';web=Path(folder)/'website';(root/'docs').mkdir(parents=True);(web/'assets').mkdir(parents=True)
            for name in ['one','two','three']:(root/'docs'/str(name+'.md')).write_text('# Guide')
            (web/'index.html').write_text('Explore 98 guides. 24 collections. 1,401 archives.')
            (web/'assets/data-ark-handbook-cover.svg').write_text('<svg><text>98 guides, available online and on the Ark.</text></svg>')
            self.assertEqual(refresh_guide_count(root,web),3)
            self.assertEqual((web/'index.html').read_text(),'Explore 3 guides. 24 collections. 1,401 archives.')
            self.assertIn('>3 guides, available',(web/'assets/data-ark-handbook-cover.svg').read_text())
    def test_regenerated_dashboard_keeps_power_and_remote_controls(self):
        root=Path(__file__).resolve().parents[1];text=(root/'app/templates/index.html').read_text(encoding='utf-8')
        self.assertIn('assets/js/power-controls.js',text);self.assertIn('assets/js/remote-access.js',text)
        self.assertLess(text.index('assets/js/remote-access.js'),text.index('assets/js/status-help.js'))
    def test_openapi_includes_remote_controls(self):
        import json
        root=Path(__file__).resolve().parents[1];schema=json.loads((root/'docs/30-Developer/api/openapi.json').read_text(encoding='utf-8'))
        for path in ['/system/remote-access','/system/remote-access/capability','/system/remote-access/indicator']:self.assertIn(path,schema['paths'])

    def test_quick_start_remote_access_is_optional_and_host_scoped(self):
        from app.services.welcome_guides import channels,render
        for channel in channels():
            text=render(channel)
            if channel=='docker':self.assertIn('Optional private remote access is configured on the Docker host.',text)
            else:self.assertIn('For optional access away from home',text)
            self.assertIn('No online activation',text)


    def test_dialog_pages_load_shared_window_controls(self):
        root=Path(__file__).resolve().parents[1]
        for page in (root/'app/static').rglob('*.html'):
            text=page.read_text(encoding='utf-8-sig')
            if 'ark-dialogs.css' in text:self.assertIn('dialog-windows.js',text,str(page))
