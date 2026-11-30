"""Malformed configuration must fail before operational commands or state changes."""
import copy
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from app.services import community
from deploy import bootstrap_platform as platform

ROOT=Path(__file__).resolve().parents[1]


class ConfigurationContracts(unittest.TestCase):
    def test_shipped_community_and_platforms_validate(self):
        community.validate_settings(json.loads((ROOT/'config/community.json').read_text()))
        for name in ('raspberry-pi-debian13-arm64','debian13-arm64-lan','debian13-amd64-lan'):
            with self.subTest(profile=name):self.assertEqual(platform.profile(name)['id'],name)

    def test_bad_board_fields_are_actionable_and_do_not_rewrite_policy(self):
        supplied=json.loads((ROOT/'config/community.json').read_text())
        cases=[{'max_messages':True},{'schema':True},{'body_characters':0},
               {'backup_copies':31},{'enabled':'false'},{'categories':{}},
               {'categories':{'x':''}},{'categories':{'\x00bad':'label'}},
               {'posts_per_minute_total':-1},{'extra_policy':'ignored?'}]
        with tempfile.TemporaryDirectory() as name:
            config=Path(name)/'community.json'
            for change in cases:
                with self.subTest(field=next(iter(change))):
                    config.write_text(json.dumps(supplied|change));before=config.read_bytes()
                    with patch.object(community,'CONFIG',config):
                        with self.assertRaisesRegex(community.BoardError,'Community configuration:') as problem:community.settings()
                    self.assertEqual(problem.exception.status,503)
                    self.assertEqual(config.read_bytes(),before)

    def test_invalid_json_is_reported_without_returning_contents(self):
        with tempfile.TemporaryDirectory() as name:
            config=Path(name)/'community.json';config.write_text('{not-json: private marker')
            with patch.object(community,'CONFIG',config):
                with self.assertRaisesRegex(community.BoardError,'could not be read') as problem:community.settings()
            self.assertNotIn('private marker',str(problem.exception))

    def test_platform_rejects_unknown_fields_and_malformed_artifact_before_commands(self):
        name=platform.DEFAULT;supplied=platform.profile(name)
        bad=[]
        for key,value in [('schema',True),('label',''),('acceptance',[]),('network_mode',[]),('kiwix_image',[])]:
            item=copy.deepcopy(supplied);item[key]=value;bad.append(item)
        item=copy.deepcopy(supplied);item['command']='unapproved command';bad.append(item)
        for key,value in [('require_raspberry_pi_os','false'),('architecture',[])]:
            item=copy.deepcopy(supplied);item['baseline'][key]=value;bad.append(item)
        for key,value in [('archive_sha256','wrong'),('binary_sha256',[]),('url','https://user:password@example.org/x'),('url','http://example.org/x'),('url',None),('version','latest')]:
            item=copy.deepcopy(supplied);item['pmtiles'][key]=value;bad.append(item)
        with tempfile.TemporaryDirectory() as folder, patch.object(platform.subprocess,'run') as command:
            for index,item in enumerate(bad):
                with self.subTest(case=index):
                    (Path(folder)/(name+'.json')).write_text(json.dumps(item))
                    with self.assertRaises(ValueError):platform.profile(name,Path(folder))
            command.assert_not_called()

    def test_schema_definitions_describe_operational_fields(self):
        for file in ('community','platform'):
            schema=json.loads((ROOT/'config/schemas'/(file+'.schema.json')).read_text())
            self.assertFalse(schema['additionalProperties'])
            for key,rule in schema['properties'].items():
                with self.subTest(schema=file,field=key):self.assertTrue(rule.get('description'))
            self.assertTrue(set(schema['required']) <= set(schema['properties']))
