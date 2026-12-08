"""First-owner setup, gated by a four-digit one-time pairing code supplied with the card."""
import json
import re
from pathlib import Path
import subprocess
from urllib.parse import urlsplit
from fastapi import APIRouter, HTTPException, Request
from starlette.concurrency import run_in_threadpool
from app.services import setup_security
from app.services.network_admin import authorized

router=APIRouter(prefix='/recipient',tags=['First-owner setup'])
STATE=Path('/var/lib/dataark/recipient.json')

@router.get('/status')
def status():
    try:data=json.loads(STATE.read_text())
    except (OSError,ValueError):data={}
    return {'setup_required':data.get('state')=='awaiting_local_password','network_mode':data.get('network_mode','hotspot'),'hostname':data.get('hostname'),'hotspot_ssid':data.get('hotspot_ssid','DataArk')}

def invoke(payload):
    result=subprocess.run(['/usr/bin/sudo','-n','--','/usr/bin/python3','/usr/local/libexec/dataark-recipient','--enroll'],input=json.dumps(payload),capture_output=True,text=True,timeout=15)
    return json.loads(result.stdout)

@router.post('/setup')
async def setup(request:Request):
    origin=request.headers.get('origin')
    if origin and urlsplit(origin).netloc != request.headers.get('host'):raise HTTPException(403,'Open setup directly on this Ark.')
    if request.headers.get('content-type','').split(';')[0]!='application/json':raise HTTPException(415,'JSON required.')
    body=bytearray()
    async for part in request.stream():
        body.extend(part)
        if len(body)>4096:raise HTTPException(413,'Setup request too large.')
    try:
        payload=json.loads(body)
        if not isinstance(payload,dict) or set(payload)!={'code','password','admin_password'} or not all(isinstance(v,str) for v in payload.values()):raise ValueError()
        if not 12<=len(payload['admin_password'])<=256 or not 12<=len(payload['password'])<=256 or not re.fullmatch(r'[0-9]{4}',payload['code']):raise ValueError()
    except (ValueError,TypeError):raise HTTPException(400,'Enter the supplied setup code and a password of 12–256 characters.') from None
    try:result=await run_in_threadpool(invoke,payload)
    except (OSError,ValueError,subprocess.TimeoutExpired):raise HTTPException(503,'Setup is unavailable; try again or use the local terminal.') from None
    kind=result.get('security_event')
    if kind in ('code_rejected','cooldown'):await run_in_threadpool(setup_security.safe_record,kind)
    if result.get('cooldown'):raise HTTPException(429,'Too many incorrect codes. Wait one minute and try again.',headers={'Retry-After':'60'})
    if not result.get('ok'):raise HTTPException(403,'Setup code not accepted, or setup is already complete.')
    await run_in_threadpool(setup_security.safe_record,'setup_completed')
    return {'ok':True}

@router.get('/security')
def security():
    data=setup_security.snapshot();cfg=setup_security.integration()
    return {**data,'outbound_configured':bool(cfg.get('url') and cfg.get('token')), 'integration_enabled':cfg.get('enabled',True) is True}

@router.post('/security/acknowledge')
async def acknowledge(request:Request):
    header=request.headers.get('authorization','')
    if len(header)>2048 or not await run_in_threadpool(authorized,header):raise HTTPException(401,'Caretaker password required.')
    if request.headers.get('content-type','').split(';')[0].strip().lower()!='application/json':raise HTTPException(415,'JSON required.')
    body=bytearray()
    async for part in request.stream():
        body.extend(part)
        if len(body)>10000:raise HTTPException(413,'Request too large.')
    try:
        data=json.loads(body)
        if not isinstance(data,dict) or set(data)!={'ids'}:raise ValueError()
        await run_in_threadpool(setup_security.acknowledge,data['ids'])
    except (ValueError,TypeError):raise HTTPException(400,'Choose the displayed events.') from None
    return {'ok':True}

@router.post('/security/delivered')
async def delivered(request:Request):
    from app.services.bugout import ha_authorized
    header=request.headers.get('authorization','')
    if len(header)>2048 or not await run_in_threadpool(ha_authorized,header):raise HTTPException(401,'Home Assistant integration authorization required.')
    if request.headers.get('content-type','').split(';')[0].strip().lower()!='application/json':raise HTTPException(415,'JSON required.')
    body=bytearray()
    async for part in request.stream():
        body.extend(part)
        if len(body)>10000:raise HTTPException(413,'Request too large.')
    try:
        data=json.loads(body)
        if not isinstance(data,dict) or set(data)!={'ids'}:raise ValueError()
        await run_in_threadpool(setup_security.delivered,data['ids'])
    except (ValueError,TypeError):raise HTTPException(400,'Choose the displayed events.') from None
    return {'ok':True}
