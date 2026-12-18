"""A narrow, reproducible Lab update on top of the reviewed site inventory."""
from hashlib import sha256
import json
from pathlib import Path

LAB = 'chameleonjp_lab/'
GUIDE = LAB + 'games.html'
DIRECTORY = LAB + 'index.html'
LIST_HEAD_SPINNER = True
PINS = json.loads(Path(__file__).with_name('lab-update.json').read_text())
CARD = PINS['card'].encode()
SLOT = b'<h2 id="action">' + 'アクション'.encode() + b'</h2>\n      <ul>\n'


def digest(data):
    return sha256(data).hexdigest()


def insert_card(data):
    if (data.count(SLOT) != 1 or b'head_spinner' in data or
            digest(data) != PINS['guide_before']):
        raise ValueError('Guide does not match approved baseline')
    return data.replace(SLOT, SLOT + CARD)


def candidate(outside, guide):
    result = dict(outside)
    for key, row in PINS['files'].items():
        if not key.startswith(LAB) or outside[key] != row['before']:
            raise ValueError('Unexpected baseline: ' + key)
        result[key] = row['served']
    result[GUIDE] = digest(guide_for_render(guide_bytes(guide)))
    from review_snapshot import KEY, CURRENT
    result[KEY] = CURRENT
    result['sitemap.xml'] = PINS['sitemap']
    return result

GUIDE_AFTER = '3933f2b6789640e96cc7fcb47f9ac4ada1275dbc0511750cb8982d36d9500a86'
IMAGE = '5ba0c44ef5ad27814e2da101ce6af9e552f996ec3ca19f0bf7630454c868de12'
GUIDE_SERVED = GUIDE_AFTER if LIST_HEAD_SPINNER else PINS['guide_before']
DIRECTORY_MATCH = b'      return GAMES.filter(game => isVisibleGame(game, hasLiveGamesCatalog));'
DIRECTORY_HIDDEN = b'      return GAMES.filter(game => game.slug !== "head_spinner" && isVisibleGame(game, hasLiveGamesCatalog));'


def directory_bytes(data):
    # Restrict only the list projection. The catalog, receipt and statistics paths stay intact.
    if digest(data) != PINS['directory_before'] or data.count(DIRECTORY_MATCH) != 1:
        raise ValueError('Directory does not match approved rendered input')
    runtime = b'i18n/runtime.js?v='
    if data.count(runtime) != 1 or runtime + b'20261128-directory' not in data:
        raise ValueError('Unexpected runtime reference')
    version = PINS['files'][LAB + 'i18n/runtime.js']['served'][:12].encode()
    data = data.replace(runtime + b'20261128-directory', runtime + version, 1)
    if not LIST_HEAD_SPINNER:
        data = data.replace(DIRECTORY_MATCH, DIRECTORY_HIDDEN, 1)
    if digest(data) != PINS['files'][DIRECTORY]['served']:
        raise ValueError('Unexpected directory output')
    return data


def guide_for_render(data):
    # Fetch still normalizes to the hash required by the unchanged input manifest.
    if digest(data) != GUIDE_AFTER or data.count(CARD) != 1:
        raise ValueError('Guide does not match approved rendered input')
    if not LIST_HEAD_SPINNER:
        data = data.replace(CARD, b'', 1)
    if digest(data) != GUIDE_SERVED:
        raise ValueError('Unexpected guide output')
    return data


def guide_bytes(data):
    # The existing rendered guide includes works missing from the Git fallback.
    # Accept the previous edition or this exact edition for repeatable builds.
    if digest(data) != GUIDE_AFTER:
        data = insert_card(data)
    if digest(data) != GUIDE_AFTER or data.count(CARD) != 1:
        raise ValueError('Unexpected guide')
    return data
