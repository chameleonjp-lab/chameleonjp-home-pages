"""A narrow, reproducible Lab update on top of the reviewed site inventory."""
from hashlib import sha256
import json
from pathlib import Path

LAB = 'chameleonjp_lab/'
GUIDE = LAB + 'games.html'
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
    result[GUIDE] = digest(insert_card(guide))
    return result

GUIDE_AFTER = '3933f2b6789640e96cc7fcb47f9ac4ada1275dbc0511750cb8982d36d9500a86'
IMAGE = '5ba0c44ef5ad27814e2da101ce6af9e552f996ec3ca19f0bf7630454c868de12'


def guide_bytes(data):
    # The existing rendered guide includes works missing from the Git fallback.
    # Accept the previous edition or this exact edition for repeatable builds.
    if digest(data) != GUIDE_AFTER:
        data = insert_card(data)
    if digest(data) != GUIDE_AFTER or data.count(CARD) != 1:
        raise ValueError('Unexpected guide')
    return data
