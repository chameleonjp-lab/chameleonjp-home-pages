"""Add the quiz to the puzzle directory and its static guide."""
from html import escape
import json
from pathlib import Path

from korenanda import NAME, PREFIX, SITE
from lab_update import DIRECTORY, GUIDE

TITLES, DESCRIPTIONS = json.loads(Path(__file__).with_name('korenanda_lab_i18n.json').read_bytes())
ITEM = dict(slug=NAME, title=TITLES[0], url=SITE, description=DESCRIPTIONS[0],
            releaseDate='2026-12-26', displayOrder=84, isActive=True, playOnly=True)


def payload(value):
    return json.dumps(value, ensure_ascii=False).replace('<', r'\u003c')


WORDS = ('\n  <script>window.LabI18nRows = (window.LabI18nRows || []).concat('
         + payload([TITLES, DESCRIPTIONS]) + ');</script>')
ENTRY = f'''        <li itemprop="mentions" itemscope itemtype="https://schema.org/VideoGame">
          <h3 id="title-{NAME}"><a itemprop="url" href="{SITE}"><img class="guide-cover" itemprop="image" src="{SITE}thumbnail.png" width="1200" height="630" alt="" loading="lazy" decoding="async" /><span itemprop="name">{escape(TITLES[0])}</span></a></h3>
          <p itemprop="description">{escape(DESCRIPTIONS[0])}</p>
        </li>
'''
SLOT = '<h2 id="puzzle">パズル</h2>\n      <ul>\n'
LANGUAGES = ('</title>', '</title>' + WORDS)
EDITS = {
    GUIDE: [LANGUAGES, (SLOT, SLOT + ENTRY)],
    DIRECTORY: [
        LANGUAGES,
        ('    const GAME_THUMBNAILS = new Map([\n',
         f'    const GAME_THUMBNAILS = new Map([\n      ["{PREFIX}", "thumbnail.png"],\n'),
        ('      for (const item of [farmer, bunny, irregular, santa]) {',
         f'      const quiz = {payload(ITEM)};\n      for (const item of [farmer, bunny, irregular, santa, quiz]) {{'),
        ('areaByGame.set(item === santa ? "santa_flyingdisc" : item.slug, "action");',
         'areaByGame.set(item === santa ? "santa_flyingdisc" : item.slug, item === quiz ? "puzzle" : "action");'),
        ('searchKey(game.slug === "santa_-flyingdisc"',
         'searchKey(game.slug === "korenanda" ? "これなんだ Korenanda 画像クイズ" : game.slug === "santa_-flyingdisc"'),
        ('    const liveCounters = new Map([\n',
         '    const liveCounters = new Map([\n      ["korenanda", makeLiveCounter("korenanda", "korenanda")],\n'),
        ('return lang && lang !== "ja" ? game.url',
         'return lang && (lang !== "ja" || game.slug === "korenanda") ? game.url'),
    ],
}


def rewrite(key, body, *, reverse=False):
    edits = EDITS[key]
    for old, new in (reversed(edits) if reverse else edits):
        if reverse:
            old, new = new, old
        if body.count(old.encode()) != 1:
            raise ValueError('Unexpected Korenanda listing anchor in ' + key)
        body = body.replace(old.encode(), new.encode(), 1)
    return body


def original_guide(body):
    if NAME.encode() not in body:
        return body
    prior = rewrite(GUIDE, body, reverse=True)
    if NAME.encode() in prior or rewrite(GUIDE, prior) != body:
        raise ValueError('Cannot restore guide before Korenanda')
    return prior
