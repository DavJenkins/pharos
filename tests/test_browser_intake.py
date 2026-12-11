import hashlib
import json
import time
import unittest
from unittest.mock import patch
from pathlib import Path
from fastapi import FastAPI
import test_public_reference as fixtures
from app.services import browser_intake as intake, personal_reference as refs
from app.routers import personal_reference as routes
from tools import publish_reference as publisher

class BrowserIntakeTests(unittest.TestCase):
    def setUp(self):
        self.fixture=fixtures.PublicReferenceTests();self.fixture.setUp();self.addCleanup(self.fixture.doCleanups)
        self.live=self.fixture.live
        self.config=patch.object(intake.configuration,'current',return_value=(b'current',self.live));self.config.start();self.addCleanup(self.config.stop)
    def stage(self):return intake.stage(b'%PDF-selected','https://publisher.example/guide.pdf','Useful guide')
    def preview(self):return intake.preview(self.stage()['intake_id'],'Reviewed title','repairs')
    def test_capture_only_stages_and_preserves_provenance(self):
        result=self.stage();self.assertTrue(result['ok']);self.assertEqual(self.live['assets'],[])
        row=intake.snapshot()['items'][0];self.assertEqual(row['source_url'],'https://publisher.example/guide.pdf');self.assertEqual(row['sha256'],hashlib.sha256(b'%PDF-selected').hexdigest());self.assertGreater(row['retrieved_at'],0)
        self.assertEqual(list(self.fixture.mount.iterdir()),[])
    def test_review_publishes_through_existing_configuration_queue(self):
        result=self.fixture.publish(self.preview()['token']);self.assertEqual(result['state'],'queued')
        asset=self.fixture.queued[0]['assets'][0];self.assertEqual(asset['title'],'Reviewed title');self.assertEqual(asset['repository_id'],'repairs');self.assertNotIn('download_url',asset);self.assertIn('Source: https://publisher.example/guide.pdf',asset['source_note']);self.assertEqual(intake.snapshot()['items'],[])
        self.assertEqual((self.fixture.mount/asset['relative_path']).read_bytes(),b'%PDF-selected')
    def test_other_collection_selected_and_no_repairs_collection_created(self):
        self.live['repositories']=[{'id':'education','category':'content_sources','title':'Education'}]
        plan=intake.preview(self.stage()['intake_id'],'Book','education');self.fixture.publish(plan['token'])
        self.assertEqual(self.fixture.queued[0]['assets'][0]['repository_id'],'education');self.assertEqual(len(self.fixture.queued[0]['repositories']),1)
    def test_destination_change_rejected_before_writing(self):
        plan=self.preview();self.live['repositories']=[]
        with self.assertRaisesRegex(ValueError,'collection changed'):self.fixture.publish(plan['token'])
        self.assertEqual(list(self.fixture.mount.iterdir()),[])
    def test_unknown_collection_rejected(self):
        with self.assertRaises(ValueError):intake.preview(self.stage()['intake_id'],'Guide','../../elsewhere')
    def test_tampering_and_discard_invalidate_preview(self):
        result=self.stage();plan=intake.preview(result['intake_id'],'Guide','repairs');intake.path(result['intake_id']).write_bytes(b'%PDF-altered')
        with self.assertRaisesRegex(ValueError,'changed'):refs.claim_public_preview(plan['token'])
        intake.discard(result['intake_id'])
        with self.assertRaises(ValueError):refs.claim_public_preview(plan['token'])
    def test_expired_stage_is_removed_and_cannot_publish(self):
        result=self.stage();plan=intake.preview(result['intake_id'],'Guide','repairs')
        with refs.connect() as db:db.execute('UPDATE browser_intake SET created=?',(time.time()-intake.TTL-1,))
        self.assertEqual(intake.snapshot()['items'],[]);self.assertFalse(intake.path(result['intake_id']).exists())
        with self.assertRaises(ValueError):refs.claim_public_preview(plan['token'])
    def test_quota_and_invalid_pdf_do_not_publish(self):
        with patch.object(intake,'MAX_FILES',1):
            self.stage()
            with self.assertRaisesRegex(ValueError,'full'):self.stage()
        with patch.object(refs,'validate_pdf',side_effect=ValueError('Invalid PDF')):
            with self.assertRaises(ValueError):self.stage()
        self.assertEqual(len(intake.snapshot()['items']),1)
    def test_storage_reserve_checked_before_stage(self):
        from types import SimpleNamespace
        with patch('shutil.disk_usage',return_value=SimpleNamespace(free=1)):
            with self.assertRaisesRegex(ValueError,'storage'):self.stage()
        self.assertEqual(intake.snapshot()['items'],[])
    def test_private_and_credential_bearing_sources_rejected(self):
        for source in ['http://publisher.example/a.pdf','https://127.0.0.1/a','https://user:pass@publisher.example/a','https://publisher.example/a?token=secret','https://publisher.example/a#secret']:
            with self.subTest(source=source),self.assertRaises(ValueError):intake.stage(b'%PDF-',source,'Title')
    def test_path_traversal_rejected(self):
        with self.assertRaises(ValueError):intake.path('../x')
    def test_http_auth_origin_and_review_required(self):
        app=FastAPI();app.include_router(routes.router);client=fixtures.fixtures.ASGIClient(app)
        with patch.object(routes,'authorized',return_value=False):
            self.assertEqual(client.get('/personal-reference/intake').status_code,401)
            self.assertEqual(client.post('/personal-reference/intake/invalid/preview',json={}).status_code,401)
        with patch.object(routes,'authorized',return_value=True):
            self.assertEqual(client.get('/personal-reference/intake',headers={'origin':'https://other.example'}).status_code,403)
            response=client.get('/personal-reference/intake');self.assertEqual(response.status_code,200);self.assertEqual(response.headers['cache-control'],'no-store')
            self.assertEqual(client.post('/personal-reference/intake/invalid/preview',json={}).status_code,400)
            self.assertEqual(client.post('/personal-reference/publish-reference',json={'token':'x','confirm_public':False}).status_code,400)
    def test_local_only_recovery_recipe(self):
        from tools import content_profile as recovery
        self.fixture.publish(self.preview()['token']);asset=self.fixture.queued[0]['assets'][0]
        recipe=self.fixture.root/'content.yaml';recipe.write_text('schema: 1\nreserve_gib: 1\narchives: []\ndirect_files: []\nmap_files: []\nrecipes: []\n')
        recovery.sync_reference_recipe(recipe,{'assets':[asset]},self.fixture.mount);value=recovery.read(recipe);recovery.validate(value)
        self.assertTrue(value['direct_files'][0]['local_only'])
        with patch.object(recovery.subprocess,'run') as network:
            self.assertIn('present',recovery.download(value['direct_files'][0],self.fixture.mount,value,verify_existing=True));network.assert_not_called()

    def test_existing_identical_reference_finishes_intake_without_replacing(self):
        plan=self.preview();self.live['assets']=[plan['reference']]
        from contextlib import nullcontext
        with patch.object(publisher,'private_account',side_effect=lambda:nullcontext()),patch.object(publisher.subprocess,'run') as run:
            result=publisher.publish({'action':'publish_reference','token':plan['token'],'confirm_public':True});run.assert_not_called()
        self.assertEqual(result['asset_id'],plan['reference']['id']);self.assertEqual(self.fixture.queued,[]);self.assertEqual(intake.snapshot()['items'],[])
    def test_reviewed_path_cannot_escape_fixed_reference_folder(self):
        plan=self.preview()
        with refs.connect() as db:
            row=db.execute('SELECT value FROM public_previews WHERE token=?',(plan['token'],)).fetchone();value=json.loads(row['value']);value['asset']['relative_path']='elsewhere/file.pdf';db.execute('UPDATE public_previews SET value=? WHERE token=?',(json.dumps(value),plan['token']))
        with self.assertRaisesRegex(ValueError,'destination'):self.fixture.publish(plan['token'])
        self.assertEqual(list(self.fixture.mount.iterdir()),[])

    def test_intake_page_and_service_are_in_signed_update_scope(self):
        from tools.software_update import allowed
        for name in ['web/add-to-ark.html','source/app/static/add-to-ark.html','source/app/services/browser_intake.py','web/assets/js/browser-intake.js']:
            self.assertTrue(allowed(name),name)
        self.assertFalse(allowed('web/../other.html'))
