"""Appliance references are public; caretaker authorization protects changes."""
import json
import tempfile
import subprocess
import zipfile
from pathlib import Path
from urllib.parse import urlsplit
from fastapi import APIRouter, BackgroundTasks, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from starlette.concurrency import run_in_threadpool
from app.services import personal_reference as library
from app.services.network_admin import authorized

router=APIRouter(prefix='/personal-reference',tags=['Personal Reference Library'])


async def caretaker(request):
    if not await run_in_threadpool(authorized,request.headers.get('authorization','')[:2049]):
        raise HTTPException(401,'Unlock with the caretaker password.')
    origin=request.headers.get('origin')
    if origin and urlsplit(origin).netloc!=request.headers.get('host'):
        raise HTTPException(403,'Open Personal References on this Data Ark.')


async def call(function,*args):
    try:return await run_in_threadpool(function,*args)
    except (ValueError,KeyError,TypeError,subprocess.SubprocessError,zipfile.BadZipFile) as error:raise HTTPException(400,str(error)) from None
    except OSError:raise HTTPException(503,'Private reference storage is unavailable.') from None


async def body(request,limit,content_type):
    if request.headers.get('content-type','').split(';')[0].strip().lower()!=content_type:raise HTTPException(415,'Unsupported file type')
    value=bytearray()
    async for chunk in request.stream():
        value.extend(chunk)
        if len(value)>limit:raise HTTPException(413,'Upload exceeds the size limit')
    return bytes(value)


@router.get('')
async def inventory(request:Request):
    from fastapi.responses import JSONResponse
    return JSONResponse(await call(library.snapshot),headers={'Cache-Control':'no-store'})


@router.get('/configuration')
async def configuration(request:Request):
    await caretaker(request)
    def read():
        with library.connect() as db:return library.configuration(db)
    from fastapi.responses import JSONResponse
    return JSONResponse(await call(read),headers={'Cache-Control':'no-store'})


@router.post('/preview')
async def preview(request:Request):
    await caretaker(request)
    raw=await body(request,1024**2,'application/json')
    try:config=json.loads(raw)
    except (ValueError,UnicodeError):raise HTTPException(400,'Invalid JSON configuration') from None
    return await call(library.preview,config)


def run_update(job):
    try:library.update(job)
    except Exception:pass  # Its private job record reports failure without server-log payloads.


@router.post('/approve')
async def approve(request:Request,tasks:BackgroundTasks):
    await caretaker(request)
    raw=await body(request,1024,'application/json')
    try:
        value=json.loads(raw)
        if set(value)!={'token'} or not isinstance(value['token'],str):raise ValueError()
    except (ValueError,TypeError):raise HTTPException(400,'Approve a current preview') from None
    result=await call(library.approve,value['token'])
    try:job=await run_in_threadpool(library.queue)
    except ValueError:
        result['message']+=' The active check continues; new references remain due for automatic acquisition.'
    else:
        tasks.add_task(run_update,job)
        if job['documents']:result['message']+=' Managed documents are being acquired automatically.'
    return result


@router.post('/update')
async def update(request:Request,tasks:BackgroundTasks):
    await caretaker(request)
    if await body(request,32,'application/json')!=b'{}':raise HTTPException(400,'Unexpected update options')
    job=await call(library.queue,True)
    tasks.add_task(run_update,job)
    return {k:v for k,v in job.items() if k!='documents'}


@router.post('/documents/{document}')
async def upload(document:str,request:Request):
    await caretaker(request)
    data=await body(request,library.MAX_FILE,'application/pdf')
    return await call(library.upload,document,data)


@router.get('/documents/{document}')
async def document(document:str,request:Request,version:str|None=None):
    path=await call(library.document_path,document,version)
    return FileResponse(path,media_type='application/pdf',filename=document+'.pdf',headers={'Cache-Control':'no-store','X-Content-Type-Options':'nosniff'})


@router.post('/equipment/{product}/label')
async def label_photo(product:str,request:Request):
    await caretaker(request)
    content_type=request.headers.get('content-type','').split(';')[0].strip().lower()
    if content_type not in ('image/jpeg','image/png'):raise HTTPException(415,'Choose a JPEG or PNG photo')
    data=await body(request,12*1024**2,content_type)
    return JSONResponse(await call(library.label_photo,product,data,request.headers.get('x-dataark-label-read')!='skip'),headers={'Cache-Control':'no-store'})


@router.post('/manual-candidates')
async def manual_candidates(request:Request):
    await caretaker(request)
    raw=await body(request,2048,'application/json')
    try:
        value=json.loads(raw)
        if not isinstance(value,dict) or set(value)!={'url'}:raise ValueError()
    except (ValueError,TypeError):raise HTTPException(400,'Choose a manufacturer manuals page') from None
    return JSONResponse(await call(library.manual_candidates,value['url']),headers={'Cache-Control':'no-store'})


@router.post('/inspect-manual')
async def inspect_manual(request:Request):
    await caretaker(request)
    raw=await body(request,4096,'application/json')
    try:
        value=json.loads(raw)
        if not isinstance(value,dict) or set(value)!={'product','url','match_text'}:raise ValueError()
    except (ValueError,TypeError):raise HTTPException(400,'Choose equipment, a publisher PDF address and a model or publication number') from None
    return JSONResponse(await call(library.inspect_manual,value['product'],value['url'],value['match_text']),headers={'Cache-Control':'no-store'})


