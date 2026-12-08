"""HA controls preserve legacy behavior, credentials, and independent local operation."""
import hashlib
import json
import os
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch, MagicMock
import pytest
from fastapi.testclient import TestClient
from app.main import app
from app.routers import home_assistant as api
from app.services import bugout, setup_security
from tools import home_assistant_config as settings, bugout_worker


def test_legacy_settings_and_redaction():
    old = {'url': 'http://ha.local:8123', 'token': 'secret',
           'inbound_token_sha256': 'private-hash', 'future_setting': 'preserve'}
    assert settings.view(old)['enabled'] is True
    new, issued = settings.updated(old, {'action':'home_assistant_settings','enabled':False,'token':''})
    assert issued is None and 'enabled' not in old
    assert new == {**old, 'enabled': False}
    assert 'secret' not in json.dumps(settings.view(new))
    assert 'private-hash' not in json.dumps(settings.view(new))
    restored, _ = settings.updated(new, {'action':'home_assistant_settings','enabled':True})
    assert restored['token'] == 'secret'


@pytest.mark.parametrize('payload', [
    {'enabled':'false'}, {'enabled':False,'unexpected':1}, {'enabled':True,'token':'x\r\ny'},
    {'enabled':True,'url':'http://user:pw@ha.local'}, {'enabled':True,'url':'http://ha.local/path'},
    {'enabled':True,'url':'file:///etc/passwd'}, {'enabled':True,'url':'http://ha.local:bad'},
    {'enabled':True,'url':'https://ha.local/?token=x'}, {'enabled':True,'create_inbound':1},
    {'enabled':False,'url':None}, {'enabled':False,'url':False},
])
def test_strict_settings(payload):
    with pytest.raises(ValueError):
        settings.updated({}, dict(payload, action='home_assistant_settings'))


def test_only_explicit_initial_token_creation():
    value, token = settings.updated({}, {'action':'home_assistant_settings','enabled':True,'create_inbound':True})
    assert value['inbound_token_sha256'] == hashlib.sha256(token.encode()).hexdigest()
    assert token not in json.dumps(value)
    with pytest.raises(ValueError):
        settings.updated(value, {'action':'home_assistant_settings','enabled':True,'create_inbound':True})


def test_atomic_private_save_and_rejected_save_unchanged(tmp_path):
    path = tmp_path/'bugout-ha.json'
    original={'url':'http://ha.local:8123','token':'secret','inbound_token_sha256':'hash'}
    path.write_text(json.dumps(original))
    with patch.object(settings,'CONFIG',path), patch.object(settings.pwd,'getpwnam',return_value=SimpleNamespace(pw_gid=os.getgid())):
        response=settings.save({'action':'home_assistant_settings','enabled':False})
        assert response['enabled'] is False
        assert json.loads(path.read_text()) == {**original,'enabled':False}
        assert path.stat().st_mode & 0o777 == 0o640
        before=path.read_bytes()
        with pytest.raises(ValueError): settings.save({'action':'home_assistant_settings','enabled':'no'})
        assert path.read_bytes() == before


def test_failed_replacement_retains_original(tmp_path):
    path=tmp_path/'bugout-ha.json';path.write_text('{"token":"secret"}')
    with patch.object(settings,'CONFIG',path),patch.object(settings.pwd,'getpwnam',return_value=SimpleNamespace(pw_gid=os.getgid())),patch.object(settings.os,'replace',side_effect=OSError('disk full')):
        with pytest.raises(OSError):settings.save({'action':'home_assistant_settings','enabled':False})
    assert path.read_text() == '{"token":"secret"}'
    assert not list(tmp_path.glob('tmp*'))


def test_disabled_rejects_ha_authorization_and_skips_delivery():
    config={'enabled':False,'url':'http://ha.local:8123','token':'secret','inbound_token_sha256':hashlib.sha256(b'inbound').hexdigest()}
    with patch.object(bugout,'integration',return_value=config),patch.object(bugout_worker,'build_opener') as opener,patch.object(bugout,'database') as database:
        assert not bugout.ha_authorized('Bearer inbound')
        bugout_worker.deliver_event()
        opener.assert_not_called();database.assert_not_called()
    with patch.object(bugout,'integration',return_value={k:v for k,v in config.items() if k!='enabled'}):
        assert bugout.ha_authorized('Bearer inbound')


def test_disabled_security_keeps_queue_and_does_not_send(tmp_path):
    config={'enabled':False,'url':'http://ha.local','token':'secret'}
    with patch.object(setup_security,'STATE',tmp_path),patch.object(setup_security,'integration',return_value=config),patch.object(setup_security,'build_opener') as opener:
        setup_security.record('code_rejected')
        before=setup_security.snapshot()['pending_delivery']
        setup_security.deliver()
        assert setup_security.snapshot()['pending_delivery'] == before == 1
        opener.assert_not_called()
        config['enabled']=True
        response=MagicMock();response.__enter__.return_value.status=200
        opener.return_value.open.return_value=response
        setup_security.deliver()
        assert setup_security.snapshot()['pending_delivery']==0
        assert opener.return_value.open.call_count==2


