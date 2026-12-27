import base64,hashlib,importlib.util,json,marshal,os,py_compile,shutil,subprocess,sys,tempfile,types,unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from tools import cache_recovery as recovery
from app.services import collection_changes as feed

class CacheRecoveryTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup);self.root=Path(self.temp.name)
        for obj,key,value in [(recovery,'STATE',self.root/'state'),(feed,'STATE',self.root/'feed')]:
            p=patch.object(obj,key,value);p.start();self.addCleanup(p.stop)
        self.package=self.root/'PIL';self.package.mkdir();(self.package/'__init__.py').write_text('')
        self.entries=[]
        self.dist=SimpleNamespace(version='test',files=self.entries,locate_file=lambda e:self.package/e.parts[1])
        p=patch.object(recovery.importlib.metadata,'distribution',return_value=self.dist);p.start();self.addCleanup(p.stop)
        p=patch.object(recovery.importlib.util,'find_spec',return_value=SimpleNamespace(origin=str(self.package/'__init__.py')));p.start();self.addCleanup(p.stop)

    def module(self,name='features',source=b'value=1\n'):
        src=self.package/(name+'.py');src.write_bytes(source)
        h=SimpleNamespace(mode='sha256',value=base64.urlsafe_b64encode(hashlib.sha256(source).digest()).decode().rstrip('='))
        self.entries.append(SimpleNamespace(parts=('PIL',src.name),hash=h))
        cache=Path(importlib.util.cache_from_source(str(src)));py_compile.compile(str(src),doraise=True)
        cache.write_bytes(cache.read_bytes()[:16]+b'\x00bad marshal payload');cache.chmod(0o640)
        return src,cache,cache.read_bytes()

    def test_single_verified_repair_preserves_evidence_permissions_and_stays_spent(self):
        src,cache,damaged=self.module()
        with patch.object(recovery,'probe',side_effect=['bad_cache','healthy']):self.assertTrue(recovery.ensure())
        self.assertEqual((recovery.STATE/'damaged-cache.pyc').read_bytes(),damaged)
        self.assertEqual(cache.stat().st_mode&0o777,0o640);self.assertIsInstance(marshal.loads(cache.read_bytes()[16:]),types.CodeType)
        self.assertTrue(recovery.load()['attempted']);self.assertEqual(recovery.snapshot()['state'],'recovered')
        with patch.object(recovery,'probe',return_value='healthy'),patch.object(recovery,'_code_to_hash_pyc') as compile:
            self.assertFalse(recovery.ensure());compile.assert_not_called()
        self.assertEqual([e['kind'] for e in feed.snapshot()['events']],['incident_opened','incident_resolved'])

    def test_recurrence_is_latched_across_restarts_and_not_cleared_by_healthy_probe(self):
        self.module()
        with patch.object(recovery,'probe',side_effect=['bad_cache','healthy']):recovery.ensure()
        with patch.object(recovery,'probe',return_value='bad_cache'),patch.object(recovery,'_code_to_hash_pyc') as compile:
            with self.assertRaisesRegex(recovery.RecoveryError,'recurred'):recovery.ensure()
            with self.assertRaises(recovery.RecoveryError):recovery.ensure()
            compile.assert_not_called()
        self.assertEqual(recovery.snapshot()['reason'],'repeated')
        self.assertEqual(feed.snapshot()['activity']['cache_recovery:pillow']['kind'],'incident_opened')
        count=len(feed.snapshot()['events'])
        with patch.object(recovery,'probe',return_value='healthy'):
            with self.assertRaises(recovery.RecoveryError):recovery.ensure()
        self.assertEqual(len(feed.snapshot()['events']),count)

    def test_failed_validation_and_interrupted_attempt_do_not_loop(self):
        self.module()
        with patch.object(recovery,'probe',side_effect=['bad_cache','unavailable']):
            with self.assertRaisesRegex(recovery.RecoveryError,'did not pass'):recovery.ensure()
        self.assertEqual(recovery.snapshot()['reason'],'validation_failed')
        with patch.object(recovery,'probe') as probe:
            with self.assertRaises(recovery.RecoveryError):recovery.ensure()
            probe.assert_not_called()
        recovery.save({'schema':1,'attempted':True,'state':'repairing','reason':'repair_started'})
        with self.assertRaises(recovery.RecoveryError):recovery.ensure()
        self.assertEqual(recovery.snapshot()['state'],'blocked')

    def test_source_mismatch_missing_digest_multiple_corrupt_modules_and_symlinks_refuse_writes(self):
        src,cache,damaged=self.module();src.write_text('changed=1\n')
        with patch.object(recovery,'probe',return_value='bad_cache'):
            with self.assertRaises(recovery.RecoveryError):recovery.ensure()
        self.assertEqual(cache.read_bytes(),damaged);self.assertFalse(recovery.load()['attempted'])
        shutil.rmtree(recovery.STATE);self.entries[0].hash=None
        with patch.object(recovery,'probe',return_value='bad_cache'):
            with self.assertRaises(recovery.RecoveryError):recovery.ensure()
        self.assertFalse((recovery.STATE/'damaged-cache.pyc').exists())
        shutil.rmtree(recovery.STATE);self.module('another')
        with patch.object(recovery,'probe',return_value='bad_cache'):
            with self.assertRaisesRegex(recovery.RecoveryError,'outside the supported'):recovery.ensure()
        self.assertFalse(recovery.load()['attempted'])
        shutil.rmtree(recovery.STATE);self.entries.pop();cache.unlink();cache.symlink_to(src)
        with patch.object(recovery,'probe',return_value='bad_cache'):
            with self.assertRaises(recovery.RecoveryError):recovery.ensure()
        self.assertEqual(src.read_text(),'changed=1\n')

    def test_invalid_state_blocks_and_notification_outage_does_not_prevent_repair(self):
        self.module();recovery.STATE.mkdir();(recovery.STATE/'state.json').write_text('bad json')
        with patch.object(recovery,'_code_to_hash_pyc') as compile:
            with self.assertRaises(recovery.RecoveryError):recovery.ensure()
            compile.assert_not_called()
        self.assertEqual(recovery.snapshot()['state'],'blocked')
        shutil.rmtree(recovery.STATE)
        with patch.object(recovery,'probe',side_effect=['bad_cache','healthy']),patch.object(feed,'safe_record',side_effect=OSError('HA and journal unavailable')):
            self.assertTrue(recovery.ensure())
        self.assertEqual(recovery.load()['state'],'recovered')

    def test_oversized_cache_inventory_refuses_repair(self):
        src,cache,damaged=self.module()
        for setting in ['LIMIT','SCAN_LIMIT']:
            if recovery.STATE.exists():shutil.rmtree(recovery.STATE)
            with patch.object(recovery,setting,1),patch.object(recovery,'probe',return_value='bad_cache'):
                with self.assertRaises(recovery.RecoveryError):recovery.ensure()
            self.assertEqual(cache.read_bytes(),damaged);self.assertFalse(recovery.load()['attempted'])

    def test_caretaker_reset_requires_health_and_preserves_previous_evidence(self):
        self.module()
        with patch.object(recovery,'probe',side_effect=['bad_cache','healthy']):recovery.ensure()
        with patch.object(recovery,'probe',return_value='unavailable'):
            with self.assertRaises(recovery.RecoveryError):recovery.acknowledge()
        self.assertTrue(recovery.load()['attempted'])
        with patch.object(recovery,'probe',return_value='healthy'):recovery.acknowledge()
        self.assertFalse(recovery.load()['attempted']);self.assertTrue((recovery.STATE/'previous-cache.pyc').is_file())
        self.assertEqual(recovery.snapshot()['state'],'healthy')

    def test_actual_fresh_process_failure_and_repair_use_only_isolated_copy(self):
        import PIL
        original=Path(PIL.__file__).parent/'features.py';src,cache,damaged=self.module(source=original.read_bytes())
        script="import sys;import PIL;PIL.__path__.insert(0,"+repr(str(self.package))+");from PIL import features,Image;Image.init();assert features.check('webp')"
        def real_probe():
            r=subprocess.run([sys.executable,'-I','-c',script],capture_output=True,timeout=15)
            return 'healthy' if r.returncode==0 else 'bad_cache' if b'bad marshal data' in r.stderr else 'unavailable'
        self.assertEqual(real_probe(),'bad_cache')
        with patch.object(recovery,'probe',side_effect=real_probe):self.assertTrue(recovery.ensure())
        self.assertEqual(real_probe(),'healthy');self.assertNotEqual(cache.read_bytes(),damaged)

    def test_health_and_existing_ha_feed_surface_the_same_persistent_incident(self):
        from app.services import integration_health as health
        from test_integration_health import base
        recovery.STATE.mkdir();recovery.save({'schema':1,'attempted':True,'state':'blocked','reason':'repeated'})
        recovery.announce(recovery.load())
        current=base();current['status']['issues']=['Update failed'];current['status']['update']={'state':'error','label':'Update failed'}
        with patch.object(health,'public_status',return_value={}),patch.object(health,'failed_units',return_value=['dataark-update.service']),patch.object(health,'REFERENCE',self.root/'absent'),patch('app.services.software_installation.status',return_value={'state':'not_installed'}):
            value=health.collect(current)
        self.assertEqual(value['state'],'error');self.assertEqual([p['id'] for p in value['problems']],['software.cache_recovery'])
        self.assertIn('recurred',value['problems'][0]['message']);events=feed.snapshot()['events'];self.assertEqual(events[-1]['action'],'cache_recovery');self.assertEqual(events[-1]['kind'],'incident_opened')
        package=Path('deploy/home-assistant-collections.example.yaml').read_text();self.assertIn("'incident_opened'",package);self.assertIn("'incident_resolved'",package)


