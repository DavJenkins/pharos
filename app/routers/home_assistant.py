"""Caretaker settings for the optional existing Home Assistant integration."""
import json
import os
from urllib.error import HTTPError
from urllib.request import Request as URLRequest, build_opener, ProxyHandler, HTTPRedirectHandler
from fastapi import APIRouter, HTTPException, Request, Response
from fastapi.routing import APIRoute
from starlette.concurrency import run_in_threadpool
from app.services.bugout import integration
from app.routers.library import check_password
from app.services.publisher_review import invoke
from tools.home_assistant_config import view, validate_url

class PrivateRoute(APIRoute):
    def get_route_handler(self):
        handler = super().get_route_handler()
        async def no_store(request):
            try:
                result = await handler(request)
            except HTTPException as error:
                error.headers = {**(error.headers or {}), 'Cache-Control': 'no-store'}
                raise
            result.headers['Cache-Control'] = 'no-store'
            return result
        return no_store


router = APIRouter(prefix='/system/home-assistant', tags=['System'], route_class=PrivateRoute)


@router.get('/status')
def status(response: Response):
    response.headers['Cache-Control'] = 'no-store'
    return {'enabled': integration().get('enabled', True) is True}


@router.get('')
async def settings(request: Request, response: Response):
    response.headers['Cache-Control'] = 'no-store'
    await check_password(request)
    return view(integration())


@router.post('')
async def configure(request: Request, response: Response):
    response.headers['Cache-Control'] = 'no-store'
    await check_password(request)
    if request.headers.get('content-type', '').split(';')[0] != 'application/json':
        raise HTTPException(415, 'JSON required')
    raw = bytearray()
    async for chunk in request.stream():
        raw.extend(chunk)
        if len(raw) > 2048:
            raise HTTPException(413, 'Request too large')
    try:
        payload = json.loads(raw)
        if not isinstance(payload, dict) or 'action' in payload:
            raise ValueError('Invalid Home Assistant settings.')
        from tools.home_assistant_config import updated
        updated(integration(), dict(payload, action='home_assistant_settings'))
        if os.environ.get('DATAARK_CONTAINER') == '1':
            from tools.home_assistant_config import save
            return await run_in_threadpool(save, dict(payload, action='home_assistant_settings'))
        return await run_in_threadpool(invoke, dict(payload, action='home_assistant_settings'))
    except (ValueError, OSError):
        raise HTTPException(400, 'Settings were not saved. Check the address and fields, or inspect the Ark service log.') from None


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def connection_test():
    config = integration()
    if config.get('enabled', True) is not True:
        return {'ok': False, 'message': 'Home Assistant integration is disabled.'}
    if not config.get('url') or not config.get('token'):
        return {'ok': False, 'message': 'Save a Home Assistant address and access token first.'}
    try:
        url = validate_url(config['url'])
        request = URLRequest(url + '/api/', headers={'Authorization': 'Bearer ' + config['token']})
        with build_opener(ProxyHandler({}), NoRedirect()).open(request, timeout=4) as result:
            data = json.loads(result.read(4097))
            if result.status != 200 or data.get('message') != 'API running.':
                raise ValueError()
        return {'ok': True, 'message': 'Connected. Home Assistant accepted the saved access token. No events or actions were sent.'}
    except HTTPError as error:
        return {'ok': False, 'message': 'Home Assistant rejected the access token.' if error.code in (401, 403) else 'Home Assistant returned an unexpected response. Redirects are not followed.'}
    except (OSError, ValueError, TypeError, AttributeError):
        return {'ok': False, 'message': 'Could not confirm the connection. Check the saved address, token, and network.'}


@router.post('/test')
async def test(request: Request, response: Response):
    response.headers['Cache-Control'] = 'no-store'
    await check_password(request)
    return await run_in_threadpool(connection_test)
