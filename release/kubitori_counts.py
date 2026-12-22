"""The Running Farmer counter on top of the approved #61 directory and sender."""
from lab_update import DIRECTORY, PINS, digest
from kubitori_card import LISTED

COUNTED = 'd5f55bee853dea1747643616eaa90d0d724e6a6524ef8d781d7ee175013b7a66'
SENDER = 'chameleonjp_lab/play-start.js'
BATCHED = '1c6ce44e79807e212fb9c50d30a268c64d43d60f010c1df3ff8f7682c8a198f1'


def sender(data):
    if digest(data) != PINS['files'][SENDER]['served']:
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
    # Reuse the existing count-only UI, including the unmeasured state when
    # an older snapshot lacks this key. Other games retain their handlers.
    s = data.decode()
    s = s.replace('if (game?.slug === "head_spinner") {',
                  'if (game?.slug === "head_spinner" || game?.slug === "kubitori_hyakushou") {')
    s = s.replace('Object.hasOwn(doc.stats, "head_spinner")', 'Object.hasOwn(doc.stats, game.slug)')
    s = s.replace('normalizeStats(doc?.stats?.head_spinner, true)', 'normalizeStats(doc?.stats?.[game.slug], true)')
    s = s.replace('if (game.slug === "head_spinner")',
                  'if (game.slug === "head_spinner" || game.slug === "kubitori_hyakushou")')
    s = s.replace('game.slug !== "head_spinner"', 'game.slug !== "head_spinner" && game.slug !== "kubitori_hyakushou"')
    for prefix in ('plays-box-', 'plays-'):
        s = s.replace('id="' + prefix + 'head_spinner"', 'id="' + prefix + '${escapeHtml(game.slug)}"')
    return s.encode()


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
    outside[SENDER] = PINS['files'][SENDER]['served']
    outside[DIRECTORY] = LISTED
