"""Reporting incidents in the existing bounded durable lifecycle journal.

Only fixed diagnostic codes, sanitized causes and transitions are recorded.
Repeated checks do not create repeated incidents. Recovery must be observed,
not inferred from a restart. History shares the existing 1,000-event bound.
"""
import json
import logging
import time
import traceback
from app.services import collection_changes as feed

HELP='/docs/20-Administration/Support.html#status-reporting-failures'
CODES={'browser_review_policy':'Browser-review policy','status_api':'Dashboard status','health_api':'Appliance health','maintenance_api':'Maintenance reporting'}
_failure_log_at=0

def transition(code,error=None,*,preserve_cause=False):
    global _failure_log_at
    if code not in CODES:raise ValueError('Unknown reporting diagnostic')
    try:
        key='reporting:'+code
        with feed.database() as db:
            row=db.execute('SELECT payload FROM activity WHERE key=?',(key,)).fetchone()
            prior=json.loads(row[0]) if row else None
        if error is None:
            if not prior or prior['kind']!='incident_opened':return False
            kind='incident_resolved';cause='';title=CODES[code]+' recovered.'
        else:
            kind='incident_opened'
            cause='permission_denied' if isinstance(error,PermissionError) else 'invalid_data' if isinstance(error,(ValueError,KeyError,TypeError)) else 'unavailable'
            title=CODES[code]+' failed ('+cause.replace('_',' ')+'). Open Events and troubleshooting.'
            if prior and prior['kind']==kind and (preserve_cause or prior.get('error_type')==cause):return False
        emitted=feed.record(kind,collection_id='ark-system',action='reporting',operation_id=code,title=title,error_type=cause,activity_key=key)
        if emitted:
            logger=logging.getLogger(__name__)
            if error is None:logger.info('REPORTING_RECOVERED %s; see %s',code,HELP)
            else:
                # Stack locations are useful; exception values, request bodies and URLs are not exported.
                stack='\n'.join(str(frame.filename)+':'+str(frame.lineno)+' in '+frame.name for frame in traceback.extract_tb(error.__traceback__))[-8000:]
                logger.error('REPORTING_FAILED %s cause=%s; see %s\n%s',code,cause,HELP,stack)
        return emitted
    except (OSError,ValueError,KeyError,TypeError,__import__('sqlite3').Error):
        if _failure_log_at==0 or time.monotonic()-_failure_log_at>300:
            logging.getLogger(__name__).error('Reporting incident journal unavailable; inspect Ark application service logs.')
            _failure_log_at=time.monotonic()
        return False

def snapshot():
    value=feed.snapshot(1000)
    history=[e for e in value['events'] if e.get('action')=='reporting'][-100:]
    active=[dict(v,code=k.split(':',1)[1],help_url=HELP) for k,v in value['activity'].items() if k.startswith('reporting:') and v.get('kind')=='incident_opened']
    return {'active':active,'history':history,'retention_events':value['retention_events'],'help_url':HELP}

async def monitor_request(request,call_next):
    from fastapi.responses import JSONResponse
    from starlette.concurrency import run_in_threadpool
    path=request.url.path.removeprefix('/api')
    code={'/status':'status_api','/health':'health_api','/library/maintenance':'maintenance_api'}.get(path)
    if code is None:return await call_next(request)
    try:response=await call_next(request)
    except Exception as error:
        await run_in_threadpool(transition,code,error)
        return JSONResponse({'detail':CODES[code]+' failed. Open Events and troubleshooting.','diagnostic_code':code,'help_url':HELP},status_code=500,headers={'Cache-Control':'no-store'})
    if response.status_code>=500:await run_in_threadpool(transition,code,RuntimeError(),preserve_cause=True)
    elif response.status_code<400:await run_in_threadpool(transition,code)
    return response
