import contextlib
import fcntl
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from app.services import library_activity, publisher_review
from tools import publisher_review as worker


class AutomaticUpdateFlow(unittest.TestCase):
    def setUp(self):
        for target in ('tools.dej_offerings.maintain','tools.publisher_link_repair.process_pending'):
            p=patch(target);p.start();self.addCleanup(p.stop)
        for name in ('scheduler_note','flush_source_profile'):
            p=patch.object(worker,name);p.start();self.addCleanup(p.stop)

    def test_normal_documents_are_eligible_but_packages_are_not(self):
        record={'status':'changed','pending_change':True,'fingerprint':'new'}
        for suffix in ('.pdf','.html'):
            self.assertTrue(worker.automatic_candidate('document','https://publisher.example/document',record,{'relative_path':'manual'+suffix}))
        for suffix in ('.apk','.exe','.zip','.sh'):
            self.assertFalse(worker.automatic_candidate('package','https://publisher.example/file',record,{'relative_path':'file'+suffix}))
        self.assertFalse(worker.automatic_candidate('document','http://publisher.example/file',record,{'relative_path':'file.pdf'}))
        self.assertFalse(worker.automatic_candidate('document','https://publisher.example/file',dict(record,pending_change=False),{'relative_path':'file.pdf'}))

    def test_map_requires_exact_dated_official_source(self):
        candidate={'kind':'map_extraction','edition':'2026-11-26','archive_url':'https://build.protomaps.com/20261126.pmtiles'}
        record={'pending_change':True,'edition_discovery':{'candidate':candidate}}
        self.assertTrue(worker.automatic_candidate('osm-massachusetts','https://build.protomaps.com/20261103.pmtiles',record))
        candidate['archive_url']='https://other.example/20261126.pmtiles'
        self.assertFalse(worker.automatic_candidate('osm-massachusetts','https://build.protomaps.com/20261103.pmtiles',record))

    def test_busy_scheduled_attempt_exits_without_failed_job(self):
        with patch.object(worker.checks,'settings',return_value={'enabled':True}),patch.object(worker,'locked',side_effect=worker.PublisherBusy('busy')),patch.object(worker,'save') as save,patch.object(worker,'worker') as run:
            worker.automatic()
            save.assert_not_called();run.assert_not_called()

    def test_ready_candidate_is_reused_without_another_download(self):
        asset={'id':'manual','relative_path':'manual.pdf','download_url':'https://publisher.example/file'};record={'status':'changed','pending_change':True,'fingerprint':'new'}
        old={'state':'ready','job':'a'*32,'asset_id':'manual','revision':worker.revision(record),'installed_version':[12,34],'files':[]}
        with patch.object(worker.checks,'read',return_value={'sources':{'https://publisher.example/file':record}}),patch.object(worker.checks,'settings',return_value={'enabled':True}),patch.object(worker,'locked',return_value=contextlib.nullcontext()),patch.object(worker,'load_manifest',return_value={'assets':[asset]}),patch.object(worker,'asset_record',return_value=({},asset,Path('/media'),Path('/media/manual.pdf'),'https://publisher.example/file',record)),patch.object(publisher_review,'status',return_value=old),patch.object(worker,'file_version',return_value=[12,34]),patch.object(worker,'save') as save,patch.object(worker,'worker') as run:
            worker.automatic()
            value=save.call_args.args[1]
            self.assertEqual(value['state'],'installing');self.assertTrue(value['automatic']);self.assertEqual(value['job'],old['job']);run.assert_called_once_with('manual',old['job'])

    def test_real_lock_disables_management_and_unlock_restores_it(self):
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'lock';path.touch()
            with patch.object(library_activity,'LOCKS',(path,)),patch.object(publisher_review,'active_progress',return_value={'state':'downloading','job_state':'preparing','asset':'Map','percent':25}),patch.object(library_activity,'read',return_value={}):
                with path.open('rb') as held:
                    fcntl.flock(held,fcntl.LOCK_EX|fcntl.LOCK_NB)
                    value=library_activity.snapshot();self.assertTrue(value['busy']);self.assertEqual(value['progress']['percent'],25)
                self.assertFalse(library_activity.snapshot()['busy'])

    def test_active_work_wins_over_a_newer_failed_record(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder)
            running={'asset_id':'map','state':'preparing','job':'a'*32,'updated_at':10,'title':'Map','telemetry':{'percent':76}}
            failed={'asset_id':'other','state':'failed','job':'b'*32,'updated_at':20,'title':'Other'}
            for value in (running,failed):(root/(value['asset_id']+'.json')).write_text(json.dumps(value))
            with patch.object(publisher_review,'STATE',root),patch.object(publisher_review,'status',side_effect=lambda key:running if key=='map' else failed):
                value=publisher_review.active_progress();self.assertEqual(value['asset_id'],'map');self.assertEqual(value['percent'],76)

    def test_identical_text_does_not_discard_changed_diagrams(self):
        value={'kind':'document','installed_hash':'old','files':[{'sha256':'new'}],'identical':True}
        self.assertEqual(worker.automatic_decision(value),'install')
        value['files'][0]['sha256']='old'
        self.assertEqual(worker.automatic_decision(value),'keep')
        value['edition']={'edition':'2027'}
        self.assertEqual(worker.automatic_decision(value),'install')

    def test_api_rejects_conflicting_change_before_authentication_prompt(self):
        import asyncio
        from app.routers.library import mutation
        from fastapi import HTTPException
        with patch.object(library_activity,'snapshot',return_value={'busy':True}),patch('app.routers.library.check_password') as auth:
            with self.assertRaises(HTTPException) as caught:asyncio.run(mutation(None,'remove'))
            self.assertEqual(caught.exception.status_code,409);auth.assert_not_called()

    def test_large_unchanged_library_validates_manifest_once(self):
        assets=[{'id':str(i),'relative_path':str(i)+'.pdf','download_url':'https://publisher.example/'+str(i)} for i in range(1400)]
        with patch.object(worker.checks,'settings',return_value={'enabled':True}),patch.object(worker.checks,'read',return_value={'sources':{}}) as read,patch.object(worker,'locked',return_value=contextlib.nullcontext()),patch.object(worker,'load_manifest',return_value={'assets':assets}) as load,patch.object(worker,'asset_record') as record:
            worker.automatic()
            load.assert_called_once();record.assert_not_called();read.assert_called_once()


    def test_new_dated_edition_is_eligible_when_previous_year_is_unchanged(self):
        record={'status':'unchanged','pending_change':False,'fingerprint':'old-year',
                'edition_discovery':{'candidate':{'edition':'2026','sha256':'a'*64}}}
        asset={'id':'forms-f1040-2025','relative_path':'forms/f1040--2025.pdf'}
        with patch.object(worker.checks,'read',return_value={'rules':{'forms-f1040-2025':{}}}):
            self.assertTrue(worker.automatic_candidate(asset['id'],'https://www.irs.gov/pub/irs-prior/f1040--2025.pdf',record,asset))
        record['edition_discovery']={}
        self.assertFalse(worker.automatic_candidate(asset['id'],'https://www.irs.gov/pub/irs-prior/f1040--2025.pdf',record,asset))
