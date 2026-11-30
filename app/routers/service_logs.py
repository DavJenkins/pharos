import json
import os
from pathlib import Path
import subprocess
from fastapi import APIRouter,HTTPException,Request
from app.services.network_admin import authorized
from starlette.concurrency import run_in_threadpool

router=APIRouter(prefix='/system/logs',tags=['System'])
HELPER=Path('/usr/local/libexec/dataark-service-logs')


@router.get('/capability')
def capability():return {'available':os.name=='posix' and HELPER.is_file()}


@router.get('')
async def logs(request:Request,service:str='application',window:str='1h'):
    if not await run_in_threadpool(authorized,request.headers.get('authorization','')[:2049]):raise HTTPException(401,'Caretaker authorization required')
    from tools.service_logs_helper import SERVICES,WINDOWS
    if service not in SERVICES or window not in WINDOWS:raise HTTPException(400,'Choose a listed service and time range')
    def read():return subprocess.run(['/usr/bin/sudo','-n','--',str(HELPER)],input=json.dumps({'service':service,'window':window}),text=True,capture_output=True,timeout=12)
    try:
        result=await run_in_threadpool(read);data=json.loads(result.stdout)
        if result.returncode:raise HTTPException(503,data.get('error','Logs are unavailable'))
        return data
    except (OSError,ValueError,subprocess.TimeoutExpired):raise HTTPException(503,'Logs are unavailable; try again') from None
