import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from urllib.error import HTTPError

from tools import edition_retention as retention, maintenance_policy as maintenance


class MaintenanceReliability(unittest.TestCase):
    def test_transient_backoff_survives_json_and_eventually_escalates(self):
        error=HTTPError('https://publisher.example',503,'Unavailable',{},None)
        first=maintenance.retry_outcome(error,1,100)
        second=maintenance.retry_outcome(error,2,100)
        self.assertFalse(first['requires_caretaker'])
        self.assertEqual(json.loads(json.dumps(first))['next_retry_at'],3700)
        self.assertGreater(second['next_retry_at'],first['next_retry_at'])
        self.assertFalse(maintenance.retry_outcome(error,5,100)['requires_caretaker'])
        self.assertEqual(maintenance.retry_outcome(error,5,100)['next_retry_at'],86500)
        invalid=maintenance.retry_outcome(ValueError('Invalid replacement PDF'),1,100)
        self.assertTrue(invalid['requires_caretaker'])
        self.assertIsNone(invalid['next_retry_at'])

    def test_partial_cycle_preserves_last_full_success(self):
        with tempfile.TemporaryDirectory() as temp, patch('app.services.collection_changes.safe_record'):
            root=Path(temp)
            cycle=maintenance.cycle_begin(root)
            cycle['results']={'good':'installed'}
            maintenance.cycle_finish(root,cycle)
            last=cycle['last_success_at']
            (root/'bad.json').write_text(json.dumps({'asset_id':'bad','state':'failed','next_retry_at':9000}))
            cycle=maintenance.cycle_begin(root)
            cycle['results']={'good':'kept','bad':'failed'}
            maintenance.cycle_finish(root,cycle)
            self.assertEqual(cycle['state'],'partial')
            self.assertEqual(cycle['last_success_at'],last)
            self.assertEqual(cycle['succeeded'],1)
            self.assertEqual(cycle['outstanding'][0]['asset_id'],'bad')

    def test_restart_records_interrupted_cycle_without_claiming_success(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp)
            maintenance.cycle_begin(root)
            self.assertTrue(maintenance.cycle_begin(root)['previous_interrupted'])

    def test_retention_only_removes_recorded_completed_predecessors(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp);mount=root/'media';state=root/'state';state.mkdir();mount.mkdir()
            installed=mount/'map.pmtiles';installed.write_bytes(b'last good')
            for number in range(4):
                job=f'{number:032x}'
                backup=mount/'.publisher-review-backups'/job;backup.mkdir(parents=True)
                (backup/'map.pmtiles').write_bytes(b'old edition')
                value={'asset_id':'map','job':job,'kind':'map','state':'installed'}
                retention.retain_completed(value,mount,state,{'retention':{'rollback_editions':1}})
            self.assertEqual(installed.read_bytes(),b'last good')
            self.assertEqual(len(list((mount/'.publisher-review-backups').iterdir())),1)
            retention.retain_completed(value,mount,state,{'retention':{'rollback_editions':1}})
            self.assertEqual(len(list((mount/'.publisher-review-backups').iterdir())),1)

    def test_staging_cleanup_preserves_recovery_and_ready_candidates(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp);mount=root/'media';state=root/'state';mount.mkdir();state.mkdir()
            for index,status in enumerate(('installed','ready','failed')):
                job=f'{index:032x}'
                folder=mount/'.publisher-review'/job;folder.mkdir(parents=True)
                (folder/'data').write_bytes(b'candidate')
                value={'asset_id':str(index),'job':job,'state':status,'updated_at':0}
                if status=='failed':value['transaction']={'mount':str(mount)}
                (state/f'{index}.json').write_text(json.dumps(value))
            self.assertEqual(retention.cleanup_staging(mount,state,{}),len(b'candidate'))
            self.assertEqual(len(list((mount/'.publisher-review').iterdir())),2)

    def test_invalid_policy_is_rejected_before_cleanup(self):
        for config in ({'rollback_editions':0},{'reserve_gib':True},{'unknown':3},{'archive_previous_editions':1}):
            with self.subTest(config=config),self.assertRaises(ValueError):
                retention.policy({'retention':config})


    def test_interrupted_cleanup_resumes_from_durable_pending_list(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp);mount=root/'media';state=root/'state';state.mkdir();mount.mkdir()
            for number in range(2):
                job=f'{number:032x}';folder=mount/'.publisher-review-backups'/job;folder.mkdir(parents=True)
                (folder/'map.pmtiles').write_bytes(b'edition')
            first={'asset_id':'map','job':f'{0:032x}','kind':'map','state':'installed'}
            second=dict(first,job=f'{1:032x}')
            retention.retain_completed(first,mount,state,{'retention':{'rollback_editions':1}})
            with patch.object(retention.shutil,'rmtree',side_effect=OSError('interrupted')):
                with self.assertRaises(OSError):retention.retain_completed(second,mount,state,{'retention':{'rollback_editions':1}})
            self.assertTrue(json.loads((state/'retention.json').read_text())['pending'])
            retention.retain_completed(second,mount,state,{'retention':{'rollback_editions':1}})
            self.assertEqual(json.loads((state/'retention.json').read_text())['pending'],[])
            self.assertFalse((mount/'.publisher-review-backups'/first['job']).exists())
            self.assertTrue((mount/'.publisher-review-backups'/second['job']).exists())

    def test_failed_source_does_not_prevent_a_later_source(self):
        from tools import publisher_review as worker
        from app.services import publisher_review as public
        import contextlib
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp)
            assets=[{'id':name,'title':name,'relative_path':name+'.pdf','download_url':'https://publisher.example/'+name} for name in ('bad','good')]
            record={'status':'changed','pending_change':True,'fingerprint':'new'}
            observed={a['download_url']:record for a in assets}
            runs=[]
            def fail_or_install(asset_id,job):
                runs.append(asset_id)
                if asset_id=='bad':raise TimeoutError('publisher unavailable')
            with patch.object(worker,'STATE',root),patch('tools.dej_offerings.maintain'),patch('tools.publisher_link_repair.process_pending'),patch('app.services.personal_reference.maintain'),patch.object(worker,'flush_source_profile'),patch.object(worker,'scheduler_note'),patch.object(worker.checks,'settings',return_value={'enabled':True}),patch.object(worker.checks,'read',return_value={'sources':observed}),patch.object(worker,'locked',return_value=contextlib.nullcontext()),patch.object(worker,'load_manifest',return_value={'assets':assets}),patch.object(worker,'asset_record',side_effect=lambda key:({},next(a for a in assets if a['id']==key),root,root/(key+'.pdf'),'https://publisher.example/'+key,record)),patch.object(worker,'file_version',return_value=[1,2]),patch.object(public,'status',return_value={'state':'idle'}),patch.object(worker,'save'),patch.object(worker,'worker',side_effect=fail_or_install),patch('app.services.collection_changes.safe_record'):
                worker.automatic()
            self.assertEqual(runs,['bad','good'])


    def test_dead_worker_is_interrupted_even_when_replacement_unit_is_active(self):
        from app.services import publisher_review as public
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp)
            value={'asset_id':'map','state':'preparing','job':'a'*32,'automatic':True,'worker_pid':99999999,'worker_boot':'old-boot','worker_birth':'1','updated_at':10**12}
            (root/'map.json').write_text(json.dumps(value))
            with patch.object(public,'STATE',root):
                self.assertEqual(public.status('map')['state'],'interrupted')

    def test_retention_changes_require_caretaker_and_bounded_fields(self):
        from fastapi.testclient import TestClient
        from app.main import app
        client=TestClient(app)
        with patch('app.routers.library.authorized',return_value=False),patch('app.services.publisher_review.invoke') as invoke:
            self.assertEqual(client.post('/library/retention',json={'rollback_editions':2}).status_code,401)
            invoke.assert_not_called()
        with patch('app.routers.library.authorized',return_value=True),patch('app.services.publisher_review.invoke',return_value={'message':'saved'}) as invoke:
            self.assertEqual(client.post('/library/retention',json={'rollback_editions':0}).status_code,400)
            invoke.assert_not_called()
            self.assertEqual(client.post('/library/retention',json={'rollback_editions':3}).status_code,200)
            self.assertEqual(invoke.call_args.args[0]['retention']['rollback_editions'],3)

    def test_publisher_outage_groups_affected_resources(self):
        from app.services import maintenance as public, reference_checks
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp)
            for asset in ('manual-one','manual-two'):
                (root/(asset+'.json')).write_text(json.dumps({'asset_id':asset,'state':'failed','source_url':'https://publisher.example/'+asset,'failure_class':'transient','next_retry_at':1000}))
            with patch.object(public,'STATE',root),patch.object(reference_checks,'STATE',root/'missing'),patch('app.services.publisher_review.active_progress',return_value=None):
                incidents=public.snapshot()['incidents']
            self.assertEqual(len(incidents),1)
            self.assertEqual(sorted(incidents[0]['resources']),['manual-one','manual-two'])


    def test_archive_source_failure_does_not_stop_later_archive(self):
        from tools import update_worker as archives
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp);mount=root/'media';mount.mkdir();state=root/'state';state.mkdir()
            (root/'dataark.yaml').write_text('unchanged')
            assets=[{'id':name,'title':name,'repository_id':'books','relative_path':name+'.zim','update_source':{'directory':'https://download.kiwix.org/zim/wikipedia/'}} for name in ('bad','good')]
            original_path=Path
            with patch.object(archives.shutil,'which',return_value='/usr/bin/curl'),patch.object(archives,'ROOT',root),patch.object(archives,'STATE',state),patch.object(archives,'Path',side_effect=lambda value:mount if str(value)=='/mnt/storage' else original_path(value)),patch.object(Path,'is_mount',return_value=True),patch('tools.library_removal.recover'),patch.object(archives,'load_manifest',return_value={'system':{'base_mount':'/mnt/storage'},'repositories':[{'id':'books'}],'assets':assets}),patch.object(archives,'eligible',return_value=True),patch.object(archives,'release_info',side_effect=[TimeoutError('unavailable'),None]) as sources,patch.object(archives,'child'),patch.object(archives,'report'),patch.object(archives,'emit'):
                archives.run()
            self.assertEqual(sources.call_count,2)
            self.assertIn('good',json.loads((state/'checked.json').read_text()))
            self.assertGreater(json.loads((state/'source-failures.json').read_text())['bad']['next_retry_at'],0)
            self.assertEqual(json.loads((state/'cycle.json').read_text())['state'],'partial')


    def test_replaced_source_warning_becomes_historical_without_claiming_success(self):
        from tools.check_reference_sources import retire_unreferenced
        state={'sources':{'old':{'status':'error','detail':'404','attempted_at':123},'current':{'status':'error','detail':'503'}}}
        self.assertEqual(retire_unreferenced(state,{'current'}),1)
        self.assertEqual(state['sources']['old']['status'],'superseded')
        self.assertEqual(state['sources']['old']['retired_observation']['detail'],'404')
        self.assertEqual(state['sources']['old']['attempted_at'],123)
        self.assertEqual(state['sources']['current']['status'],'error')
        self.assertEqual(retire_unreferenced(state,{'current'}),0)


    def test_abandoned_map_staging_is_bounded_and_interruption_safe(self):
        import os
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp);mount=root/'media';state=root/'state';state.mkdir();mount.mkdir()
            jobs=[f'{n:032x}' for n in range(3)]
            for job in jobs:
                folder=mount/'.publisher-review'/job;folder.mkdir(parents=True)
                for name in ('usa.pmtiles','builder.log'):
                    file=folder/name;file.write_bytes(b'builder output');os.utime(file,(0,0))
                os.utime(folder,(0,0))
            (state/'live.json').write_text(json.dumps({'asset_id':'live','job':jobs[1],'state':'ready'}))
            registered=['.publisher-review/'+jobs[2]+'/usa.pmtiles']
            with patch.object(retention.shutil,'rmtree',side_effect=OSError('interrupted')):
                with self.assertRaises(OSError):retention.cleanup_abandoned_maps(mount,state,{},registered)
            (mount/'.publisher-review'/jobs[0]/'builder.log').unlink()
            retention.cleanup_abandoned_maps(mount,state,{},registered)
            self.assertFalse((mount/'.publisher-review'/jobs[0]).exists())
            self.assertTrue((mount/'.publisher-review'/jobs[1]).exists())
            self.assertTrue((mount/'.publisher-review'/jobs[2]).exists())


    def test_unprocessed_edition_prevents_a_false_successful_cycle(self):
        from app.services import reference_checks
        with tempfile.TemporaryDirectory() as temp,patch('app.services.collection_changes.safe_record'):
            root=Path(temp);source=root/'sources.json'
            source.write_text(json.dumps({'sources':{'https://publisher.example/year':{'status':'unchanged','edition_discovery':{'candidate':{'edition':'2026'}}}}}))
            with patch.object(reference_checks,'STATE',source):
                cycle=maintenance.cycle_begin(root);maintenance.cycle_finish(root,cycle)
            self.assertEqual(cycle['state'],'partial')
            self.assertIsNone(cycle['last_success_at'])
            self.assertEqual(cycle['outstanding'][0]['failure_class'],'pending_update')


    def test_obsolete_job_is_historical_but_recovery_journal_remains_actionable(self):
        from tools import publisher_review as worker
        import contextlib
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp)
            old={'asset_id':'removed','state':'failed','message':'old failure','updated_at':10}
            protected={'asset_id':'protected','state':'failed','transaction':{'mount':'/media'}}
            for name,value in [('removed',old),('protected',protected)]:
                (root/(name+'.json')).write_text(json.dumps(value))
            with patch.object(worker,'STATE',root),patch('tools.dej_offerings.maintain'),patch('tools.publisher_link_repair.process_pending'),patch('app.services.personal_reference.maintain'),patch.object(worker,'flush_source_profile'),patch.object(worker,'scheduler_note'),patch.object(worker.checks,'settings',return_value={'enabled':True}),patch.object(worker.checks,'read',return_value={'sources':{}}),patch.object(worker,'locked',return_value=contextlib.nullcontext()),patch.object(worker,'load_manifest',return_value={'assets':[]}),patch.object(worker,'save',side_effect=lambda key,value:(root/(key+'.json')).write_text(json.dumps(value))):
                worker.automatic_one()
            retired=json.loads((root/'removed.json').read_text())
            self.assertEqual(retired['state'],'superseded')
            self.assertEqual(retired['previous_outcome']['message'],'old failure')
            self.assertEqual(json.loads((root/'protected.json').read_text()),protected)


    def test_bounded_source_batches_cannot_starve_older_checks(self):
        from tools.check_reference_sources import ordered_sources
        groups={'recent':[],'oldest':[],'never-checked':[]}
        records={'recent':{'attempted_at':500},'oldest':{'attempted_at':10}}
        self.assertEqual(ordered_sources(groups,records),['never-checked','oldest','recent'])
