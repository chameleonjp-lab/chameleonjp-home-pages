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
