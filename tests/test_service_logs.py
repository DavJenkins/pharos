import asyncio
import io
import json
from types import SimpleNamespace
import unittest
from unittest.mock import Mock,patch
from fastapi import HTTPException
from tools import service_logs_helper as helper
from app.routers import service_logs as api


class ServiceLogs(unittest.TestCase):
    def test_fixed_services_windows_and_payload_only(self):
        for value in [{},[],{'service':'application; reboot','window':'1h'}, {'service':'/etc/shadow','window':'1h'}, {'service':'application','window':'--output=export'}, {'service':'application','window':'1h','command':'whoami'}]:
            with self.subTest(value=value),self.assertRaises(ValueError):helper.read_logs(value)

    def test_sensitive_values_are_redacted(self):
        raw='Authorization: Bearer secret-token\npassword="do not show"\n{"token":"token-value"}\nhttps://login.tailscale.com/a/enrollment-secret\nhttps://name:pass@example.com/\n-----BEGIN PRIVATE KEY-----\nprivate bytes'
        result=helper.redact(raw)
        for value in ['secret-token','do not show','token-value','enrollment-secret','name:pass','private bytes']:self.assertNotIn(value,result)
        self.assertIn('[redacted',result)

    def test_only_fixed_journal_command_and_bounded_output(self):
        process=Mock();process.stdout=io.BytesIO(b'x'*(helper.LIMIT+100));process.returncode=-9;process.poll.return_value=None
        with patch.object(helper.subprocess,'Popen',return_value=process) as popen:
            data=helper.read_logs({'service':'publisher-checks','window':'today'})
        command=popen.call_args.args[0]
        self.assertIn('--unit=dataark-reference-checks.service',command);self.assertIn('--lines=5000',command)
        self.assertNotIn('shell',popen.call_args.kwargs);self.assertEqual(len(data['text']),helper.LIMIT);self.assertTrue(data['truncated'])

    def test_full_window_of_journal_entries(self):
        process=Mock()
        process.stdout=io.BytesIO(b'update complete\n'*5000)
        process.returncode=0
        with patch.object(helper.subprocess,'Popen',return_value=process):
            data=helper.read_logs({'service':'publisher-updates','window':'24h'})
        self.assertEqual(data['max_lines'],5000)
        self.assertEqual(data['max_bytes'],2*1024*1024)
        self.assertEqual(len(data['text'].splitlines()),5000)
        self.assertFalse(data['truncated'])

    def test_caretaker_required_before_log_read(self):
        request=SimpleNamespace(headers={})
        with patch.object(api,'authorized',return_value=False),patch.object(api.subprocess,'run') as run:
            with self.assertRaises(HTTPException) as error:asyncio.run(api.logs(request))
            self.assertEqual(error.exception.status_code,401);run.assert_not_called()

    def test_invalid_service_is_rejected_without_helper(self):
        request=SimpleNamespace(headers={'authorization':'Basic fixture'})
        with patch.object(api,'authorized',return_value=True),patch.object(api.subprocess,'run') as run:
            with self.assertRaises(HTTPException) as error:asyncio.run(api.logs(request,service='arbitrary-unit'))
            self.assertEqual(error.exception.status_code,400);run.assert_not_called()
