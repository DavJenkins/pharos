"""Bound disposable map range caches; callers must hold publisher/content locks.

Keep the selected edition and one most recent other edition for resumption.
Never traverse links or touch installed maps, review payloads or retained editions.
"""
from datetime import date
from pathlib import Path
import re
import shutil


def disposable(directory):
    if directory.is_symlink() or not directory.is_dir():
        return False
    try:
        date.fromisoformat(directory.name)
    except ValueError:
        return False
    return all(not p.is_symlink() and p.is_file() and
               (p.name == 'source.json' or re.fullmatch(r'\d+-\d+\.(bin|part)', p.name))
               for p in directory.iterdir())


def prune_map_caches(mount, selected, *, apply=True):
    date.fromisoformat(selected)
    parent = Path(mount) / '.publisher-review-cache'
    if parent.is_symlink():
        raise ValueError('Map cache directory cannot be a symlink')
    if not parent.is_dir():
        return []
    candidates = sorted((p for p in parent.iterdir() if disposable(p)),
                        key=lambda p: p.name, reverse=True)
    other = next((p.name for p in candidates if p.name != selected), None)
    removed = []
    for path in candidates:
        if path.name in (selected, other):
            continue
        removed.append(path.name)
        if apply:
            shutil.rmtree(path)
    return removed
