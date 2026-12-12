import json
from collections import deque
from pathlib import Path

from fastapi import APIRouter, Query

router = APIRouter(
    prefix="/events",
    tags=["Events"],
)

EVENT_LOG = Path("/var/lib/ark/events.log")


@router.get("")
def events(
    limit: int = Query(100, ge=1, le=1000),
):

    if not EVENT_LOG.exists():
        return []

    with EVENT_LOG.open(encoding="utf-8") as stream:
        lines = deque(stream, maxlen=limit)

    records = []
    for line in lines:
        if not line.strip():
            continue
        try:
            records.append(json.loads(line))
        except json.JSONDecodeError:
            # A writer may not have finished the last record yet.
            continue
    return records


@router.get('/reporting')
def reporting_incidents():
    from app.services.reporting import snapshot
    from fastapi.responses import JSONResponse
    try:return JSONResponse(snapshot(),headers={'Cache-Control':'no-store'})
    except (OSError,__import__('sqlite3').Error,ValueError):
        return JSONResponse({'detail':'Incident history unavailable. Read Ark application service logs.','help_url':'/docs/20-Administration/Support.html#status-reporting-failures'},status_code=503,headers={'Cache-Control':'no-store'})
