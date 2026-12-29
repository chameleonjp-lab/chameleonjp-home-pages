"""Add Ruatnec to the action directory and its static guide."""
from html import escape
import json
from pathlib import Path

from sruatnec import NAME, PREFIX, SITE
from lab_update import DIRECTORY, GUIDE, SLOT

TITLES, DESCRIPTIONS = json.loads(Path(__file__).with_name('sruatnec_lab_i18n.json').read_bytes())
ITEM = dict(slug=NAME, title=TITLES[0], url=SITE, description=DESCRIPTIONS[0],
            releaseDate='2026-12-29', displayOrder=86, isActive=True, playOnly=True)


def payload(value):
    return json.dumps(value, ensure_ascii=False).replace('<', r'\u003c')


WORDS = ('\n  <script>window.LabI18nRows = (window.LabI18nRows || []).concat('
         + payload([TITLES, DESCRIPTIONS]) + ');</script>')
ENTRY = f'''        <li itemprop="mentions" itemscope itemtype="https://schema.org/VideoGame">
          <h3 id="title-{NAME}"><a itemprop="url" href="{SITE}"><img class="guide-cover" itemprop="image" src="{SITE}assets/images/share.jpg" width="1200" height="630" alt="" loading="lazy" decoding="async" /><span itemprop="name">{escape(TITLES[0])}</span></a></h3>
          <p itemprop="description">{escape(DESCRIPTIONS[0])}</p>
        </li>
'''
LANGUAGES = ('</title>', '</title>' + WORDS)
EDITS = {
    GUIDE: [LANGUAGES, (SLOT.decode(), SLOT.decode() + ENTRY)],
    DIRECTORY: [
        LANGUAGES,
        ('    const GAME_THUMBNAILS = new Map([\n',
         f'    const GAME_THUMBNAILS = new Map([\n      ["{PREFIX}", "assets/images/share.jpg"],\n'),
        ('      for (const item of [farmer, bunny, irregular, santa, quiz, ladder]) {',
         f'      const race = {payload(ITEM)};\n      for (const item of [farmer, bunny, irregular, santa, quiz, ladder, race]) {{'),
        ('searchKey(game.slug === "100m_hashigo"',
         'searchKey(game.slug === "sruatnec" ? "スロウタンケ すろうたんけ ケンタウロス Ruatnec 障害物レース" : game.slug === "100m_hashigo"'),
        ('    const liveCounters = new Map([\n',
         '    const liveCounters = new Map([\n      ["sruatnec", makeLiveCounter("sruatnec", "sruatnec")],\n'),
        ('return lang && (lang !== "ja" || game.slug === "korenanda" || game.slug === "100m_hashigo") ? game.url',
         'return lang && (lang !== "ja" || game.slug === "korenanda" || game.slug === "100m_hashigo" || game.slug === "sruatnec") ? game.url'),
    ],
}


def rewrite(key, body, *, reverse=False):
    edits = EDITS[key]
    for old, new in (reversed(edits) if reverse else edits):
        if reverse:
            old, new = new, old
        if body.count(old.encode()) != 1:
            raise ValueError('Unexpected Ruatnec listing anchor in ' + key)
        body = body.replace(old.encode(), new.encode(), 1)
    return body


def original_guide(body):
    if NAME.encode() not in body:
        return body
    prior = rewrite(GUIDE, body, reverse=True)
    if NAME.encode() in prior or rewrite(GUIDE, prior) != body:
        raise ValueError('Cannot restore guide before Ruatnec')
    return prior
