import json
from fastapi import APIRouter, HTTPException, Request
from starlette.concurrency import run_in_threadpool
from app.services import library
from app.services.network_admin import authorized
from app.services.library_events import emit

router = APIRouter(prefix='/library', tags=['Library'])

@router.get('/maintenance')
def maintenance_status():
    from app.services.maintenance import snapshot
    return snapshot()

@router.post('/retention')
async def retention_settings(request: Request):
    await check_password(request)
    if request.headers.get('content-type','').split(';')[0]!='application/json':raise HTTPException(415,'JSON required')
    raw=bytearray()
    async for chunk in request.stream():
        raw.extend(chunk)
        if len(raw)>2048:raise HTTPException(413,'Request too large')
    try:
        payload=json.loads(raw)
        from tools.edition_retention import policy
        value=policy({'retention':payload})
        from app.services.publisher_review import invoke
        return await run_in_threadpool(invoke,{'action':'retention_policy','retention':value})
    except (ValueError,OSError) as error:raise HTTPException(400,str(error)) from None

@router.get('/activity')
def activity():
    from app.services.library_activity import snapshot
    return snapshot()


@router.get('/publisher-review/{asset_id}')
def publisher_review_status(asset_id: str):
    from app.services.publisher_review import status
    try: return status(asset_id)
    except (ValueError, OSError) as error: raise HTTPException(400, str(error)) from None

@router.post('/publisher-review')
async def publisher_review(request: Request):
    await check_password(request)
    if request.headers.get('content-type','').split(';')[0] != 'application/json': raise HTTPException(415, 'JSON required')
    body=bytearray()
    async for chunk in request.stream():
        body.extend(chunk)
        if len(body)>2048: raise HTTPException(413, 'Request too large')
    try:
        payload=json.loads(body)
        if not isinstance(payload,dict) or set(payload)!={'asset_id','decision','job'}: raise ValueError('Invalid review request')
        from app.services.publisher_review import invoke
        return await run_in_threadpool(invoke,payload)
    except (ValueError,OSError) as error: raise HTTPException(400,str(error)) from None

@router.post('/source-settings')
async def source_settings(request: Request):
    await check_password(request)
    if request.headers.get('content-type','').split(';')[0]!='application/json':raise HTTPException(415,'JSON required')
    raw=bytearray()
    async for chunk in request.stream():
        raw.extend(chunk)
        if len(raw)>2048:raise HTTPException(413,'Request too large')
    try:
        payload=json.loads(raw)
        if not isinstance(payload,dict) or not {'asset_id','state','url'}<=set(payload) or set(payload)-{'asset_id','state','url','snooze_days'}:raise ValueError('Invalid source settings request')
        from app.services.publisher_review import invoke
        return await run_in_threadpool(invoke,dict(payload,action='source_settings'))
    except (ValueError,OSError) as error:raise HTTPException(400,str(error)) from None

@router.get('/changes')
def changes():
    from app.services.collection_changes import snapshot
    return snapshot()

@router.get('')
def inventory():
    return library.inventory()

@router.get('/catalogue')
def catalogue():
    return library.catalogue()

@router.post('/unlock')
async def unlock(request: Request):
    await check_password(request)
    emit('authentication_accepted')
    return {'message':'Library management unlocked.'}

async def check_password(request: Request):
    if not await run_in_threadpool(authorized, request.headers.get('authorization','')[:2049]):
        emit('authentication_rejected')
        raise HTTPException(401, 'Password not accepted. Use the Ark caretaker password used for network settings, rather than the Wi-Fi password or Pi login password.')

@router.post('/install')
async def install(request: Request):
    return await mutation(request,'install')

@router.post('/remove')
async def remove(request: Request):
    return await mutation(request,'remove')

@router.post('/restore')
async def restore(request: Request):
    return await mutation(request,'restore')

@router.post('/prefer')
async def prefer(request: Request):
    return await mutation(request,'prefer')

async def mutation(request: Request, action: str):
    from app.services.library_activity import snapshot
    if snapshot()['busy']: raise HTTPException(409, 'A library update is running. Follow its progress above; browsing remains available.')
    await check_password(request)
    if request.headers.get('content-type','').split(';')[0] != 'application/json':
        raise HTTPException(415, 'JSON required')
    body = bytearray()
    async for chunk in request.stream():
        body.extend(chunk)
        if len(body)>2048:
            raise HTTPException(413, 'Request too large')
    try:
        payload=json.loads(body)
        fields={'install':{'repository_id','release','bytes'},'remove':{'asset_id','relative_path','bytes'},'restore':{'asset_id'},'prefer':{'repository_id','variant_id'}}
        if not isinstance(payload,dict) or set(payload)!=fields[action]:
            raise ValueError('Invalid library request')
        if action!='install':
            payload['action']=action
        return await run_in_threadpool(library.install,payload)
    except (ValueError, OSError) as error:
        raise HTTPException(400,str(error)) from None


@router.post('/webpage-review')
async def webpage_review(request: Request):
    await check_password(request)
    if request.headers.get('content-type','').split(';')[0]!='application/json':raise HTTPException(415,'JSON required')
    body=bytearray()
    async for chunk in request.stream():
        body.extend(chunk)
        if len(body)>1024:raise HTTPException(413,'Request too large')
    try:
        payload=json.loads(body)
        if not isinstance(payload,dict) or set(payload)!={'id','sha256'} or not all(isinstance(v,str) for v in payload.values()):raise ValueError('Invalid review request')
        from app.services.browser_reviews import confirm_webpage_review
        result=await run_in_threadpool(confirm_webpage_review,payload['id'],payload['sha256'])
        emit('webpage_review_recorded')
        return result
    except (ValueError,OSError) as error:raise HTTPException(400,str(error)) from None
