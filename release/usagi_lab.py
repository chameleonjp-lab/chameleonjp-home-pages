"""Publish Usagi on the two Lab pages with the same count policy as Running Farmer."""
from html import escape
import json
from pathlib import Path
import subprocess
import time

import counts_browser_origin as origin
import kubitori_card
import kubitori_counts
from lab_update import DIRECTORY, GUIDE, SLOT, digest
import story_hidden
import usagi

SENDER = kubitori_counts.SENDER
SENDER_HASH = 'adcb85af67f9a413fe1f450e5c341b55ae9615b7f6d01c0023df1766a4518425'
INDEX_HASH = '9b277063c3e75677b85a3ba183a3b370d44423a9d326173e787ca46b1a4699aa'
TITLES, DESCRIPTIONS = json.loads(Path(__file__).with_name('usagi_lab_i18n.json').read_bytes())


def payload(value):
    return json.dumps(value, ensure_ascii=False).replace('<', r'\u003c')


ITEM = dict(slug=usagi.NAME, title=TITLES[0], url=usagi.SITE, description=DESCRIPTIONS[0],
            releaseDate='2026-12-23', displayOrder=81, isActive=True, playOnly=True)
WORDS = ('\n  <script>window.LabI18nRows = (window.LabI18nRows || []).concat('
         + payload([TITLES, DESCRIPTIONS]) + ');</script>')
ENTRY = f'''        <li itemprop="mentions" itemscope itemtype="https://schema.org/VideoGame">
          <h3 id="title-{usagi.NAME}"><a itemprop="url" href="{usagi.SITE}"><img class="guide-cover" itemprop="image" src="{usagi.SITE}{usagi.IMAGE}" width="1200" height="630" alt="" loading="lazy" decoding="async" /><span itemprop="name">{escape(TITLES[0])}</span></a></h3>
          <p itemprop="description">{escape(DESCRIPTIONS[0])}</p>
        </li>
'''
LANGUAGES = ('</title>', '</title>' + WORDS)
GUIDE_EDITS = [LANGUAGES, (SLOT.decode(), SLOT.decode() + ENTRY)]
SENDER_EDITS = [
    ("  'kubitori_hyakushou',", "  'kubitori_hyakushou', 'usagi_no_hoshihiroi',"),
    ("play.slug!=='kubitori_hyakushou'", "play.slug!=='kubitori_hyakushou'&&play.slug!=='usagi_no_hoshihiroi'"),
]

# addRunningFarmer runs for both the initial fallback and the published catalog.
# Replace any row from the server with the reviewed copy, exactly once per title.
CARD_EDITS = [
    LANGUAGES,
    ('    const GAME_THUMBNAILS = new Map([\n',
     f'    const GAME_THUMBNAILS = new Map([\n      ["{usagi.PREFIX}", "{usagi.IMAGE}"],\n'),
    ('      areaByGame.set(farmer.slug, "action");\n      GAMES = [...GAMES.filter(game => game.slug !== farmer.slug), farmer];',
     '''      const bunny = %s;
      for (const item of [farmer, bunny]) {
        areaByGame.set(item.slug, "action");
        GAMES = [...GAMES.filter(game => game.slug !== item.slug), item];
      }''' % payload(ITEM)),
    ('if (item.slug === "kubitori_hyakushou") {', 'if (liveCounters.has(item.slug)) {'),
    ('"#首獲り百姓", item.url', '"#" + item.title, item.url'),
    ('if (game.slug === "kubitori_hyakushou") link.href', 'if (liveCounters.get(game.slug)) link.href'),
    ('if (card && game.slug === "kubitori_hyakushou") {\n          card.searchText += " " + searchKey("Running Farmer 首獲り百姓");',
     '''if (card && liveCounters.get(game.slug)) {
          card.searchText += " " + searchKey(game.slug === "usagi_no_hoshihiroi"
            ? "うさぎのほしひろい The Star-Gathering Bunny" : "Running Farmer 首獲り百姓");'''),
]

