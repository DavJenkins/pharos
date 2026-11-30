"""Small aggregate counters sampled by the existing minute usage collector.
No packet payloads, addresses, connections or traffic history are retained.
"""
import json
from pathlib import Path
import subprocess

TABLE='dataark_accounting'

def command(args,**kwargs):
 return subprocess.run(args,capture_output=True,text=True,timeout=4,**kwargs)

def forwarding(ap):
 if not ap or any(c not in 'abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_.-' for c in ap):return {}
 result=command(['/usr/sbin/nft','-j','list','table','inet',TABLE])
 if result.returncode:
  rules=f'''add table inet {TABLE}
add counter inet {TABLE} hotspot_sent
add counter inet {TABLE} hotspot_received
add chain inet {TABLE} transit {{ type filter hook forward priority 10; policy accept; }}
add rule inet {TABLE} transit iifname "{ap}" counter name hotspot_sent
add rule inet {TABLE} transit oifname "{ap}" counter name hotspot_received
'''
  # Counter-only rules: no drop, reject, NAT or routing changes.
  if command(['/usr/sbin/nft','-f','-'],input=rules).returncode:return {}
  result=command(['/usr/sbin/nft','-j','list','table','inet',TABLE])
 if result.returncode:return {}
 return {v['counter']['name']:v['counter']['bytes'] for v in json.loads(result.stdout).get('nftables',[]) if 'counter' in v and 'bytes' in v['counter']}

def interface(name):
 path=Path('/sys/class/net')/name/'statistics'
 try:return {key:int((path/(direction+'_bytes')).read_text()) for key,direction in [('received','rx'),('sent','tx')]}
 except (OSError,ValueError):return None

def accumulate(state,readings,boot,now):
 record=state.setdefault('_network_counters',{'boot':boot,'last':{},'totals':{},'started_at':now})
 for name,current in readings.items():
  previous=record['last'].get(name)
  delta=0 if previous is None else current if record['boot']!=boot or current<previous else current-previous
  record['totals'][name]=record['totals'].get(name,0)+max(0,delta)
 record['last']=readings;record['boot']=boot
 return {'started_at':record['started_at'],'updated_at':now,'bytes':dict(record['totals'])}

def sample(state,now):
 readings={}
 try:
  from wifi_interfaces import interfaces
  readings.update(forwarding(interfaces()[0]))
 except (OSError,ValueError,subprocess.SubprocessError,ImportError):pass
 # Physical interfaces and the logical tunnel are reported separately, not added.
 for path in Path('/sys/class/net').iterdir():
  name=path.name
  if name=='tailscale0' or (path/'device').exists():
   values=interface(name)
   if values:
    for direction,value in values.items():readings[name+'_'+direction]=value
 boot=Path('/proc/sys/kernel/random/boot_id').read_text().strip()
 return accumulate(state,readings,boot,now)
