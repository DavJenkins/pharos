"""Fixed private Home Assistant settings; never exported with content configuration."""
import fcntl
import hashlib
import json
import os
from pathlib import Path
import pwd
import secrets
import tempfile
from contextlib import contextmanager
from urllib.parse import urlsplit

CONFIG = Path('/etc/dataark/bugout-ha.json')


def validate_url(value):
    if not isinstance(value, str) or len(value) > 512 or any(ord(c) <= 32 or ord(c) == 127 for c in value) or any(c in value for c in '\\?#'):
        raise ValueError('Use a Home Assistant HTTP(S) base address without spaces.')
    parsed = urlsplit(value)
    try:
        parsed.port
    except ValueError:
        raise ValueError('Invalid Home Assistant port.') from None
    if (parsed.scheme not in ('http', 'https') or not parsed.hostname or parsed.username
            or parsed.password or parsed.query or parsed.fragment or parsed.path not in ('', '/')):
        raise ValueError('Use a Home Assistant HTTP(S) base address without credentials or a path.')
    return value.rstrip('/')


def view(config):
    return {'enabled': config.get('enabled', True) is True,
            'url': config.get('url', ''), 'token_configured': bool(config.get('token')),
            'inbound_configured': bool(config.get('inbound_token_sha256')),
            'outbound_configured': bool(config.get('url') and config.get('token'))}


def updated(config, payload):
    if (not isinstance(payload, dict) or set(payload) - {'action', 'enabled', 'url', 'token', 'create_inbound'}
            or payload.get('action') != 'home_assistant_settings' or type(payload.get('enabled')) is not bool):
        raise ValueError('Invalid Home Assistant settings.')
    result = dict(config)
    result['enabled'] = payload['enabled']
    if 'url' in payload:
        if not isinstance(payload['url'], str):
            raise ValueError('Home Assistant address must be text.')
        result['url'] = validate_url(payload['url']) if payload['url'] else ''
    token = payload.get('token', '')
    if not isinstance(token, str) or len(token) > 1024 or any(ord(c) <= 32 or ord(c) > 126 for c in token):
        raise ValueError('Invalid Home Assistant access token.')
    if token:
        result['token'] = token  # Blank means keep the saved credential.
    if type(payload.get('create_inbound', False)) is not bool:
        raise ValueError('Invalid integration-token request.')
    issued = None
    if payload.get('create_inbound'):
        if result.get('inbound_token_sha256'):
            raise ValueError('An integration token already exists; it has not been replaced.')
        issued = secrets.token_urlsafe(32)
        result['inbound_token_sha256'] = hashlib.sha256(issued.encode()).hexdigest()
    return result, issued


def save(payload):
    if os.geteuid() != 0 and os.environ.get('DATAARK_CONTAINER') != '1':
        raise ValueError('Home Assistant settings require the installed caretaker helper.')
    if CONFIG.parent.is_symlink() or CONFIG.is_symlink():
        raise ValueError('Refusing symlink integration settings.')
    if not CONFIG.parent.is_dir():
        raise ValueError('Home Assistant private configuration directory is not installed.')
    # Serialize with other caretaker saves without locking any library operations.
    lock_path = CONFIG.parent / '.home-assistant.lock'
    if lock_path.is_symlink():
        raise ValueError('Refusing symlink integration lock.')
    with lock_path.open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        current = json.loads(CONFIG.read_text()) if CONFIG.exists() else {}
        value, issued = updated(current, payload)
        gid = pwd.getpwnam('admin').pw_gid
        name = None
        try:
            with tempfile.NamedTemporaryFile(dir=CONFIG.parent, delete=False) as stream:
                name = Path(stream.name)
                os.fchmod(stream.fileno(), 0o640)
                if os.geteuid() == 0:
                    os.fchown(stream.fileno(), 0, gid)
                stream.write((json.dumps(value, indent=2) + '\n').encode())
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(name, CONFIG)
            with _directory(CONFIG.parent) as directory:
                os.fsync(directory)
        finally:
            if name is not None:
                name.unlink(missing_ok=True)
    response = view(value)
    if issued:
        response['integration_token'] = issued  # Once, only for an explicit caretaker request.
    return response


@contextmanager
def _directory(path):
    descriptor = os.open(path, os.O_RDONLY | os.O_DIRECTORY)
    try:
        yield descriptor
    finally:
        os.close(descriptor)
