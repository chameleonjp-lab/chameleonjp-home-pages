"""Withdraw only the story listing, after the two shared counters are installed."""
import json
from pathlib import Path

import amayadori_lab as lab
import kubitori_counts as counts
from lab_update import DIRECTORY, GUIDE

CATALOG = lab.CATALOG
FILES = json.loads(Path(__file__).with_suffix('.json').read_bytes())
BEFORE = {CATALOG: lab.pair()[0], DIRECTORY: counts.COUNTED,
          GUIDE: counts.PINS[GUIDE]['served']}
if {k: m['before'] for k, m in FILES.items()} != BEFORE:
    raise ValueError('Unexpected directory before withdrawing the story')
PUBLIC = {k: m['served'] for k, m in FILES.items()}


def install(root):
    staged = {key: lab.render((root / key).read_bytes(), meta) for key, meta in FILES.items()}
    if (b'title-inu_to_amayadori' in staged[GUIDE] or b'#story' in staged[GUIDE]
            or b'slug: "inu_to_amayadori"' in staged[CATALOG]
            or b'["inu_to_amayadori/"' in staged[DIRECTORY]):
        raise ValueError('Unexpected story listing')
    for key, body in staged.items():
        (root / key).write_bytes(body)


def check(outside):
    if any(outside.get(key) != value for key, value in PUBLIC.items()):
        raise ValueError('Unexpected unlisted directory')
    outside.update(BEFORE)
