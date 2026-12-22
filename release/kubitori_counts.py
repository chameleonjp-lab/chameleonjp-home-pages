"""The Running Farmer counter on top of the approved #63 directory and sender."""
from lab_update import DIRECTORY, digest
import amayadori_lab

PINS = amayadori_lab.manifest()
LISTED = PINS[DIRECTORY]['served']

COUNTED = '6fa257f92b285ba6a162a2aa751ae5a1a09f7138adda0d376b50f3bd94a3be12'
SENDER = 'chameleonjp_lab/play-start.js'
BATCHED = 'e152007c6d0460cc1111fe3c78bfac9b7fa402e25aef4c58e099641e08f030ee'


def sender(data):
    if digest(data) != PINS[SENDER]['served']:
        raise ValueError('Unexpected start sender')
    # Same two edits as Lab #305, without changing any other title's policy.
    data = data.replace(b'const optionalListModes = new Set([', b"const optionalListModes = new Set([\n  'kubitori_hyakushou',")
    data = data.replace(b'(play.slug!==ROTATION_REVERSI||now>=play.time+minute)',
                        b"((play.slug!==ROTATION_REVERSI&&play.slug!=='kubitori_hyakushou')||now>=play.time+minute)")
    if digest(data) != BATCHED:
        raise ValueError('Unexpected Running Farmer batching policy')
    return data


def with_count(data):
    if digest(data) != LISTED:
        raise ValueError('Unexpected directory before Running Farmer counting')
    # The existing count-only UI also handles a stale snapshot without this key.
    marker = b'game?.slug === "inu_to_amayadori";'
    if data.count(marker) != 1:
        raise ValueError('Missing unique count-only selector')
    return data.replace(marker, b'game?.slug === "inu_to_amayadori" || game?.slug === "kubitori_hyakushou";', 1)


def install(root):
    scripts = sender((root / SENDER).read_bytes())
    page = with_count((root / DIRECTORY).read_bytes())
    if digest(page) != COUNTED:
        raise ValueError('Unexpected Running Farmer counter')
    (root / SENDER).write_bytes(scripts)
    (root / DIRECTORY).write_bytes(page)


def check(outside):
    if outside.get(SENDER) != BATCHED or outside.get(DIRECTORY) != COUNTED:
        raise ValueError('Incomplete Running Farmer counter')
    outside[SENDER] = PINS[SENDER]['served']
    outside[DIRECTORY] = LISTED