@router.post('/public-preview')
async def public_preview(request:Request):
    await caretaker(request)
    raw=await body(request,2048,'application/json')
    try:
        value=json.loads(raw)
        if not isinstance(value,dict) or set(value)!={'document','title'}:raise ValueError()
    except (ValueError,TypeError):raise HTTPException(400,'Choose a publisher document and a public reference title') from None
    return JSONResponse(await call(library.public_preview,value['document'],value['title']),headers={'Cache-Control':'no-store'})


@router.post('/publish-reference')
async def publish_reference(request:Request):
    await caretaker(request)
    raw=await body(request,1024,'application/json')
    try:
        value=json.loads(raw)
        if not isinstance(value,dict) or set(value)!={'token','confirm_public'} or value['confirm_public'] is not True or not isinstance(value['token'],str):raise ValueError()
    except (ValueError,TypeError):raise HTTPException(400,'Explicitly confirm the reviewed public reference') from None
    from app.services.library import install
    return JSONResponse(await call(install,{'action':'publish_reference','token':value['token'],'confirm_public':True}),headers={'Cache-Control':'no-store'})


@router.post('/backup')
async def backup(request:Request,tasks:BackgroundTasks):
    await caretaker(request)
    if await body(request,32,'application/json')!=b'{}':raise HTTPException(400,'Unexpected backup options')
    handle=tempfile.NamedTemporaryFile(prefix='.reference-backup-',suffix='.zip',dir=library.STORE,delete=False);target=Path(handle.name);handle.close()
    try:await call(library.backup,target)
    except BaseException:target.unlink(missing_ok=True);raise
    tasks.add_task(target.unlink,missing_ok=True)
    return FileResponse(target,media_type='application/zip',filename='dataark-personal-references.zip',background=tasks,headers={'Cache-Control':'no-store','X-Content-Type-Options':'nosniff'})


@router.post('/restore')
async def restore(request:Request):
    await caretaker(request)
    if request.headers.get('x-dataark-confirm')!='RESTORE':raise HTTPException(400,'Explicitly confirm private reference restoration')
    # Stream the private archive to disk; never collect a 1 GiB backup in RAM.
    if request.headers.get('content-type')!='application/zip':raise HTTPException(415,'Choose a private reference ZIP backup')
    with tempfile.NamedTemporaryFile(prefix='.reference-restore-',suffix='.zip',dir=library.STORE) as file:
        total=0
        async for chunk in request.stream():
            total+=len(chunk)
            if total>library.MAX_BACKUP:raise HTTPException(413,'Backup exceeds 1 GiB')
            await run_in_threadpool(file.write,chunk)
        file.flush()
        return await call(library.restore,Path(file.name))


@router.get('/intake')
async def intake(request:Request):
    await caretaker(request)
    from app.services import browser_intake
    return JSONResponse(await call(browser_intake.snapshot),headers={'Cache-Control':'no-store'})


@router.get('/intake/{token}/file')
async def intake_file(token:str,request:Request):
    await caretaker(request)
    from app.services import browser_intake
    path=await call(browser_intake.document,token)
    if not path.is_file():raise HTTPException(404,'Intake file is unavailable')
    return FileResponse(path,media_type='application/pdf',filename='captured-reference.pdf',headers={'Cache-Control':'no-store','X-Content-Type-Options':'nosniff'})


@router.post('/intake/{token}/preview')
async def intake_preview(token:str,request:Request):
    await caretaker(request)
    raw=await body(request,2048,'application/json')
    try:
        value=json.loads(raw)
        if not isinstance(value,dict) or set(value)!={'title','collection'}:raise ValueError()
    except (ValueError,TypeError):raise HTTPException(400,'Review the title and collection') from None
    from app.services import browser_intake
    return JSONResponse(await call(browser_intake.preview,token,value['title'],value['collection']),headers={'Cache-Control':'no-store'})


@router.post('/intake/{token}/discard')
async def intake_discard(token:str,request:Request):
    await caretaker(request)
    if await body(request,32,'application/json')!=b'{}':raise HTTPException(400,'Unexpected discard options')
    from app.services import browser_intake
    return await call(browser_intake.discard,token)


@router.get('/vehicle-finders')
async def vehicle_finders():
    from app.services import vehicle_reference as vehicles
    return JSONResponse(await call(vehicles.finders),headers={'Cache-Control':'no-store'})


@router.post('/vehicle-photo')
async def vehicle_photo(request:Request):
    await caretaker(request)
    from app.services import vehicle_reference as vehicles
    mime=request.headers.get('content-type','').split(';')[0].strip().lower()
    if mime not in ('image/jpeg','image/png'):raise HTTPException(415,'Choose a JPEG or PNG photo')
    data=await body(request,12*1024**2,mime)
    return JSONResponse(await call(vehicles.photo,data),headers={'Cache-Control':'no-store'})


@router.post('/vehicle-lookup')
async def vehicle_lookup(request:Request):
    await caretaker(request)
    from app.services import vehicle_reference as vehicles
    raw=await body(request,1024,'application/json')
    try:
        value=json.loads(raw)
        if not isinstance(value,dict) or 'vin' not in value or set(value)-{'vin','year'}:raise ValueError()
    except (ValueError,TypeError):raise HTTPException(400,'Enter a confirmed VIN and optional model year') from None
    return JSONResponse(await call(vehicles.decode,value['vin'],value.get('year','')),headers={'Cache-Control':'no-store'})
