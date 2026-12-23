"""Reversible Irregular listing on top of the verified Usagi directory, guide and sender."""
from html import escape
import json
from pathlib import Path

import irregular
from lab_update import DIRECTORY, GUIDE, SLOT, digest
from kubitori_counts import SENDER

INDEX_HASH_PREVIOUS = 'b8a77a38eb203e687a084c6b6c64a44a795c7e299ff45cb232da9c119fedf154'
INDEX_HASH = '17e8800ab4dde09e1a9815677b9feaf9b19dac437d65d6dbd9daf77505adc8ed'
SENDER_HASH = 'b6915d96a87655ed7c53c73c8bf94430b30e01e4e12d1ab3501d59beb0552dde'
TITLES, DESCRIPTIONS = json.loads(Path(__file__).with_name('irregular_lab_i18n.json').read_bytes())


def payload(value):
    return json.dumps(value, ensure_ascii=False).replace('<', r'\u003c')


ITEM = dict(slug=irregular.NAME, title=TITLES[0], url=irregular.SITE, description=DESCRIPTIONS[0],
            releaseDate='2026-12-23', displayOrder=82, isActive=True, playOnly=True)
WORDS = ('\n  <script>window.LabI18nRows = (window.LabI18nRows || []).concat('
         + payload([TITLES, DESCRIPTIONS]) + ');</script>')
LANGUAGES = ('</title>', '</title>' + WORDS)
ENTRY = f'''        <li itemprop="mentions" itemscope itemtype="https://schema.org/VideoGame">
          <h3 id="title-{irregular.NAME}"><a itemprop="url" href="{irregular.SITE}"><img class="guide-cover" itemprop="image" src="{irregular.SITE}{irregular.IMAGE}" width="1200" height="630" alt="" loading="lazy" decoding="async" /><span itemprop="name">{escape(TITLES[0])}</span></a></h3>
          <p itemprop="description">{escape(DESCRIPTIONS[0])}</p>
        </li>
'''
# Share the attempt time across tabs even when the RPC fails. A missing
# reading stays null, so a failed first read cannot look like zero plays.
RETRY_EDIT = ('if (publishedStats) return previous;',
              'if (publishedStats) return rememberFarmerCount(now, previous);')
EDITS = {
    GUIDE: [LANGUAGES, (SLOT.decode(), SLOT.decode() + ENTRY)],
    DIRECTORY: [
        LANGUAGES,
        RETRY_EDIT,
        ('    const GAME_THUMBNAILS = new Map([\n',
         f'    const GAME_THUMBNAILS = new Map([\n      ["{irregular.PREFIX}", "{irregular.IMAGE}"],\n'),
        ('      for (const item of [farmer, bunny]) {',
         f'      const irregular = {payload(ITEM)};\n      for (const item of [farmer, bunny, irregular]) {{'),
        ('searchKey(game.slug === "usagi_no_hoshihiroi"',
         'searchKey(game.slug === "irregular" ? "いれぎゅらー IRREGULAR" : game.slug === "usagi_no_hoshihiroi"'),
        ('    const liveCounters = new Map([\n',
         '    const liveCounters = new Map([\n      ["irregular", makeLiveCounter("irregular", "irregular")],\n'),
    ],
    SENDER: [
        ("  'kubitori_hyakushou', 'usagi_no_hoshihiroi',", "  'kubitori_hyakushou', 'usagi_no_hoshihiroi', 'irregular',"),
        ("play.slug!=='usagi_no_hoshihiroi'", "play.slug!=='usagi_no_hoshihiroi'&&play.slug!=='irregular'"),
    ],
}


def rewrite(key, body, *, reverse=False):
    edits = EDITS[key]
    for old, new in (reversed(edits) if reverse else edits):
        if reverse:
            old, new = new, old
        if body.count(old.encode()) != 1:
            raise ValueError('Unexpected Irregular listing anchor in ' + key)
        body = body.replace(old.encode(), new.encode(), 1)
    return body


def add(key, prior):
    body = rewrite(key, prior)
    expected = {DIRECTORY: INDEX_HASH, SENDER: SENDER_HASH}.get(key)
    if expected and digest(body) != expected:
        raise ValueError('Unexpected Irregular release ' + key)
    if rewrite(key, body, reverse=True) != prior:
        raise ValueError('Irregular listing is not reversible')
    return body


def remove(key, body):
    # Older published snapshots remain valid build inputs. The caller verifies
    # the restored Usagi bytes, including the complete guide, against their pins.
    if b'irregular' not in body:
        return body
    if key == DIRECTORY and digest(body) == INDEX_HASH_PREVIOUS:
        old, new = (text.encode() for text in RETRY_EDIT)
        body = body.replace(old, new, 1)
        if digest(body) != INDEX_HASH:
            raise ValueError('Cannot upgrade previous Irregular directory')
    prior = rewrite(key, body, reverse=True)
    if add(key, prior) != body:
        raise ValueError('Cannot reproduce Irregular listing ' + key)
    return prior