# Reuse the approved read, retry and tab-lock code. Give each game a separate
# cache, lock, aggregate, timestamp and live count in the detail dialog.
COUNT_EDITS = [
    ('game?.slug === "kubitori_hyakushou";', 'liveCounters.has(game?.slug);'),
    ('farmer:normalizeStats(doc.stats.kubitori_hyakushou, true)?.totalPlayCount ?? null};',
     'farmer:normalizeStats(doc.stats.kubitori_hyakushou, true)?.totalPlayCount ?? null,\n'
     '          bunny:normalizeStats(doc.stats.usagi_no_hoshihiroi, true)?.totalPlayCount ?? null};'),
    ('    const farmerSlug = "kubitori_hyakushou";',
     '''    const farmerInterval = 60000;
    const liveCounters = new Map([
      ["kubitori_hyakushou", makeLiveCounter("kubitori_hyakushou", "farmer")],
      ["usagi_no_hoshihiroi", makeLiveCounter("usagi_no_hoshihiroi", "bunny")]
    ]);
    function makeLiveCounter(farmerSlug, id) {'''),
    ('    const farmerInterval = 60000;\n    let farmerCache = null;', '    let farmerCache = null;'),
    ('    function watchFarmerCount(dialog, game) {',
     '''      return {id, read:farmerCount, cached:cachedFarmerCount};
    }

    function watchFarmerCount(dialog, game) {'''),
    ('game.slug === farmerSlug', 'liveCounters.has(game.slug)'),
    ('game.slug !== farmerSlug', '!liveCounters.has(game.slug)'),
    ('normalizeStats(cachedFarmerCount(), true)', 'normalizeStats(liveCounters.get(game.slug).cached(), true)'),
    ('await farmerCount(game)', 'await liveCounters.get(game.slug).read(game)'),
    ('function displayFarmerAggregate() {\n      const counter = document.getElementById(`plays-${farmerSlug}`);',
     '''function displayFarmerAggregate() {
      for (const [slug, {id}] of liveCounters) displayGameAggregate(slug, id);
    }

    function displayGameAggregate(slug, id) {
      const counter = document.getElementById(`plays-${slug}`);'''),
    ('basis?.farmer', 'basis?.[id]'),
    ('formatNumber(basis.farmer)', 'formatNumber(basis[id])'),
    ('getElementById("farmer-aggregate-time")', 'getElementById(id + "-aggregate-time")'),
    ('getElementById("farmer-flash")', 'getElementById(liveCounters.get(game.slug).id + "-flash")'),
    ('id="plays-box-${farmerSlug}"', 'id="plays-box-${game.slug}"'),
    ('id="plays-${farmerSlug}"', 'id="plays-${game.slug}"'),
    ('id="farmer-aggregate-time"', 'id="${liveCounters.get(game.slug).id}-aggregate-time"'),
    ('id="farmer-flash"', 'id="${liveCounters.get(game.slug).id}-flash"'),
]
EDITS = {DIRECTORY: CARD_EDITS + COUNT_EDITS, GUIDE: GUIDE_EDITS, SENDER: SENDER_EDITS}


def rewrite(key, body, reverse=False):
    edits = EDITS[key]
    for old, new in (reversed(edits) if reverse else edits):
        if reverse:
            old, new = new, old
        if old.encode() not in body:
            raise ValueError('Missing Usagi anchor in ' + key + ' ' + old[:45])
        body = body.replace(old.encode(), new.encode())
    return body


def validate_base(key, body):
    if key == GUIDE:
        body = kubitori_card.title_edit(GUIDE, body, reverse=True)
    expected = {GUIDE: story_hidden.PUBLIC[GUIDE], DIRECTORY: origin.AFTER, SENDER: kubitori_counts.BATCHED}
    if digest(body) != expected[key]:
        raise ValueError('Unexpected pre-Usagi Lab file ' + key)


def original(key, body):
    if usagi.NAME.encode() not in body:
        return body
    if key != GUIDE and digest(body) != {DIRECTORY: INDEX_HASH, SENDER: SENDER_HASH}[key]:
        raise ValueError('Unexpected Usagi release ' + key)
    prior = rewrite(key, body, reverse=True)
    validate_base(key, prior)
    if rewrite(key, prior) != body:
        raise ValueError('Cannot reproduce Usagi listing ' + key)
    return prior


def stage(root, *, preview=False):
    game = root / usagi.PREFIX
    if (SENDER + '?v=' + SENDER_HASH[:12]).encode() not in (game / 'src/core/starts.js').read_bytes():
        raise ValueError('Usagi must load the reviewed play sender')
    staged = {}
    for key in EDITS:
        data = (root / key).read_bytes()
        if preview and key == DIRECTORY:
            data = origin.transform(data)
        validate_base(key, data)
        updated = rewrite(key, data)
        if original(key, updated) != data:
            raise ValueError('Usagi listing is not reversible')
        staged[key] = updated
    if not preview:
        for key, data in staged.items():
            (root / key).write_bytes(data)
    print('Verified Usagi Lab listing, guide and sender', {k:digest(v) for k,v in staged.items()})


def verify_live():
    from refresh_counts import PUBLISHED, read_public
    pending = {key:key for key in EDITS}
    pending['chameleonjp_lab/'] = DIRECTORY
    pending[SENDER + '?v=' + SENDER_HASH[:12]] = SENDER
    for pause in (0, 6, 15, 30):
        time.sleep(pause)
        for path, key in list(pending.items()):
            try:
                data, mime = usagi.public_file('https://chameleonjp.com/' + path)
                types = (b'application/javascript', b'text/javascript') if key == SENDER else (b'text/html',)
                if mime in types and original(key, data) != data:
                    del pending[path]
            except (ValueError, OSError, subprocess.SubprocessError):
                pass
        if not pending:
            try:
                row = json.loads(read_public(PUBLISHED))['stats'].get(usagi.NAME, {})
                if (set(row) != {'total_play_count'} or type(row['total_play_count']) is not int
                        or row['total_play_count'] < 0):
                    raise ValueError('Missing Usagi count')
                print('Verified Usagi Lab public snapshot', row['total_play_count'], 'plays')
            except (ValueError, OSError, KeyError, TypeError):
                print('::warning::Usagi aggregate unavailable, check the verified counts feed')
            print('Verified Usagi Lab card, guide and play sender on chameleonjp.com')
            return
    raise ValueError('Usagi Lab not current: ' + ', '.join(pending))
