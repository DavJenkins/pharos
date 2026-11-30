import copy
import asyncio
import hashlib
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from urllib.error import HTTPError
import zipfile
from fastapi import FastAPI
from types import SimpleNamespace
from app.services import personal_reference as references
from app.routers import personal_reference as routes


class ASGIClient:
    """Minimal ASGI transport; no optional HTTP client dependency is required."""
    def __init__(self,app):self.app=app
    def get(self,url,**kwargs):return self.send('GET',url,**kwargs)
    def post(self,url,**kwargs):return self.send('POST',url,**kwargs)
    def send(self,method,url,headers=None,json=None,content=None):
        async def request():
            encoded=(content or b'') if json is None else __import__('json').dumps(json).encode()
            values={'host':'testserver',**(headers or {})}
            if json is not None:values.setdefault('content-type','application/json')
            scope={'type':'http','asgi':{'version':'3.0','spec_version':'2.4'},'http_version':'1.1','method':method,'scheme':'http','path':url,'raw_path':url.encode(),'query_string':b'','root_path':'','headers':[(k.encode(),v.encode()) for k,v in values.items()],'client':('127.0.0.1',1),'server':('testserver',80)}
            messages=[];sent=False
            async def receive():
                nonlocal sent
                if not sent:sent=True;return {'type':'http.request','body':encoded,'more_body':False}
                await asyncio.Event().wait()
            async def send(message):messages.append(message)
            await self.app(scope,receive,send)
            head=next(x for x in messages if x['type']=='http.response.start')
            return SimpleNamespace(status_code=head['status'],headers={k.decode():v.decode() for k,v in head['headers']},content=b''.join(x.get('body',b'') for x in messages if x['type']=='http.response.body'))
        return asyncio.run(request())


class PersonalReferenceTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.root=Path(self.temp.name)
        self.store=patch.object(references,'STORE',self.root/'private');self.store.start()
        self.pdf=patch.object(references,'validate_pdf');self.pdf.start()
        self.events=patch.object(references,'notify');self.events.start()
        references.initialize()
        self.config={'schema':1,'products':[{'id':'freezer','title':'Home freezer','category':'Kitchen','manufacturer':'Maker','model':'F1'}],
                     'documents':[{'id':'owner-guide','title':'Owner guide','products':['freezer'],'mode':'manual'}]}

    def tearDown(self):
        self.events.stop();self.pdf.stop();self.store.stop();self.temp.cleanup()

    def approve(self,config=None):
        p=references.preview(config or self.config);references.approve(p['token'])

    def managed(self):
        config=copy.deepcopy(self.config)
        config['documents'][0].update(mode='managed',url='https://manufacturer.example/manual.pdf',validation_text=['F1'],applicability='Manufacturer F1 model page links this document')
        return config

    def test_preview_has_no_acquisition_or_registration_side_effects(self):
        with patch.object(references,'publisher_fetch',side_effect=AssertionError('Network activity')):
            p=references.preview(self.managed())
        self.assertIn('token',p);self.assertEqual(references.snapshot()['documents'],[])

    def test_untrusted_configuration_and_private_sources_are_rejected(self):
        for mutate in (lambda c:c.update(command='touch /tmp/no'),lambda c:c['documents'][0].update(url='http://example.com/x'),lambda c:c['documents'][0].update(url='https://127.0.0.1/x'),lambda c:c['products'][0].update(id='../x'),lambda c:c['documents'][0].update(visibility='public')):
            value=self.managed();mutate(value)
            with self.assertRaises(ValueError):references.preview(value)

    def test_stale_approval_and_replay_are_rejected(self):
        first=references.preview(self.config);second=references.preview(self.config)
        references.approve(first['token'])
        for token in (first['token'],second['token']):
            with self.assertRaises(ValueError):references.approve(token)

    def test_manual_files_are_never_auto_replaced_and_versions_remain_accessible(self):
        self.approve();old=references.upload('owner-guide',b'%PDF-first')['sha256'];new=references.upload('owner-guide',b'%PDF-second')['sha256']
        job=references.queue(True);self.assertEqual(job['documents'],[])
        references.update(job,lambda _:self.fail('Manual PDF was fetched'))
        self.assertEqual(references.document_path('owner-guide').read_bytes(),b'%PDF-second')
        self.assertEqual(references.document_path('owner-guide',old).read_bytes(),b'%PDF-first')
        with self.assertRaises(ValueError):references.approve(references.preview(self.managed())['token'])
        self.assertEqual(len(references.snapshot()['documents'][0]['versions']),2)
        self.assertNotEqual(old,new)

    def test_managed_update_retains_previous_and_failed_download_keeps_current(self):
        self.approve(self.managed())
        references.update(references.queue(True),lambda _:b'%PDF-first')
        first=references.snapshot()['documents'][0]['sha256']
        references.update(references.queue(True),lambda _:b'%PDF-second')
        current=references.snapshot()['documents'][0]['sha256']
        def fail(_):raise HTTPError('https://manufacturer.example/manual.pdf',503,'Unavailable',{},io.BytesIO(b''))
        references.update(references.queue(True),fail)
        row=references.snapshot()['documents'][0]
        self.assertEqual(row['sha256'],current);self.assertTrue(row['available']);self.assertEqual(row['status'],'attention')
        self.assertEqual(references.document_path('owner-guide',first).read_bytes(),b'%PDF-first')

    def test_concurrent_settings_change_cannot_install_a_stale_candidate(self):
        self.approve(self.managed())
        def fetch(_):
            config=self.managed();config['documents'][0]['url']='https://manufacturer.example/new.pdf';self.approve(config)
            return b'%PDF-stale'
        references.update(references.queue(True),fetch)
        self.assertFalse(references.snapshot()['documents'][0]['available'])

    def test_job_cannot_be_run_twice_and_progress_is_bounded(self):
        self.approve(self.managed());job=references.queue(True)
        with self.assertRaises(ValueError):references.queue(True)
        references.update(job,lambda _:b'%PDF-finished')
        with self.assertRaises(ValueError):references.update(job,lambda _:self.fail('Duplicate job'))
        status=references.snapshot()['job'];self.assertEqual((status['state'],status['done'],status['total']),('complete',1,1))

    def test_shared_documents_deduplicate_and_pending_products_do_not_block(self):
        config=copy.deepcopy(self.config);config['products'].append({'id':'garage-freezer','title':'Garage freezer','category':'Garage','identification':'Model pending'})
        config['documents'][0]['products'].append('garage-freezer');self.approve(config);references.upload('owner-guide',b'%PDF-shared')
        self.assertEqual(len(references.snapshot()['products']),2);self.assertEqual(len(list((references.STORE/'documents').glob('*.pdf'))),1)

    def test_backup_restore_is_private_complete_offline_and_additive(self):
        self.approve();references.upload('owner-guide',b'%PDF-v1');backup=references.backup(self.root/'private.zip')
        self.assertEqual(backup.stat().st_mode & 0o777,0o600)
        original=references.STORE
        with patch.object(references,'STORE',self.root/'restored'):
            references.initialize()
            with patch.object(references,'publisher_fetch',side_effect=AssertionError('Restore network access')):references.restore(backup)
            self.assertEqual(references.document_path('owner-guide').read_bytes(),b'%PDF-v1')
            references.upload('owner-guide',b'%PDF-newer');references.restore(backup)
            self.assertEqual(references.document_path('owner-guide').read_bytes(),b'%PDF-newer')
        self.assertEqual(references.STORE,original)

    def test_corrupt_or_traversing_backup_does_not_change_configuration(self):
        self.approve();references.upload('owner-guide',b'%PDF-valid');original=references.backup(self.root/'original.zip')
        for mode in ('traversal','corrupt'):
            bad=self.root/(mode+'.zip')
            with zipfile.ZipFile(original) as z,zipfile.ZipFile(bad,'w') as out:
                for name in z.namelist():out.writestr(name,b'%PDF-corrupt' if mode=='corrupt' and name.endswith('.pdf') else z.read(name))
                if mode=='traversal':out.writestr('../escape.pdf',b'%PDF-escape')
            with self.assertRaises(ValueError):references.restore(bad)
            self.assertEqual(references.document_path('owner-guide').read_bytes(),b'%PDF-valid')

    def test_public_reference_reading_and_authenticated_changes(self):
        app=FastAPI();app.include_router(routes.router);client=ASGIClient(app)
        self.approve();references.upload('owner-guide',b'%PDF-private')
        with patch.object(routes,'authorized',return_value=False):
            self.assertEqual(client.get('/personal-reference').status_code,200)
            self.assertEqual(client.get('/personal-reference/documents/owner-guide').content,b'%PDF-private')
            for method,url in [('get','/configuration'),('post','/backup'),('post','/preview'),('post','/restore'),('post','/update')]:
                self.assertEqual(getattr(client,method)('/personal-reference'+url).status_code,401)
        with patch.object(routes,'authorized',return_value=True):
            response=client.get('/personal-reference');self.assertEqual(response.headers['cache-control'],'no-store')
            response=client.get('/personal-reference/documents/owner-guide');self.assertEqual(response.content,b'%PDF-private');self.assertEqual(response.headers['cache-control'],'no-store')
            self.assertEqual(client.post('/personal-reference/preview',headers={'origin':'https://other.example','content-type':'application/json'},json=self.config).status_code,403)

    def test_publisher_dns_private_addresses_are_rejected_before_fetch(self):
        with patch.object(references.socket,'getaddrinfo',return_value=[(2,1,6,'',('192.168.40.1',443))]):
            with self.assertRaisesRegex(ValueError,'private network'):references.publisher_fetch('https://manufacturer.example/manual.pdf')

    def test_approval_automatically_acquires_managed_documents(self):
        app=FastAPI();app.include_router(routes.router);client=ASGIClient(app)
        def update(job):references._update(job,lambda _:b'%PDF-approved')
        with patch.object(routes,'authorized',return_value=True),patch.object(references,'update',side_effect=update):
            response=client.post('/personal-reference/preview',json=self.managed())
            token=json.loads(response.content)['token']
            response=client.post('/personal-reference/approve',json={'token':token})
            self.assertEqual(response.status_code,200)
            self.assertEqual(references.document_path('owner-guide').read_bytes(),b'%PDF-approved')
            self.assertEqual(references.snapshot()['job']['state'],'complete')

    def test_configuration_is_self_documenting_and_private_backup_http_cleans_up(self):
        self.approve();references.upload('owner-guide',b'%PDF-private')
        app=FastAPI();app.include_router(routes.router);client=ASGIClient(app)
        with patch.object(routes,'authorized',return_value=True):
            config=json.loads(client.get('/personal-reference/configuration').content)
            self.assertEqual(config['$schema'],'/assets/schemas/personal-reference.schema.json');self.assertTrue(config['description'])
            response=client.post('/personal-reference/backup',json={})
            self.assertEqual(response.status_code,200)
            with zipfile.ZipFile(io.BytesIO(response.content)) as archive:self.assertIn('catalogue.json',archive.namelist())
            self.assertEqual(list(references.STORE.glob('.reference-backup-*')),[])

    def test_http_manual_upload_and_explicit_private_restore(self):
        self.approve();app=FastAPI();app.include_router(routes.router);client=ASGIClient(app)
        with patch.object(routes,'authorized',return_value=True):
            response=client.post('/personal-reference/documents/owner-guide',headers={'content-type':'application/pdf'},content=b'%PDF-upload')
            self.assertEqual(response.status_code,200)
            backup=client.post('/personal-reference/backup',json={}).content
            response=client.post('/personal-reference/restore',headers={'content-type':'application/zip'},content=backup)
            self.assertEqual(response.status_code,400)
            with patch.object(references,'STORE',self.root/'http-restored'):
                references.initialize()
                response=client.post('/personal-reference/restore',headers={'content-type':'application/zip','x-dataark-confirm':'RESTORE'},content=backup)
                self.assertEqual(response.status_code,200)
                self.assertEqual(references.document_path('owner-guide').read_bytes(),b'%PDF-upload')

    def test_http_rejects_malformed_configuration_and_unsupported_content(self):
        app=FastAPI();app.include_router(routes.router);client=ASGIClient(app)
        with patch.object(routes,'authorized',return_value=True):
            self.assertEqual(client.post('/personal-reference/preview',headers={'content-type':'application/json'},content=b'{broken').status_code,400)
            self.assertEqual(client.post('/personal-reference/preview',headers={'content-type':'text/plain'},content=b'{}').status_code,415)
            self.assertEqual(client.post('/personal-reference/approve',json={'token':'unknown'}).status_code,400)


    def label_bytes(self):
        from PIL import Image
        out=io.BytesIO();image=Image.new('RGB',(300,180),'white');image.save(out,format='PNG');return out.getvalue()

    def test_label_photo_is_private_versioned_pdf_and_survives_offline_backup(self):
        self.approve()
        with patch.object(references.shutil,'which',return_value=None):result=references.label_photo('freezer',self.label_bytes())
        self.assertFalse(result['ocr_available']);self.assertTrue(references.document_path(result['document']).read_bytes().startswith(b'%PDF-'))
        with patch.object(references.shutil,'which',return_value='/usr/bin/tesseract'),patch.object(references.subprocess,'check_output',return_value=b'MODEL NO: ABC1234\nSERIAL: private'):
            result=references.label_photo('freezer',self.label_bytes())
        self.assertEqual(result['suggested_model'],'ABC1234')
        self.assertNotIn('text',references.snapshot()['products'][0]);self.assertEqual(references.snapshot()['products'][0]['model'],'F1')
        archive=references.backup(self.root/'labels.zip')
        with patch.object(references,'STORE',self.root/'labels-restored'):
            references.initialize()
            with patch.object(references,'publisher_fetch',side_effect=AssertionError('Offline restore made a request')):references.restore(archive)
            self.assertTrue(references.document_path(result['document']).read_bytes().startswith(b'%PDF-'))
        self.assertEqual(list(references.STORE.glob('.label-*')),[])

    def test_label_rejects_untrusted_images_and_unknown_products(self):
        self.approve()
        for data in [b'<svg></svg>',b'not a photo',b'x'*(12*1024**2+1)]:
            with self.assertRaises(ValueError):references.label_photo('freezer',data)
        with self.assertRaises(ValueError):references.label_photo('missing',self.label_bytes())
        self.assertEqual(len(references.snapshot()['documents']),1)

    def test_label_ocr_failure_keeps_photo_and_does_not_change_model(self):
        self.approve()
        with patch.object(references.shutil,'which',return_value='/usr/bin/tesseract'),patch.object(references.subprocess,'check_output',side_effect=references.subprocess.TimeoutExpired('tesseract',25)):
            result=references.label_photo('freezer',self.label_bytes())
        self.assertEqual(result['suggested_model'],'');self.assertTrue(references.document_path(result['document']).is_file())
        self.assertEqual(references.snapshot()['products'][0]['model'],'F1')

    def test_pdf_inspection_is_explicit_bounded_and_does_not_register(self):
        self.approve();before=references.snapshot()
        with patch.object(references,'publisher_fetch',return_value=b'%PDF-fixture') as fetch,patch.object(references.subprocess,'check_output',return_value=b'Maker Owner guide Model F1') as extract:
            result=references.inspect_manual('freezer','https://manufacturer.example/manual.pdf','F1')
            self.assertTrue(result['matched']);fetch.assert_called_once();self.assertEqual(extract.call_args.kwargs['timeout'],20)
            self.assertFalse(references.inspect_manual('freezer','https://manufacturer.example/manual.pdf','F2')['matched'])
        self.assertEqual(references.snapshot(),before);self.assertEqual(list(references.STORE.glob('.inspect-*')),[])

    def test_label_and_inspection_http_require_authorization_and_origin(self):
        self.approve();app=FastAPI();app.include_router(routes.router);client=ASGIClient(app)
        with patch.object(routes,'authorized',return_value=False):
            self.assertEqual(client.post('/personal-reference/equipment/freezer/label',headers={'content-type':'image/png'},content=self.label_bytes()).status_code,401)
            self.assertEqual(client.post('/personal-reference/inspect-manual',json={}).status_code,401)
        with patch.object(routes,'authorized',return_value=True),patch.object(references.shutil,'which',return_value=None):
            self.assertEqual(client.post('/personal-reference/equipment/freezer/label',headers={'content-type':'image/png','origin':'https://elsewhere.example'},content=self.label_bytes()).status_code,403)
            self.assertEqual(client.post('/personal-reference/equipment/freezer/label',headers={'content-type':'image/svg+xml'},content=b'<svg/>').status_code,415)
            self.assertEqual(client.post('/personal-reference/equipment/freezer/label',headers={'content-type':'image/png'},content=self.label_bytes()).status_code,200)
            self.assertEqual(client.post('/personal-reference/inspect-manual',json={'command':'bad'}).status_code,400)


    def test_manufacturer_page_suggests_safe_pdf_links_without_following_them(self):
        html=b'<a href="/manual.pdf">Owner guide</a><a href="/manual.pdf">Duplicate</a><a href="https://127.0.0.1/private.pdf">private</a><a href="javascript:bad.pdf">bad</a><a href="/not-pdf">Page</a>'
        with patch.object(references,'publisher_fetch',return_value=html) as fetch:
            result=references.manual_candidates('https://manufacturer.example/product')
        fetch.assert_called_once();self.assertEqual(result['candidates'],[{'url':'https://manufacturer.example/manual.pdf','title':'Owner guide'}]);self.assertEqual(references.snapshot()['products'],[])
        with patch.object(references,'publisher_fetch',return_value=b'x'*(2*1024**2+1)):
            with self.assertRaises(ValueError):references.manual_candidates('https://manufacturer.example/product')

    def test_discovery_http_is_private_and_rejects_unexpected_fields(self):
        app=FastAPI();app.include_router(routes.router);client=ASGIClient(app)
        with patch.object(routes,'authorized',return_value=False):self.assertEqual(client.post('/personal-reference/manual-candidates',json={}).status_code,401)
        with patch.object(routes,'authorized',return_value=True):self.assertEqual(client.post('/personal-reference/manual-candidates',json={'url':'https://manufacturer.example','extra':True}).status_code,400)


if __name__=='__main__':unittest.main()
