"""Pin just the reviewed catalog changes on top of the previously checked site."""
import json
from pathlib import Path
import re
import subprocess
import time

from kubitori import public_file
from lab_update import DIRECTORY, GUIDE, digest

BASE = 'chameleonjp_lab/'
CATALOG = BASE + 'lab-catalog.js'
ALLOWED = {DIRECTORY, CATALOG, GUIDE, BASE + 'play-start.js', BASE + 'i18n/games-3.js'}


def manifest():
    doc = json.loads(Path(__file__).with_suffix('.json').read_bytes())
    files = doc['files']
    if set(files) != ALLOWED or not re.fullmatch('[0-9a-f]{40}', doc['lab']):
        raise ValueError('Unexpected Amayadori listing inputs')
    for meta in files.values():
        if not meta['edits'] or any(not re.fullmatch('[0-9a-f]{64}', meta[k]) for k in ('before', 'served')):
            raise ValueError('Invalid Amayadori listing change')
    return files


def render(body, meta):
    if digest(body) != meta['before']:
        raise ValueError('Unexpected site before Amayadori listing')
    for old, new in meta['edits']:
        if not old or body.count(old.encode()) != 1:
            raise ValueError('Ambiguous listing patch')
        body = body.replace(old.encode(), new.encode(), 1)
    if digest(body) != meta['served']:
        raise ValueError('Unexpected Amayadori listing content')
    return body


def install(root):
    staged = {root / k: render((root / k).read_bytes(), meta) for k, meta in manifest().items()}
    for path, data in staged.items():
        path.write_bytes(data)


def check_additions(outside):
    for key, meta in manifest().items():
        if outside.get(key) != meta['served']:
            raise ValueError('Unapproved Lab change: ' + key)
        outside[key] = meta['before']


def pair():
    files = manifest()
    return files[CATALOG]['served'], files[DIRECTORY]['served']


def verify_live(fetch=public_file):
    required = {'https://chameleonjp.com/' + k: meta['served'] for k, meta in manifest().items()}
    # Two shared paths now include the verified Running Farmer counter.
    from kubitori_counts import SENDER, BATCHED, FRESH
    from story_hidden import PUBLIC
    required['https://chameleonjp.com/' + SENDER] = BATCHED
    required.update({'https://chameleonjp.com/' + k: value for k, value in PUBLIC.items()})
    required['https://chameleonjp.com/' + DIRECTORY] = FRESH
    required['https://chameleonjp.com/' + BASE] = FRESH
    required['https://chameleonjp.com/' + CATALOG + '?v=' + PUBLIC[CATALOG][:12]] = PUBLIC[CATALOG]
    if fetch is public_file:
        from canonical import PINS
        del required['https://chameleonjp.com/' + CATALOG + '?v=' + PUBLIC[CATALOG][:12]]
        for key in (CATALOG, SENDER, DIRECTORY):
            required['https://chameleonjp.com/' + key] = PINS['published'][key]
        required['https://chameleonjp.com/' + BASE] = PINS['published'][DIRECTORY]
    versions = set()
    def matches(url, value):
        from kubitori_card import title_edit
        data = fetch(url)[0]
        key = url.removeprefix('https://chameleonjp.com/')
        if fetch is public_file and key in (SENDER, BASE, DIRECTORY):
            if key != SENDER:
                versions.add(digest(data))
            return digest(data) == value
        if key in (GUIDE, SENDER):
            from usagi_lab import original
            data = original(key, data)
        if key in (BASE, DIRECTORY):
            from counts_browser_origin import restore_title_version
            versions.add(digest(data))
            data = restore_title_version(data)
        if key in (BASE, DIRECTORY, GUIDE):
            data = title_edit(GUIDE if key == GUIDE else DIRECTORY, data, reverse=True)
        return digest(data) == value

    for wait in (0, 5, 15, 30):
        time.sleep(wait)
        try:
            versions.clear()
            if all(matches(url, value) for url, value in required.items()) and len(versions) == 1:
                print('Verified story withdrawal, translations and play receiver')
                return
        except (ValueError, OSError, subprocess.SubprocessError):
            pass
    raise ValueError('Lab release has not reached all Amayadori paths')


def unlisted_guide(body):
    from usagi_lab import original
    body = original(GUIDE, body)
    if b'id="title-inu_to_amayadori"' not in body:
        return body
    meta = manifest()[GUIDE]
    if digest(body) != meta['served']:
        raise ValueError('Unrecognized public guide')
    restored = body
    for old, new in reversed(meta['edits']):
        if not new or restored.count(new.encode()) != 1:
            raise ValueError('Unexpected Amayadori guide structure')
        restored = restored.replace(new.encode(), old.encode(), 1)
    if render(restored, meta) != body:
        raise ValueError('Guide cannot be reconstructed')
    return restored
