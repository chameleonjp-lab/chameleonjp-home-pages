"""Add the New Year’s Eve bell to the timing directory and its static guide."""
from html import escape
import json
from pathlib import Path

from joya import NAME, PREFIX, SITE
from lab_update import DIRECTORY, GUIDE

TITLES, DESCRIPTIONS = json.loads(Path(__file__).with_name('joya_lab_i18n.json').read_bytes())
ITEM = dict(slug=NAME, title=TITLES[0], url=SITE, description=DESCRIPTIONS[0],
            releaseDate='2026-12-30', displayOrder=87, isActive=True, playOnly=True)


def payload(value):
    return json.dumps(value, ensure_ascii=False).replace('<', r'\u003c')


WORDS = ('\n  <script>window.LabI18nRows = (window.LabI18nRows || []).concat('
         + payload([TITLES, DESCRIPTIONS]) + ');</script>')
ENTRY = f'''        <li itemprop="mentions" itemscope itemtype="https://schema.org/VideoGame">
          <h3 id="title-{NAME}"><a itemprop="url" href="{SITE}"><img class="guide-cover" itemprop="image" src="{SITE}share/joya-bell.jpg" width="1200" height="600" alt="" loading="lazy" decoding="async" /><span itemprop="name">{escape(TITLES[0])}</span></a></h3>
          <p itemprop="description">{escape(DESCRIPTIONS[0])}</p>
        </li>
'''
SLOT = '<h2 id="timing">タイミング</h2>\n      <ul>\n'
LANGUAGES = ('</title>', '</title>' + WORDS)
# Keep the static link usable without scripts. Only the guide needs this
# binding. The interactive directory already calls farmerUrl on every change.
GUIDE_LINK = f'''
  <script>
    (() => {{
      function updateBellLink() {{
        const link = document.querySelector('#title-{NAME} a');
        const lang = window.LabI18n?.getLanguage?.();
        if (link && lang) link.href = "{SITE}?lang=" + encodeURIComponent(lang);
      }}
      document.addEventListener("lab-language-change", updateBellLink);
      document.addEventListener("DOMContentLoaded", updateBellLink, {{once:true}});
    }})();
  </script>'''
EDITS = {
    GUIDE: [(LANGUAGES[0], LANGUAGES[1] + GUIDE_LINK), (SLOT, SLOT + ENTRY)],
    DIRECTORY: [
        LANGUAGES,
        ('    const GAME_THUMBNAILS = new Map([\n',
         f'    const GAME_THUMBNAILS = new Map([\n      ["{PREFIX}", "share/joya-bell.jpg"],\n'),
        ('      for (const item of [farmer, bunny, irregular, santa, quiz, ladder, race]) {',
         f'      const bell = {payload(ITEM)};\n      for (const item of [farmer, bunny, irregular, santa, quiz, ladder, race, bell]) {{'),
        ('item === quiz ? "puzzle" : "action"', 'item === bell ? "timing" : item === quiz ? "puzzle" : "action"'),
        ('searchKey(game.slug === "sruatnec"',
         f'searchKey(game.slug === "{NAME}" ? "除夜の鐘 じょやのかね ぼんのうめっきゃく 煩悩滅却 108 Joya New Year Bell" : game.slug === "sruatnec"'),
        ('    const liveCounters = new Map([\n',
         f'    const liveCounters = new Map([\n      ["{NAME}", makeLiveCounter("{NAME}", "{NAME}")],\n'),
        ('game.slug === "sruatnec") ? game.url',
         f'game.slug === "sruatnec" || game.slug === "{NAME}") ? game.url'),
        ('"#" + item.title, item.url', f'item.slug === "{NAME}" ? "#煩悩滅却の一打_除夜の鐘" : "#" + item.title, item.url'),
    ],
}


def rewrite(key, body, *, reverse=False):
    edits = EDITS[key]
    for old, new in (reversed(edits) if reverse else edits):
        if reverse:
            old, new = new, old
        if body.count(old.encode()) != 1:
            raise ValueError('Unexpected Joya listing anchor in ' + key)
        body = body.replace(old.encode(), new.encode(), 1)
    return body


def original_guide(body):
    if NAME.encode() not in body:
        return body
    # The first public edition had exactly the same listing, without this handler.
    if GUIDE_LINK.encode() not in body and body.count(WORDS.encode()) == 1:
        body = body.replace(WORDS.encode(), (WORDS + GUIDE_LINK).encode(), 1)
    prior = rewrite(GUIDE, body, reverse=True)
    if NAME.encode() in prior or rewrite(GUIDE, prior) != body:
        raise ValueError('Cannot restore guide before Joya')
    return prior
