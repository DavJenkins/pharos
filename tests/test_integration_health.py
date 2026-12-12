import json
import tempfile
import unittest
from unittest.mock import patch
from app.services import integration_health as health

def base():
    return {'status':{'state':'ok','issues':[],'update':None}, 'services':{'fastapi':'running'}}

class IntegrationHealthTests(unittest.TestCase):
    def test_successful_software_update_changes_fingerprint_without_warning(self):
        with patch.object(health,'get_status',return_value=base()),patch.object(health,'public_status',return_value={}),patch.object(health,'failed_units',return_value=[]),patch.object(health,'REFERENCE',self.root/'missing'),patch('app.services.software_installation.status') as software:
            software.return_value={'state':'completed','revision':'a','sequence':1};first=health.collect()
            software.return_value={'state':'completed','revision':'b','sequence':2};second=health.collect()
        self.assertEqual(first['state'],'ok');self.assertEqual(second['state'],'ok');self.assertNotEqual(first['fingerprint'],second['fingerprint'])
    def setUp(self):
        p=patch('app.services.software_installation.status',return_value={'state':'not_installed'});p.start();self.addCleanup(p.stop)
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        from pathlib import Path
        self.root=Path(self.temp.name)

    def test_certificate_expiry_and_stable_fingerprint(self):
        tmp_path=self.root
        path=tmp_path/'sources.json'
        path.write_text(json.dumps({'sources':{'a':{'status':'error'},'b':{'pending_change':True}}}))
        with patch.object(health,'get_status',return_value=base()), patch.object(health,'public_status',return_value={'certificate_health':'expired'}), patch.object(health,'failed_units',return_value=['x11vnc.service']), patch.object(health,'REFERENCE',path):
            first=health.collect(); second=health.collect()
        assert first['state']=='error'
        assert first['fingerprint']==second['fingerprint']
        assert {p['id'] for p in first['problems']}=={'https.certificate','service.x11vnc.service','content.source_checks','content.source_changes'}
        assert first['source_checks']['errors']==1

    def test_connection_deferrals_are_a_notice_not_attention(self):
        path = self.root / 'sources.json'
        outage = {'status': 'error', 'detail': 'Temporary failure in name resolution', 'consecutive_failures': 8}
        path.write_text(json.dumps({'connection_paused': True, 'sources': {
            'outage': outage, 'first': {'status': 'error', 'consecutive_failures': 1},
            'changes': {'pending_change': True}}}))
        with patch.object(health, 'public_status', return_value={}), patch.object(health, 'failed_units', return_value=[]), patch.object(health, 'REFERENCE', path):
            value = health.collect(base())
        self.assertEqual(value['source_checks']['errors'], 0)
        self.assertIn('Publisher checks paused', value['source_checks']['connection_notice'])
        self.assertEqual([p['id'] for p in value['problems']], ['content.source_changes'])

    def test_optional_https_and_absent_checks_are_not_failures(self):
        tmp_path=self.root
        with patch.object(health,'get_status',return_value=base()), patch.object(health,'public_status',return_value={'phase':'not_configured'}), patch.object(health,'failed_units',return_value=[]), patch.object(health,'REFERENCE',tmp_path/'missing'):
            value=health.collect()
        assert value['state']=='ok'
        assert value['problem_count']==0

    def test_map_failure_is_reported_and_recovery_changes_fingerprint(self):
        tmp_path=self.root
        current=base(); current['status']['update']={'state':'error','label':'Map update needs attention'}
        with patch.object(health,'get_status',return_value=current), patch.object(health,'public_status',return_value={}), patch.object(health,'failed_units',return_value=[]), patch.object(health,'REFERENCE',tmp_path/'missing'):
            failed=health.collect()
            current['status']['update']=None
            recovered=health.collect()
        assert failed['problems'][0]['id']=='content.update_failed'
        assert failed['fingerprint']!=recovered['fingerprint']

    def test_failed_review_and_check_of_same_source_are_one_problem(self):
        path=self.root/'sources.json';path.write_text(json.dumps({'sources':{'apk':{'status':'error'}}}))
        current=base();current['status']['update']={'state':'error','review_failure':True,'source_url':'apk','label':'Review failed'}
        with patch.object(health,'public_status',return_value={}),patch.object(health,'failed_units',return_value=[]),patch.object(health,'REFERENCE',path),patch.object(health.browser_reviews,'snapshot',return_value={'reviews':[],'overdue':0}):
            value=health.collect(current)
            self.assertEqual([p['id'] for p in value['problems']],['content.source_checks'])
            self.assertEqual(value['state'],'error')
            current['status']['update']['source_url']='other'
            value=health.collect(current)
            self.assertEqual(len(value['problems']),2)

    def test_failed_login_scope_is_not_mislabelled_as_a_service(self):
        with patch.object(health,'public_status',return_value={}),patch.object(health,'failed_units',return_value=['session-3.scope','user@1000.service']),patch.object(health,'REFERENCE',self.root/'missing'):
            value=health.collect(base())
        self.assertEqual([p['message'] for p in value['problems']],['Failed login session: session-3.scope','Failed user manager: user@1000.service'])

    def test_snoozed_source_warning_returns_at_expiry(self):
        path=self.root/'sources.json';path.write_text(json.dumps({'sources':{'u':{'status':'error'}}}))
        config={'source_policies':{'u':{'state':'active','snoozed_until':200}}}
        with patch.object(health,'public_status',return_value={}),patch.object(health,'failed_units',return_value=[]),patch.object(health,'REFERENCE',path),patch('app.services.reference_checks.settings',return_value=config),patch.object(health.browser_reviews,'snapshot',return_value={'reviews':[],'overdue':0}),patch('time.time',return_value=199):
            self.assertEqual(health.collect(base())['problem_count'],0)
        config['source_policies']['u']['snoozed_until']=0
        with patch.object(health,'public_status',return_value={}),patch.object(health,'failed_units',return_value=[]),patch.object(health,'REFERENCE',path),patch('app.services.reference_checks.settings',return_value=config),patch.object(health.browser_reviews,'snapshot',return_value={'reviews':[],'overdue':0}):
            self.assertEqual(health.collect(base())['problem_count'],1)

    def test_unreadable_browser_policy_does_not_break_status_health(self):
        from app.services import browser_reviews, maintenance
        for error in [PermissionError('unreadable policy'),ValueError('malformed JSON')]:
            with self.subTest(error=type(error).__name__),patch.object(health,'public_status',return_value={}),patch.object(health,'failed_units',return_value=[]),patch.object(health,'REFERENCE',self.root/'missing'),patch.object(browser_reviews,'cached_snapshot',side_effect=error),patch.object(maintenance,'STATE',self.root):
                value=health.collect(base())
            self.assertEqual(value['state'],'warning')
            self.assertIn('permissions',value['maintenance']['browser_review_error'])
            self.assertEqual([p['id'] for p in value['problems']],['content.browser_review_telemetry'])
    def test_browser_policy_failure_is_one_health_incident(self):
        from app.services import browser_reviews,maintenance
        reference=self.root/'reference.json';reference.write_text('{"sources":{}}')
        with patch.object(health,'public_status',return_value={}),patch.object(health,'failed_units',return_value=[]),patch.object(health,'REFERENCE',reference),patch.object(browser_reviews,'snapshot',side_effect=PermissionError()),patch.object(browser_reviews,'cached_snapshot',side_effect=PermissionError()),patch.object(maintenance,'STATE',self.root):
            value=health.collect(base())
        self.assertEqual(value['state'],'warning')
        self.assertEqual([p['id'] for p in value['problems']],['content.check_telemetry'])