def test_symlink_settings_refused(tmp_path):
    original=tmp_path/'private';original.write_text('{"token":"secret"}')
    link=tmp_path/'settings';link.symlink_to(original)
    with patch.object(settings,'CONFIG',link),pytest.raises(ValueError):
        settings.save({'action':'home_assistant_settings','enabled':False})
    assert original.read_text()=='{"token":"secret"}'


def test_container_settings_use_fixed_private_storage(tmp_path):
    path=tmp_path/'bugout-ha.json'
    with patch.dict(os.environ,{'DATAARK_CONTAINER':'1'}),patch.object(settings,'CONFIG',path),patch.object(settings.os,'geteuid',return_value=1000),patch.object(settings.os,'fchown') as owner,patch.object(settings.pwd,'getpwnam',return_value=SimpleNamespace(pw_gid=1000)):
        assert settings.save({'action':'home_assistant_settings','enabled':False})['enabled'] is False
        owner.assert_not_called()


def test_private_endpoints_require_caretaker_and_public_status_is_minimal():
    with TestClient(app) as client,patch.object(api,'integration',return_value={'enabled':False,'url':'http://private','token':'secret'}),patch('app.routers.library.authorized',return_value=False):
        result=client.get('/system/home-assistant/status')
        assert result.json()=={'enabled':False}
        for method,path in [('GET',''),('POST',''),('POST','/test')]:
            reply=client.request(method,'/system/home-assistant'+path,json={'enabled':True})
            assert reply.status_code==401
            assert reply.headers['cache-control']=='no-store'


def test_authenticated_read_never_returns_token_and_save_is_bounded():
    with patch.dict(os.environ,{'DATAARK_CONTAINER':'0'}),TestClient(app) as client,patch('app.routers.library.authorized',return_value=True),patch.object(api,'integration',return_value={'token':'secret','inbound_token_sha256':'hash'}),patch.object(api,'invoke',return_value={'enabled':False}) as invoke:
        assert 'secret' not in client.get('/system/home-assistant').text
        reply=client.post('/system/home-assistant',json={'enabled':False})
        assert reply.status_code==200 and invoke.call_args.args[0]=={'enabled':False,'action':'home_assistant_settings'}
        assert client.post('/system/home-assistant',json={'enabled':True,'action':'other'}).status_code==400
        assert client.post('/system/home-assistant',json={'enabled':True,'token':'x'*3000}).status_code==413


def test_connection_test_is_explicit_read_only_no_redirect_and_no_secret_errors():
    response=MagicMock();response.__enter__.return_value.status=200;response.__enter__.return_value.read.return_value=b'{"message":"API running."}'
    with patch.object(api,'integration',return_value={'url':'http://ha.local:8123','token':'secret'}),patch.object(api,'build_opener') as opener:
        opener.return_value.open.return_value=response
        assert api.connection_test()['ok']
        request=opener.return_value.open.call_args.args[0]
        assert request.full_url=='http://ha.local:8123/api/' and request.get_method()=='GET' and request.data is None
        assert isinstance(opener.call_args.args[1],api.NoRedirect)
        opener.return_value.open.side_effect=OSError('secret')
        assert 'secret' not in json.dumps(api.connection_test())
    with patch.object(api,'integration',return_value={'enabled':False}),patch.object(api,'build_opener') as opener:
        assert not api.connection_test()['ok'];opener.assert_not_called()


def test_current_ha_packages_gate_actions_without_hiding_public_health():
    import yaml
    class Loader(yaml.SafeLoader):
        pass
    Loader.add_constructor('!secret', lambda loader,node:loader.construct_scalar(node))
    root=Path(__file__).resolve().parents[1]
    for name in ('bugout','collections','setup-security','browser-reviews'):
        package=yaml.load((root/'deploy'/('home-assistant-'+name+'.example.yaml')).read_text(),Loader=Loader)
        for automation in package['automation']:
            if automation['id']=='dataark_sync_integration_switch':
                assert automation['actions'][0]['condition']=='template'
                continue
            gate=automation['actions'][0]
            assert gate=={'condition':'state','entity_id':'input_boolean.dataark_ha_enabled','state':'on'}
        if name=='bugout':
            sensor=next(row for row in package['rest'] if row['resource'].endswith('/system/home-assistant/status'))
            assert sensor['scan_interval']==30
            assert 'initial' not in package['input_boolean']['dataark_ha_enabled']
            assert package['script']['request_dataark_bugout']['sequence'][0]['state']=='on'
    template=(root/'app/templates/index.html').read_text()
    assert template.index('assets/js/home-assistant.js') < template.index('assets/js/status-help.js')
