import asyncio,json,tempfile,unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch,Mock
from fastapi import HTTPException
from app.routers import remote_access as api
from tools import remote_access_helper as helper
class Request:
    def __init__(self,data=None,headers=None):self.headers=headers or {'authorization':'Basic test','content-type':'application/json'};self.body=json.dumps(data).encode()
    async def stream(self):yield self.body
class RemoteAccessTests(unittest.TestCase):
    def test_status_and_changes_require_caretaker(self):
        with patch.object(api,'authorized',return_value=False),patch.object(api,'invoke') as invoke:
            for action in [lambda:api.status(Request()),lambda:api.control(Request({'operation':'connect','confirmed':True}))]:
                with self.assertRaises(HTTPException) as result:asyncio.run(action())
                self.assertEqual(result.exception.status_code,401)
            invoke.assert_not_called()
    def test_reject_extra_data_unconfirmed_and_shell_commands(self):
        invalid=[{},[],{'operation':'connect','confirmed':1},{'operation':'connect','confirmed':False},{'operation':'connect','confirmed':True,'auth_key':'secret'},{'operation':'down; reboot','confirmed':True}]
        with patch.object(api,'authorized',return_value=True),patch.object(api,'invoke') as invoke:
            for data in invalid:
                with self.subTest(data=data),self.assertRaises(HTTPException):asyncio.run(api.control(Request(data)))
            invoke.assert_not_called()
        for data in invalid:
            with self.subTest(data=data),self.assertRaises(ValueError):helper.execute(data)
    def test_limits_and_content_type(self):
        with patch.object(api,'authorized',return_value=True):
            r=Request();r.body=b'x'*513
            with self.assertRaises(HTTPException) as result:asyncio.run(api.control(r))
            self.assertEqual(result.exception.status_code,413)
            with self.assertRaises(HTTPException) as result:asyncio.run(api.control(Request(headers={'authorization':'x','content-type':'text/plain'})))
            self.assertEqual(result.exception.status_code,415)
    def test_supported_host_required(self):
        with patch.object(api,'authorized',return_value=True),patch.object(api,'supported',return_value=False),patch.object(api,'invoke') as invoke:
            with self.assertRaises(HTTPException):asyncio.run(api.control(Request({'operation':'connect','confirmed':True})))
            invoke.assert_not_called()
    def test_authenticated_fixed_dispatch(self):
        with patch.object(api,'authorized',return_value=True),patch.object(api,'supported',return_value=True),patch.object(api,'invoke',return_value={'ok':True}) as invoke:
            self.assertTrue(asyncio.run(api.control(Request({'operation':'connect','confirmed':True})))['ok'])
            invoke.assert_called_once_with({'operation':'connect','confirmed':True})
    def test_public_indicator_never_exposes_account_or_enrollment(self):
        private={'ok':True,'enabled':True,'state':'connected','address':'100.1.2.3','login_url':'https://login.tailscale.com/a/private','key_expiry':'private'}
        with patch.object(api,'supported',return_value=True),patch.object(api,'invoke',return_value=private):
            self.assertEqual(asyncio.run(api.indicator()),{'enabled':True,'state':'connected'})
    def test_signin_urls_are_vendor_https_only(self):
        self.assertEqual(helper.auth_url('https://login.tailscale.com/a/abc'),'https://login.tailscale.com/a/abc')
        for url in ['http://login.tailscale.com/a/abc','https://login.tailscale.com.evil/a/x','javascript:alert(1)','https://user@login.tailscale.com/a/x',None]:self.assertIsNone(helper.auth_url(url))
    def test_connect_never_routes_home_or_changes_dns(self):
        args=helper.connect_arguments()
        for value in ['--accept-dns=false','--accept-routes=false','--advertise-routes=','--advertise-exit-node=false','--exit-node=','--ssh=false']:self.assertIn(value,args)
        self.assertFalse(any('--auth-key' in arg or '--reset' in arg for arg in args))
    def test_queue_fixed_worker_and_reject_overlap(self):
        with tempfile.TemporaryDirectory() as directory,patch.object(helper,'STATE',Path(directory)/'state.json'),patch.object(helper,'fcntl',SimpleNamespace(flock=Mock(),LOCK_EX=1)),patch.object(helper,'available',return_value=True):
            with patch.object(helper,'command',side_effect=[SimpleNamespace(returncode=3),SimpleNamespace(returncode=0)]) as run:
                self.assertTrue(helper.execute({'operation':'connect','confirmed':True})['queued'])
                self.assertEqual(run.call_args.args[0],['/usr/bin/systemd-run','--unit=dataark-remote-access','--collect','--property=Type=exec','/usr/bin/python3',helper.HELPER,'--worker','connect'])
            with patch.object(helper,'command',return_value=SimpleNamespace(returncode=0)):
                with self.assertRaises(ValueError):helper.execute({'operation':'remove','confirmed':True})
    def test_explicit_disconnect_delays_and_keeps_normal_networking(self):
        with tempfile.TemporaryDirectory() as directory,patch.object(helper,'STATE',Path(directory)/'state.json'),patch.object(helper,'EXPECTED',Path(directory)/'enabled'),patch.object(helper.time,'sleep') as wait,patch.object(helper.Path,'is_file',return_value=True),patch.object(helper,'command',return_value=SimpleNamespace(returncode=0)) as run:
            helper.EXPECTED.touch();helper.worker('disconnect');wait.assert_called_once_with(3)
            run.assert_called_once_with([helper.CLI,'down'],30);self.assertFalse(helper.EXPECTED.exists())
    def test_first_install_uses_only_official_repo_and_no_network_reconfiguration(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory)
            for folder in ['etc','usr/share/keyrings','etc/apt/sources.list.d']:(root/folder).mkdir(parents=True,exist_ok=True)
            (root/'etc/os-release').write_text('ID=debian\nVERSION_CODENAME=trixie\n')
            replies=[SimpleNamespace(returncode=0,stdout=b'binary-key'),SimpleNamespace(returncode=0,stdout=b'official-repository')]
            with patch.object(helper.subprocess,'run',side_effect=replies) as download,patch.object(helper,'command',return_value=SimpleNamespace(returncode=0)) as apt:
                helper.install_client(root)
                self.assertEqual((root/'usr/share/keyrings/tailscale-archive-keyring.gpg').read_bytes(),b'binary-key')
                self.assertEqual((root/'etc/apt/sources.list.d/tailscale.list').read_bytes(),b'official-repository')
                for call in download.call_args_list:self.assertTrue(call.args[0][-1].startswith('https://pkgs.tailscale.com/stable/debian/trixie.'))
                self.assertEqual(apt.call_args_list[-1].args[0],['/usr/bin/apt-get','install','-y','tailscale'])
                self.assertEqual(apt.call_count,2)
    def test_unsupported_install_never_changes_packages(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);(root/'etc').mkdir();(root/'etc/os-release').write_text('ID=other\nVERSION_CODENAME=anything\n')
            with patch.object(helper.subprocess,'run') as run,patch.object(helper,'command') as command:
                with self.assertRaises(ValueError):helper.install_client(root)
                run.assert_not_called();command.assert_not_called()

    def test_connected_status_filters_daemon_payload(self):
        data={'BackendState':'Running','Self':{'Online':True,'KeyExpiry':'2027-01-01'},'TailscaleIPs':['100.79.161.107'],'AuthURL':'https://login.tailscale.com/a/secret','Peer':{'other':'private'}}
        with tempfile.TemporaryDirectory() as directory,patch.object(helper,'STATE',Path(directory)/'state.json'),patch.object(helper,'EXPECTED',Path(directory)/'enabled'),patch.object(helper,'available',return_value=True),patch.object(helper.Path,'is_file',return_value=True),patch.object(helper,'command',side_effect=[SimpleNamespace(returncode=3),SimpleNamespace(stdout=json.dumps(data))]):
            result=helper.status();self.assertEqual(result['state'],'connected');self.assertEqual(result['url'],'http://100.79.161.107/');self.assertIsNone(result['login_url']);self.assertNotIn('Peer',result)
if __name__=='__main__':unittest.main()
