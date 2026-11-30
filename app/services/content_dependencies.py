"""Small content/reader dependency projection; never inspects users' keys."""
from functools import lru_cache
from pathlib import Path
import shutil
import time


@lru_cache(maxsize=1)
def host_capabilities(minute):
    from app.services.health import kiwix_state
    return {'kiwix':kiwix_state()=='running','gnupg':bool(shutil.which('gpg'))}


def assess(manifest,root,capabilities=None,installed_ids=None):
    root=Path(root)
    installed=installed_ids if installed_ids is not None else {a['id'] for a in manifest['assets'] if not a.get('removed') and (root/a['relative_path']).is_file()}
    capabilities=host_capabilities(int(time.time()//60)) if capabilities is None else capabilities
    warnings={}
    for a in manifest['assets']:
        if a['id'] not in installed:continue
        messages=[]
        for required in a.get('requires_assets',[]):
            if required not in installed:messages.append('Required local resource is not installed: '+required)
        for required in a.get('requires_capabilities',[]):
            if not capabilities.get(required,False):messages.append('Required host capability is unavailable: '+required)
        if a['relative_path'].lower().endswith('.zim') and not capabilities.get('kiwix',False):
            messages.append('The browser archive reader is unavailable. Restore Kiwix service or use a compatible local reader with the original archive.')
        if messages:warnings[a['id']]=list(dict.fromkeys(messages))
    return warnings
