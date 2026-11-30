#!/usr/bin/env python3
"""Fixed-scope root helper for owner-enabled Tailscale access."""
import ipaddress,json,os,re,socket,subprocess,sys,time
try:import fcntl
except ImportError:fcntl=None
from pathlib import Path
from urllib.parse import urlsplit
STATE=Path('/run/dataark-remote-access/state.json')
HELPER='/usr/local/libexec/dataark-remote-access'
CLI='/usr/bin/tailscale'
EXPECTED=Path('/var/lib/dataark/remote-access-enabled')
OPERATIONS=('connect','disconnect','remove')

def command(args,timeout=15):
    return subprocess.run(args,capture_output=True,text=True,timeout=timeout,check=False)

def save(**value):
    STATE.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
    temp=STATE.with_suffix('.new');temp.write_text(json.dumps(value)+'\n');temp.chmod(0o600);temp.replace(STATE)

def auth_url(value):
    if not isinstance(value,str):return None
    p=urlsplit(value)
    return value if p.scheme=='https' and p.netloc=='login.tailscale.com' and p.path.startswith('/a/') else None

def available():
    return Path('/run/systemd/system').is_dir() and not Path('/.dockerenv').exists() and not Path('/run/.containerenv').exists()

def status():
    result={'ok':True,'available':available(),'installed':Path(CLI).is_file(),'state':'off','address':None,'url':None,'login_url':None,'key_expiry':None,'enabled':EXPECTED.exists(),'phase':None,'message':''}
    try:job=json.loads(STATE.read_text())
    except (OSError,ValueError):job={}
    active=command(['/usr/bin/systemctl','is-active','--quiet','dataark-remote-access.service']).returncode==0
    if active:result.update(phase=job.get('phase','working'),message=job.get('message','Working…'))
    elif job.get('phase')=='failed':result.update(phase='failed',message=job.get('message','Remote access could not be changed.'))
    if not result['installed']:return result
    reply=command([CLI,'status','--json'])
    try:data=json.loads(reply.stdout)
    except ValueError:return result
    backend=data.get('BackendState');me=data.get('Self') or {}
    if backend=='Running':
        result['state']='connected' if me.get('Online') else 'offline'
        result['enabled']=True
        for value in data.get('TailscaleIPs') or []:
            try:ip=ipaddress.ip_address(value)
            except ValueError:continue
            if ip.version==4 and ip in ipaddress.ip_network('100.64.0.0/10'):
                result.update(address=str(ip),url='http://'+str(ip)+'/');break
        result['key_expiry']=me.get('KeyExpiry')
        if not active:result.update(phase=None,message='')
    elif backend in ('NeedsLogin','NeedsMachineAuth'):
        result['state']='needs_approval' if backend=='NeedsMachineAuth' else 'needs_login'
        result['login_url']=auth_url(data.get('AuthURL')) or auth_url(job.get('login_url'))
    elif backend=='Stopped':result['state']='off'
    return result

def connect_arguments():
    host=socket.gethostname()
    if not re.fullmatch(r'[a-zA-Z0-9][a-zA-Z0-9-]{0,62}',host):host='dataark'
    return [CLI,'up','--timeout=12s','--accept-dns=false','--accept-routes=false','--advertise-routes=','--advertise-exit-node=false','--exit-node=','--ssh=false','--hostname='+host]

def install_client(root=Path('/')):
    info=(root/'etc/os-release').read_text()
    if not re.search(r'^ID=(?:debian|raspbian)$',info,re.M):raise ValueError('Install Tailscale on the host using its official instructions first.')
    match=re.search(r'^VERSION_CODENAME=["\']?([a-z]+)',info,re.M)
    if not match or match[1] not in ('bookworm','trixie'):raise ValueError('Install Tailscale on this distribution using its official instructions first.')
    distro='raspbian' if re.search(r'^ID=raspbian$',info,re.M) else 'debian'
    base='https://pkgs.tailscale.com/stable/'+distro+'/'+match[1]
    for suffix,target in [('.noarmor.gpg','/usr/share/keyrings/tailscale-archive-keyring.gpg'),('.tailscale-keyring.list','/etc/apt/sources.list.d/tailscale.list')]:
        out=subprocess.run(['/usr/bin/curl','--fail','--silent','--show-error','--location','--proto','=https',base+suffix],capture_output=True,timeout=60)
        if out.returncode:raise ValueError('Could not download the official Tailscale package repository.')
        path=root/target.lstrip('/')
        if path.is_symlink():raise ValueError('Refusing a linked package configuration file.')
        if path.exists() and suffix.endswith('.list') and path.read_bytes()!=out.stdout:raise ValueError('Existing Tailscale package repository differs; ask the Linux administrator to review it.')
        path.write_bytes(out.stdout)
        path.chmod(0o644)
    update=command(['/usr/bin/apt-get','update','-o','Dir::Etc::sourcelist=/etc/apt/sources.list.d/tailscale.list','-o','Dir::Etc::sourceparts=-','-o','APT::Get::List-Cleanup=0'],180)
    if update.returncode:raise ValueError('Could not refresh the Tailscale package list. Try again when internet is available.')
    install=command(['/usr/bin/apt-get','install','-y','tailscale'],300)
    if install.returncode:raise ValueError('Tailscale installation failed. Ask the Linux administrator to check package management.')

