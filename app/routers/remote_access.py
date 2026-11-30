"""Caretaker-authorized private remote-access controls."""
import json,subprocess
from pathlib import Path
from fastapi import APIRouter,HTTPException,Request
from starlette.concurrency import run_in_threadpool
from app.services.network_admin import authorized
router=APIRouter(prefix='/system/remote-access',tags=['System'])
HELPER='/usr/local/libexec/dataark-remote-access'
def supported():
    return Path(HELPER).is_file() and Path('/run/systemd/system').is_dir() and not Path('/.dockerenv').exists() and not Path('/run/.containerenv').exists()
def invoke(data):
    try:
        reply=subprocess.run(['/usr/bin/sudo','-n','--',HELPER],input=json.dumps(data),capture_output=True,text=True,timeout=25)
        value=json.loads(reply.stdout)
        if not isinstance(value,dict) or not isinstance(value.get('ok'),bool):raise ValueError()
        return value
    except (OSError,ValueError,subprocess.SubprocessError):return {'ok':False,'error':'Remote-access helper unavailable. Ask the Linux administrator to check its installation.'}
async def require_caretaker(request):
    header=request.headers.get('authorization','')
    if len(header)>2048 or not await run_in_threadpool(authorized,header):raise HTTPException(401,'Caretaker password required.')
@router.get('/capability',description='Public availability only. No account or enrollment information is returned.')
def capability():return {'available':supported()}
@router.get('/indicator',description='Public compact indicator: enabled and connection state only. Enrollment URLs and addresses are omitted.')
async def indicator():
    if not supported():return {'enabled':False,'state':'off'}
    result=await run_in_threadpool(invoke,{'operation':'status'})
    if not result.get('ok'):return {'enabled':False,'state':'unknown'}
    return {'enabled':result.get('enabled') is True,'state':result.get('state','unknown')}
@router.get('',description='Requires caretaker Basic authorization. Returns connection state, address, device-key expiry and a vendor sign-in URL only when enrollment is pending.')
async def status(request:Request):
    await require_caretaker(request)
    if not supported():raise HTTPException(409,'Manage remote access on the host.')
    result=await run_in_threadpool(invoke,{'operation':'status'})
    if not result.get('ok'):raise HTTPException(409,result.get('error','Remote access unavailable.'))
    return result
@router.post('',description='Requires caretaker Basic authorization. Queues an explicitly confirmed connect, disconnect or enrollment-removal operation; does not route the home subnet or enable an exit node.',openapi_extra={'requestBody':{'required':True,'content':{'application/json':{'schema':{'type':'object','additionalProperties':False,'required':['operation','confirmed'],'properties':{'operation':{'type':'string','enum':['connect','disconnect','remove']},'confirmed':{'type':'boolean','const':True}}}}}}})
async def control(request:Request):
    await require_caretaker(request)
    if request.headers.get('content-type','').split(';')[0].strip().lower()!='application/json':raise HTTPException(415,'JSON request required.')
    body=bytearray()
    async for chunk in request.stream():
        body.extend(chunk)
        if len(body)>512:raise HTTPException(413,'Request too large.')
    try:data=json.loads(body)
    except (ValueError,UnicodeError):raise HTTPException(400,'Invalid JSON.') from None
    if not isinstance(data,dict) or set(data)!={'operation','confirmed'} or data['operation'] not in ('connect','disconnect','remove') or data['confirmed'] is not True:raise HTTPException(400,'Confirm a supported remote-access operation explicitly.')
    if not supported():raise HTTPException(409,'Manage remote access on the host.')
    result=await run_in_threadpool(invoke,data)
    if not result.get('ok'):raise HTTPException(409,result.get('error','Remote-access change could not be queued.'))
    return result