class CacheWorkerIntegrationTests(unittest.TestCase):
    def test_failed_child_retries_once_only_after_actual_repair(self):
        from tools import update_worker as worker
        from unittest.mock import MagicMock
        def process(code):
            value=MagicMock();value.__enter__.return_value=value;value.poll.return_value=code;value.returncode=code;return value
        with patch.object(worker.subprocess,'Popen',side_effect=[process(1),process(0)]) as popen,patch.object(recovery,'ensure',return_value=True) as ensure:
            worker.child(['reviewed-command'],'publishing','Dashboard');self.assertEqual(popen.call_count,2);ensure.assert_called_once()
        with patch.object(worker.subprocess,'Popen',side_effect=[process(1),process(1)]) as popen,patch.object(recovery,'ensure',return_value=True) as ensure:
            with self.assertRaises(RuntimeError):worker.child(['reviewed-command'],'publishing','Dashboard')
            self.assertEqual(popen.call_count,2);self.assertEqual(ensure.call_count,2)
        with patch.object(worker.subprocess,'Popen',return_value=process(1)) as popen,patch.object(recovery,'ensure',return_value=False):
            with self.assertRaises(RuntimeError):worker.child(['reviewed-command'],'publishing','Dashboard')
            self.assertEqual(popen.call_count,1)

    def test_blocked_preflight_stops_before_content_mutation(self):
        from tools import update_worker as worker
        with tempfile.TemporaryDirectory() as folder,patch.object(worker,'STATE',Path(folder)),patch.object(recovery,'ensure',side_effect=recovery.RecoveryError('Caretaker inspection required')),patch.object(worker,'run') as run,patch.object(worker,'report') as report:
            self.assertEqual(worker.main(),1);run.assert_not_called();self.assertEqual(report.call_args.args[0],'error')