def worker(operation):
    try:
        if operation=='connect':
            EXPECTED.parent.mkdir(parents=True,exist_ok=True);EXPECTED.touch(mode=0o600)
            if not Path(CLI).is_file():save(phase='installing',message='Installing Tailscale from its official repository…');install_client()
            save(phase='connecting',message='Connecting to Tailscale…')
            if command(['/usr/bin/systemctl','enable','--now','tailscaled']).returncode:raise ValueError('Could not start Tailscale.')
            reply=command(connect_arguments(),25)
            current=status()
            if current['state'] in ('connected','offline'):save(phase='complete',message='');return
            login=current.get('login_url')
            if not login:
                match=re.search(r'https://login\.tailscale\.com/a/[a-zA-Z0-9]+',reply.stdout+reply.stderr);login=auth_url(match[0]) if match else None
            if login or current['state']=='needs_approval':save(phase='needs_login',login_url=login,message='Complete Tailscale sign-in and approve this Data Ark.');return
            raise ValueError('Tailscale did not confirm a connection. Check internet access and try again.')
        time.sleep(3)
        EXPECTED.unlink(missing_ok=True)
        if not Path(CLI).is_file():raise ValueError('Tailscale is not installed.')
        reply=command([CLI,'down' if operation=='disconnect' else 'logout'],30)
        if reply.returncode:raise ValueError('Tailscale could not complete the requested change. Check its current status.')
        save(phase='complete',message='')
    except ValueError as error:
        save(phase='failed',message=str(error))
    except (OSError,subprocess.SubprocessError):
        save(phase='failed',message='Remote access could not be changed. Check internet access and the Linux administrator’s service/package diagnostics.')

def execute(data):
    if not isinstance(data,dict):raise ValueError('Invalid request.')
    if data=={'operation':'status'}:return status()
    if set(data)!={'operation','confirmed'} or data['operation'] not in OPERATIONS or data['confirmed'] is not True:raise ValueError('Explicit confirmation of a supported operation is required.')
    if not available():raise ValueError('Manage remote access on this deployment’s host.')
    if fcntl is None:raise ValueError('Linux host required.')
    STATE.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
    with (STATE.parent/'operation.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX)
        if command(['/usr/bin/systemctl','is-active','--quiet','dataark-remote-access.service']).returncode==0:raise ValueError('A remote-access operation is already running.')
        save(phase='queued',message='Remote-access change queued.')
        reply=command(['/usr/bin/systemd-run','--unit=dataark-remote-access','--collect','--property=Type=exec','/usr/bin/python3',HELPER,'--worker',data['operation']])
        if reply.returncode:save(phase='failed',message='Could not schedule the remote-access change.');raise ValueError('Could not schedule the remote-access change.')
    return {'ok':True,'queued':True,'operation':data['operation']}

def main():
    if os.geteuid()!=0:raise SystemExit('Root helper required.')
    os.umask(0o077)
    if len(sys.argv)==3 and sys.argv[1]=='--worker' and sys.argv[2] in OPERATIONS:worker(sys.argv[2]);return
    try:
        if len(sys.argv)!=1:raise ValueError('No command-line options accepted.')
        raw=sys.stdin.buffer.read(513)
        if len(raw)>512:raise ValueError('Request too large.')
        print(json.dumps(execute(json.loads(raw))))
    except (ValueError,OSError,subprocess.SubprocessError):print(json.dumps({'ok':False,'error':'Remote-access request could not be completed. Check the current status.'}))
if __name__=='__main__':main()
