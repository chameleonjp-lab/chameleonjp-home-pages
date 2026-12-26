"""Add Santa to the canonical action list and the static game guide."""
from html import escape
import json
from pathlib import Path

from lab_update import DIRECTORY, GUIDE, SLOT
from santa import GAME_ID, NAME, PREFIX, SITE, IMAGE

TITLES, DESCRIPTIONS = json.loads(Path(__file__).with_name('santa_lab_i18n.json').read_bytes())
ITEM = dict(slug=GAME_ID, title=TITLES[0], url=SITE, description=DESCRIPTIONS[0],
            releaseDate='2026-12-26', displayOrder=83, isActive=True, playOnly=True)


def payload(value):
    return json.dumps(value, ensure_ascii=False).replace('<', r'\u003c')


WORDS = ('\n  <script>window.LabI18nRows = (window.LabI18nRows || []).concat('
         + payload([TITLES, DESCRIPTIONS]) + ');</script>')
ENTRY = f'''        <li itemprop="mentions" itemscope itemtype="https://schema.org/VideoGame">
          <h3 id="title-{GAME_ID}"><a itemprop="url" href="{SITE}"><img class="guide-cover" itemprop="image" src="{SITE}{IMAGE}" width="1200" height="630" alt="" loading="lazy" decoding="async" /><span itemprop="name">{escape(TITLES[0])}</span></a></h3>
          <p itemprop="description">{escape(DESCRIPTIONS[0])}</p>
        </li>
'''
LANGUAGES = ('</title>', '</title>' + WORDS)
EDITS = {
    GUIDE: [LANGUAGES, (SLOT.decode(), SLOT.decode() + ENTRY)],
    DIRECTORY: [
        LANGUAGES,
        ('    const GAME_THUMBNAILS = new Map([\n',
         f'    const GAME_THUMBNAILS = new Map([\n      ["{PREFIX}", "{IMAGE}"],\n'),
        ('      for (const item of [farmer, bunny, irregular]) {',
         f'      const santa = {payload(ITEM)};\n      for (const item of [farmer, bunny, irregular, santa]) {{'),
        ('        areaByGame.set(item.slug, "action");',
         f'        areaByGame.set(item === santa ? "{NAME}" : item.slug, "action");'),
        ('searchKey(game.slug === "irregular"',
         f'searchKey(game.slug === "{GAME_ID}" ? "じゅうにがつにじゅうろくにちのさんた サンタ フライングディスク Santa on December 26" : game.slug === "irregular"'),
        ('    const liveCounters = new Map([\n',
         f'    const liveCounters = new Map([\n      ["{GAME_ID}", makeLiveCounter("{GAME_ID}", "disc-santa")],\n'),
    ],
}


def rewrite(key, body, *, reverse=False):
    edits = EDITS[key]
    for old, new in (reversed(edits) if reverse else edits):
        if reverse:
            old, new = new, old
        if body.count(old.encode()) != 1:
            raise ValueError('Unexpected Santa listing anchor in ' + key)
        body = body.replace(old.encode(), new.encode(), 1)
    return body


def original_guide(body):
    if GAME_ID.encode() not in body:
        return body
    # The current public guide is the input for the cutover build only.
    # Normalize its exact previous card before checking the original guide.
    previous = ENTRY.replace(SITE, f'https://chameleonjp.com/{GAME_ID}/').encode()
    body = body.replace(previous, ENTRY.encode(), 1)
    prior = rewrite(GUIDE, body, reverse=True)
    if GAME_ID.encode() in prior or rewrite(GUIDE, prior) != body:
        raise ValueError('Cannot restore guide before Santa')
    return prior
