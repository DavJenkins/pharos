import fcntl
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError
from app.services import reference_checks, browser_reviews, publisher_review
from tools import check_reference_sources as checks, publisher_review as worker


class FailurePolicy(unittest.TestCase):
    def test_503_alone_does_not_imply_browser_capture(self):
        error=HTTPError('https://publisher.example',503,'Unavailable',{},io.BytesIO(b'Maintenance'))
        evidence=checks.http_failure_evidence(error)
        self.assertEqual(evidence,{'http_status':503})
        record=dict(evidence,status='error')
        self.assertEqual(reference_checks.failure_category(record),'temporary')
        self.assertFalse(browser_reviews.known_block(record))

    def test_503_challenge_is_identified_from_headers_or_bounded_html(self):
        for headers,body in [({'cf-mitigated':'challenge'},b''),({},b'<script src="/cdn-cgi/challenge-platform/test.js"></script>')]:
            error=HTTPError('https://publisher.example',503,'Unavailable',headers,io.BytesIO(body))
            record=dict(checks.http_failure_evidence(error),status='error')
            self.assertEqual(reference_checks.failure_category(record),'access_blocked')
            self.assertTrue(browser_reviews.known_block(record))

    def test_retry_after_and_capped_outage_backoff(self):
        error=HTTPError('https://publisher.example',503,'Unavailable',{'Retry-After':'7200'},io.BytesIO(b''))
        record=dict(checks.http_failure_evidence(error),status='error',consecutive_failures=1)
        self.assertEqual(reference_checks.retry_seconds({'interval':'7d'},record),7200)
        record.pop('retry_after_seconds');record['consecutive_failures']=100
        self.assertEqual(reference_checks.retry_seconds({'interval':'7d'},record),86400)

    def test_404_means_missing_address_not_confirmed_move(self):
        record={'status':'error','detail':'Recorded URL not found (HTTP 404).'}
        self.assertEqual(reference_checks.failure_category(record),'not_found')
        self.assertFalse(browser_reviews.known_block(record))


class SourceSettingsConcurrency(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.root=Path(self.tmp.name)
        self.config=self.root/'reference.json';self.config.write_text('{}')
        self.lock=self.root/'updates.lock';self.lock.touch()
        self.assets=[{'id':name,'title':name,'download_url':'https://publisher.example/'+name+'.pdf'} for name in ('a','b')]
        for p in [patch.object(worker,'STATE',self.root/'jobs'),patch.object(worker,'UPDATES_LOCK',self.lock),patch.object(worker.checks,'CONFIG',self.config),patch.object(worker,'load_manifest',return_value={'assets':self.assets}),patch.object(publisher_review,'active_progress',return_value={'job_state':'preparing','asset_id':'a','source_url':self.assets[0]['download_url']}),patch('app.services.collection_changes.safe_record')]:
            p.start();self.addCleanup(p.stop)

    def payload(self,name):return {'action':'source_settings','asset_id':name,'state':'paused','url':'https://publisher.example/'+name+'.pdf'}

    def test_unrelated_settings_apply_while_download_runs_and_sync_later(self):
        with self.lock.open('rb') as held,patch.object(worker,'export_source_profile') as export:
            fcntl.flock(held,fcntl.LOCK_EX|fcntl.LOCK_NB)
            result=worker.manage_source(self.payload('b'))
            self.assertTrue(result['recovery_sync_pending']);export.assert_not_called()
            self.assertEqual(json.loads(self.config.read_text())['source_policies'][self.assets[1]['download_url']]['state'],'paused')
            worker.flush_source_profile();export.assert_not_called()
        with patch.object(worker,'export_source_profile') as export:
            worker.flush_source_profile();export.assert_called_once()
            self.assertFalse((self.root/'jobs/source-settings/pending-profile.json').exists())

    def test_active_or_shared_source_is_protected(self):
        with self.assertRaisesRegex(ValueError,'This publisher source is being updated'):worker.manage_source(self.payload('a'))
        self.assets[1]['download_url']=self.assets[0]['download_url']
        with self.assertRaisesRegex(ValueError,'This publisher source is being updated'):worker.manage_source(self.payload('b'))
        self.assertEqual(self.config.read_text(),'{}')
