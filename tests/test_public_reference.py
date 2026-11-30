import copy
import hashlib
import json
from contextlib import nullcontext
from pathlib import Path
from unittest.mock import patch
import unittest
from fastapi import FastAPI
import test_personal_reference as fixtures
from app.services import personal_reference as library
from app.routers import personal_reference as routes
from tools import publish_reference as public


class PublicReferenceTests(unittest.TestCase):
    def setUp(self):
        self.fixture=fixtures.PersonalReferenceTests();self.fixture.setUp();self.addCleanup(self.fixture.tearDown)
        config=self.fixture.managed();config['products'][0]['title']='Private kitchen location';config['products'][0]['identification']='Private serial and ownership notes';config['documents'][0]['applicability']='Private equipment association'
        self.fixture.approve(config);library.update(library.queue(True),lambda _:b'%PDF-publisher-fixture')
        self.root=self.fixture.root;self.mount=self.root/'media';self.mount.mkdir()
        self.live={'system':{'base_mount':str(self.mount)},'repositories':[{'id':'repairs','category':'content_sources','title':'Repairs'}],'assets':[]}
        self.status={'state':'idle'};self.queued=[]
    def preview(self):return library.public_preview('owner-guide','Maker F1 owner manual')
    def publish(self,token):
        def queue(text,revision):
            self.queued.append(json.loads(json.dumps(public.config.public(__import__('yaml').safe_load(text)))));self.status.update(id='fixture-job',state='queued');return {'id':'fixture-job'}
        with patch.object(public,'private_account',side_effect=lambda:nullcontext()),patch.object(Path,'is_mount',return_value=True),patch.object(public.config,'current',return_value=(b'current',self.live)),patch.object(public.config,'queue',side_effect=queue),patch.object(public.config,'status',side_effect=lambda:self.status),patch.object(public.subprocess,'run') as run:
            result=public.publish({'action':'publish_reference','token':token,'confirm_public':True})
            self.assertEqual(run.call_args.args[0],['/usr/bin/systemctl','start','--no-block','dataark-configuration-publish.service'])
            return result
    def test_preview_exposes_only_reviewed_public_fields_and_no_copy(self):
        result=self.preview();encoded=json.dumps(result)
        for value in ['Private kitchen location','Private serial','Private equipment association','owner-guide','products','identification']:self.assertNotIn(value,encoded)
        self.assertEqual(list(self.mount.iterdir()),[]);self.assertEqual(result['reference']['title'],'Maker F1 owner manual')
    def test_appliance_uploads_and_label_photos_can_be_library_references(self):
        with library.connect() as db:original=json.loads(db.execute('SELECT value FROM documents WHERE id=?',('owner-guide',)).fetchone()[0])
        for changes in [{'mode':'manual'},{'kind':'Equipment label photo'}]:
            with library.connect() as db:db.execute('UPDATE documents SET value=? WHERE id=?',(json.dumps({**original,**changes}),'owner-guide'))
            result=library.public_preview('owner-guide','A public title');self.assertEqual(result['reference']['title'],'A public title')
    def test_stale_preview_and_wrong_confirmation_cannot_publish(self):
        result=self.preview()
        with library.connect() as db:db.execute('UPDATE documents SET generation=generation+1')
        with self.assertRaises(ValueError):library.claim_public_preview(result['token'])
        with self.assertRaises(ValueError):public._publish({'action':'publish_reference','token':result['token'],'confirm_public':False})
        self.assertEqual(list(self.mount.iterdir()),[])
    def test_copy_enters_existing_public_manifest_and_keeps_private_original(self):
        before=library.document_path('owner-guide').read_bytes();result=self.publish(self.preview()['token'])
        self.assertEqual(result['state'],'queued');self.assertEqual(len(self.queued),1)
        asset=self.queued[0]['assets'][0];target=self.mount/asset['relative_path']
        self.assertEqual(target.read_bytes(),before);self.assertEqual(target.stat().st_mode&0o777,0o644)
        self.assertEqual(asset['repository_id'],'repairs');self.assertEqual(hashlib.sha256(before).hexdigest(),asset['expected_hash'])
        self.assertEqual(library.document_path('owner-guide').read_bytes(),before)
        for private_value in ['Private kitchen location','Private serial','Private equipment association','owner-guide']:self.assertNotIn(private_value,json.dumps(self.queued))
    def test_existing_public_edition_is_never_downgraded(self):
        plan=self.preview();self.live['assets']=[{**plan['reference'],'id':'existing','expected_hash':'f'*64}]
        with patch.object(public,'private_account',side_effect=lambda:nullcontext()),patch.object(public.config,'current',return_value=(b'current',self.live)):
            result=public.publish({'action':'publish_reference','token':plan['token'],'confirm_public':True})
        self.assertEqual(result['asset_id'],'existing');self.assertEqual(self.queued,[]);self.assertEqual(list(self.mount.iterdir()),[])
    def test_failed_queue_removes_only_new_public_copy(self):
        plan=self.preview()
        with patch.object(public,'private_account',side_effect=lambda:nullcontext()),patch.object(Path,'is_mount',return_value=True),patch.object(public.config,'current',return_value=(b'current',self.live)),patch.object(public.config,'queue',side_effect=ValueError('Unpublished configuration edits')),patch.object(public.config,'status',return_value={'state':'error'}):
            with self.assertRaisesRegex(ValueError,'Unpublished'):public.publish({'action':'publish_reference','token':plan['token'],'confirm_public':True})
        self.assertEqual(list(self.mount.rglob('*.pdf')),[]);self.assertTrue(library.document_path('owner-guide').is_file())
    def test_http_boundary_requires_auth_origin_and_explicit_confirmation(self):
        app=FastAPI();app.include_router(routes.router);client=fixtures.ASGIClient(app)
        with patch.object(routes,'authorized',return_value=False):
            for path in ['/public-preview','/publish-reference']:self.assertEqual(client.post('/personal-reference'+path,json={}).status_code,401)
        with patch.object(routes,'authorized',return_value=True):
            self.assertEqual(client.post('/personal-reference/public-preview',headers={'origin':'https://other.example'},json={'document':'owner-guide','title':'Guide'}).status_code,403)
            r=client.post('/personal-reference/public-preview',json={'document':'owner-guide','title':'Public guide'});self.assertEqual(r.status_code,200);self.assertEqual(r.headers['cache-control'],'no-store')
            self.assertEqual(client.post('/personal-reference/publish-reference',json={'token':json.loads(r.content)['token'],'confirm_public':False}).status_code,400)
    def test_private_parser_runs_as_admin_and_restores_privileges(self):
        from types import SimpleNamespace
        with patch.object(public.os,'geteuid',return_value=0),patch.object(public.pwd,'getpwnam',return_value=SimpleNamespace(pw_uid=1000)),patch.object(public.os,'seteuid') as switch:
            with public.private_account():pass
        self.assertEqual([call.args for call in switch.call_args_list],[(1000,),(0,)])

    def test_registered_photo_has_a_local_only_recovery_record(self):
        from tools import content_profile as recovery
        plan=self.preview();result=self.publish(plan['token']);asset=self.queued[0]['assets'][0];asset.pop('download_url');asset.pop('online_url')
        recipe=self.root/'content.yaml';recipe.write_text('schema: 1\nreserve_gib: 1\narchives: []\ndirect_files: []\nmap_files: []\nrecipes: []\n')
        recovery.sync_reference_recipe(recipe,{'assets':[asset]},self.mount);value=recovery.read(recipe);recovery.validate(value)
        record=value['direct_files'][0];self.assertTrue(record['local_only']);self.assertEqual(record['sha256'],asset['expected_hash'])
        with patch.object(recovery.subprocess,'run') as network:
            self.assertIn('present',recovery.download(record,self.mount,value,verify_existing=True));network.assert_not_called()
        (self.mount/record['path']).unlink()
        with patch.object(recovery.subprocess,'run') as network:
            with self.assertRaisesRegex(ValueError,'Restore its file'):recovery.download(record,self.mount,value)
            network.assert_not_called()
        bad=copy.deepcopy(value);bad['direct_files'][0]['url']='https://manufacturer.example/private'
        with self.assertRaises(ValueError):recovery.validate(bad)

    def test_public_url_with_access_token_is_not_published(self):
        with library.connect() as db:
            spec=json.loads(db.execute('SELECT value FROM documents').fetchone()[0]);spec['url']='https://manufacturer.example/manual.pdf?token=private';db.execute('UPDATE documents SET value=?',(json.dumps(spec),))
        with self.assertRaisesRegex(ValueError,'access tokens'):self.preview()


if __name__=='__main__':unittest.main()
