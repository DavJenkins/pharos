import asyncio
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from fastapi import FastAPI
from fastapi.responses import JSONResponse
from app.services import reporting,collection_changes as feed
from app.routers.events import router
from tools import reporting_watch
from test_personal_reference import ASGIClient

class ReportingIncidents(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        p=patch.object(feed,'STATE',Path(self.temp.name)/'journal');p.start();self.addCleanup(p.stop)
    def test_failure_survives_repeated_checks_and_recovery_is_explicit(self):
        self.assertFalse(reporting.transition('status_api'))
        for _ in range(5):reporting.transition('status_api',PermissionError('password=not-exported'))
        value=reporting.snapshot();self.assertEqual(len(value['active']),1);self.assertEqual(len(value['history']),1)
        self.assertNotIn('not-exported',json.dumps(value));self.assertIn('permission_denied',json.dumps(value))
        self.assertTrue(reporting.transition('status_api'));self.assertFalse(reporting.transition('status_api'))
        self.assertEqual(reporting.snapshot()['active'],[])
        self.assertEqual([e['kind'] for e in reporting.snapshot()['history']],['incident_opened','incident_resolved'])
        reporting.transition('status_api',ValueError('private body'))
        self.assertEqual(len(reporting.snapshot()['history']),3)
    def test_bounded_history_preserves_active_reporting_state(self):
        reporting.transition('status_api',RuntimeError())
        with patch.object(feed,'KEEP',3):
            for n in range(6):feed.record('installed',operation_id=str(n))
        self.assertEqual(len(reporting.snapshot()['active']),1);self.assertEqual(reporting.snapshot()['history'],[])
    def test_logger_records_location_without_exception_values(self):
        def fail():raise PermissionError('private-token-value')
        try:fail()
        except PermissionError as error:
            with self.assertLogs(reporting.__name__,level='ERROR') as log:reporting.transition('browser_review_policy',error)
        self.assertIn('test_reporting_incidents.py',log.output[0]);self.assertNotIn('private-token-value',log.output[0])
    def test_journal_failure_never_breaks_reporting_caller(self):
        with patch.object(feed,'database',side_effect=PermissionError('secret')),patch.object(reporting,'_failure_log_at',0):
            with self.assertLogs(reporting.__name__,level='ERROR') as log:self.assertFalse(reporting.transition('status_api',ValueError()))
        self.assertNotIn('secret',''.join(log.output))
    def test_status_exception_has_independent_incident_endpoint(self):
        app=FastAPI();app.include_router(router);app.middleware('http')(reporting.monitor_request);broken=[True]
        @app.get('/status')
        async def status():
            if broken[0]:raise PermissionError('private-content')
            return {'status':{'state':'ok'}}
        client=ASGIClient(app)
        response=client.get('/status');self.assertEqual(response.status_code,500)
        self.assertNotIn('private-content',response.content.decode());self.assertIn('diagnostic_code',response.content.decode())
        incident=client.get('/events/reporting');self.assertEqual(incident.status_code,200);self.assertEqual(len(json.loads(incident.content)['active']),1)
        broken[0]=False;self.assertEqual(client.get('/status').status_code,200)
        self.assertEqual(json.loads(client.get('/events/reporting').content)['active'],[])
    def test_explicit_server_error_is_recorded(self):
        app=FastAPI();app.middleware('http')(reporting.monitor_request)
        @app.get('/health')
        async def health():return JSONResponse({'detail':'failed'},status_code=500)
        self.assertEqual(ASGIClient(app).get('/health').status_code,500)
        self.assertEqual(reporting.snapshot()['active'][0]['code'],'health_api')
    def test_watch_failure_and_recovery_do_not_require_browser_or_ha(self):
        def offline(*a,**kw):raise OSError('network password=secret')
        self.assertFalse(reporting_watch.check(offline));self.assertEqual(reporting.snapshot()['active'][0]['code'],'status_api')
        self.assertTrue(reporting_watch.check(lambda *a,**kw:io.BytesIO(b'{"status":{"state":"ok"}}')))
        self.assertEqual(reporting.snapshot()['active'],[])
    def test_watch_rejects_html_and_oversized_responses(self):
        for raw in [b'<html>error</html>',b'x'*(reporting_watch.MAX_BYTES+1)]:
            self.assertFalse(reporting_watch.check(lambda *a,**kw:io.BytesIO(raw)))
        self.assertEqual(len(reporting.snapshot()['active']),1)
    def test_watch_defers_during_planned_recovery(self):
        from types import SimpleNamespace
        with patch.object(reporting_watch.subprocess,'run',return_value=SimpleNamespace(stdout='active')),patch.object(reporting_watch,'check') as check:
            reporting_watch.main();check.assert_not_called()
    def test_unknown_code_cannot_create_unbounded_activity(self):
        with self.assertRaises(ValueError):reporting.transition('arbitrary-url-secret')

    def test_watch_does_not_replace_specific_api_cause_with_generic_http_error(self):
        reporting.transition('status_api',PermissionError())
        def offline(*args,**kwargs):raise OSError()
        reporting_watch.check(offline)
        value=reporting.snapshot()
        self.assertEqual(len(value['history']),1)
        self.assertEqual(value['active'][0]['error_type'],'permission_denied')
