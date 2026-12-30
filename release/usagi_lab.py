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
import irregular_lab
import santa_lab
import korenanda_lab
import hashigo_lab
import sruatnec_lab
import joya_lab

SENDER = kubitori_counts.SENDER
SENDER_HASH = 'adcb85af67f9a413fe1f450e5c341b55ae9615b7f6d01c0023df1766a4518425'
INDEX_HASH_PREVIOUS = '9b277063c3e75677b85a3ba183a3b370d44423a9d326173e787ca46b1a4699aa'
INDEX_HASH = '1f60421e7143140700994972f34c030bbb3d89ea9bbad57f85b00f69eb56f380'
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


# The public detail of each live-counter game uses just one player-facing count.
PLAY_COUNT_DISPLAY_EDITS = [('            lastPublishedSummary = snapshot;\n            displayFarmerAggregate();',
  '            lastPublishedSummary = snapshot;'),
 ('if (publishedStats) { displayFarmerAggregate(); return true; }', 'if (publishedStats) return true;'),
 ('      if (publishedStats && liveCounters.has(game.slug)) return `<div class="stats"><div class="stat-box" '
  'id="plays-box-${game.slug}"><span class="stat-label">実験場集計（累計）</span><span class="stat-value" '
  'id="plays-${game.slug}">確認中</span><small '
  'id="${liveCounters.get(game.slug).id}-aggregate-time"></small></div><div class="stat-box"><span '
  'class="stat-label">作品速報（累計）</span><span class="stat-value" '
  'id="${liveCounters.get(game.slug).id}-flash">確認中</span></div></div>`;',
  '      if (publishedStats && liveCounters.has(game.slug)) return `<div class="stats"><div '
  'class="stat-box"><span class="stat-label">プレー回数</span><span class="stat-value" '
  'id="${liveCounters.get(game.slug).id}-flash">確認中</span></div></div>`;'),
 ('    function displayFarmerAggregate() {\n'
  '      for (const [slug, {id}] of liveCounters) displayGameAggregate(slug, id);\n'
  '    }\n'
  '\n'
  '    function displayGameAggregate(slug, id) {\n'
  '      const counter = document.getElementById(`plays-${slug}`);\n'
  '      if (!publishedStats || !counter) return;\n'
  '      const basis = lastPublishedSummary;\n'
  '      counter.textContent = Number.isSafeInteger(basis?.[id]) ? formatNumber(basis[id]) + "回" : "未確認";\n'
  '      const when = document.getElementById(id + "-aggregate-time");\n'
  '      if (when) when.textContent = basis?.asOf ? new Date(basis.asOf).toLocaleString("ja-JP", '
  '{timeZone:"Asia/Tokyo", hourCycle:"h23"}) + " JST時点" : "";\n'
  '    }\n'
  '\n'
  '    async function loadStats(game) {\n'
  '      if (publishedStats && liveCounters.has(game.slug)) {\n'
  '        const flash = document.getElementById(liveCounters.get(game.slug).id + "-flash");\n'
  '        displayFarmerAggregate();\n'
  '        const live = await liveCounters.get(game.slug).read(game);\n'
  '        if (!flash?.isConnected) return null;\n'
  '        flash.textContent = Number.isSafeInteger(live?.totalPlayCount) ? '
  'formatNumber(live.totalPlayCount) + "回" : "未確認";\n'
  '        return live;\n'
  '      }\n',
  '    async function loadStats(game) {\n'
  '      if (publishedStats && liveCounters.has(game.slug)) {\n'
  '        const counter = liveCounters.get(game.slug);\n'
  '        const flashId = counter.id + "-flash";\n'
  '        const flash = document.getElementById(flashId);\n'
  '        const live = await counter.read(game);\n'
  '        if (!flash?.isConnected || document.getElementById(flashId) !== flash) return null;\n'
  '        const count = live?.totalPlayCount;\n'
  '        flash.textContent = Number.isSafeInteger(count) && count >= 0 ? formatNumber(count) + "回" : '
  '"未確認";\n'
  '        return live;\n'
  '      }\n')]

def play_count_display(body, reverse=False):
    edits = reversed(PLAY_COUNT_DISPLAY_EDITS) if reverse else PLAY_COUNT_DISPLAY_EDITS
    for old, new in edits:
        if reverse:
            old, new = new, old
        if body.count(old.encode()) != 1:
            raise ValueError('Unexpected public play-count display anchor')
        body = body.replace(old.encode(), new.encode(), 1)
    return body


def rewrite(key, body, reverse=False, *, single_count=True):
    if key == DIRECTORY and reverse and single_count:
        if digest(body) != INDEX_HASH:
            raise ValueError('Unexpected current Lab directory')
        body = play_count_display(body, reverse=True)
        if digest(body) != INDEX_HASH_PREVIOUS:
            raise ValueError('Unexpected restored Lab directory')
    edits = EDITS[key]
    for old, new in (reversed(edits) if reverse else edits):
        if reverse:
            old, new = new, old
        if old.encode() not in body:
            raise ValueError('Missing Usagi anchor in ' + key + ' ' + old[:45])
        body = body.replace(old.encode(), new.encode())
    if key == DIRECTORY and not reverse:
        if digest(body) != INDEX_HASH_PREVIOUS:
            raise ValueError('Unexpected previous Lab directory')
        if single_count:
            body = play_count_display(body)
            if digest(body) != INDEX_HASH:
                raise ValueError('Unexpected current Lab directory')
    return body


def validate_base(key, body):
    if key == GUIDE:
        body = kubitori_card.title_edit(GUIDE, body, reverse=True)
    expected = {GUIDE: story_hidden.PUBLIC[GUIDE], DIRECTORY: origin.AFTER, SENDER: kubitori_counts.BATCHED}
    if digest(body) != expected[key]:
        raise ValueError('Unexpected pre-Usagi Lab file ' + key)


def original(key, body):
    if key == GUIDE:
        for entry in (joya_lab, sruatnec_lab, hashigo_lab, korenanda_lab, santa_lab):
            body = entry.original_guide(body)
    body = irregular_lab.remove(key, body)
    if usagi.NAME.encode() not in body:
        return body
    valid = {DIRECTORY: {INDEX_HASH, INDEX_HASH_PREVIOUS}, SENDER: {SENDER_HASH}}
    if key != GUIDE and digest(body) not in valid[key]:
        raise ValueError('Unexpected Usagi release ' + key)
    single_count = key != DIRECTORY or digest(body) == INDEX_HASH
    prior = rewrite(key, body, reverse=True, single_count=single_count)
    validate_base(key, prior)
    if rewrite(key, prior, single_count=single_count) != body:
        raise ValueError('Cannot reproduce Usagi listing ' + key)
    return prior


def stage(root, *, preview=False):
    game = root / usagi.PREFIX
    if (SENDER + '?v=' + SENDER_HASH[:12]).encode() not in (game / 'src/core/starts.js').read_bytes():
        raise ValueError('Usagi must load the reviewed play sender')
    starts = root / 'irregular/src/core/starts.js'
    if (SENDER + '?v=' + irregular_lab.SENDER_HASH[:12]).encode() not in starts.read_bytes():
        raise ValueError('Irregular must load the reviewed play sender')
    staged = {}
    for key in EDITS:
        data = (root / key).read_bytes()
        if preview and key == DIRECTORY:
            data = origin.transform(data)
        validate_base(key, data)
        updated = irregular_lab.add(key, rewrite(key, data))
        if key == GUIDE:
            updated = korenanda_lab.rewrite(key, santa_lab.rewrite(key, updated))
            updated = sruatnec_lab.rewrite(key, hashigo_lab.rewrite(key, updated))
            updated = joya_lab.rewrite(key, updated)
        if original(key, updated) != data:
            raise ValueError('Usagi listing is not reversible')
        staged[key] = updated
    if not preview:
        for key, data in staged.items():
            (root / key).write_bytes(data)
    print('Verified Usagi, Irregular, Santa, Korenanda, 100 m Ladder, Ruatnec and Joya Lab listings, guide and sender', {k:digest(v) for k,v in staged.items()})


def verify_live():
    from refresh_counts import PUBLISHED, read_public
    import canonical
    canonical.verify_live()
    pending = {GUIDE: GUIDE}
    for pause in (0, 6, 15, 30):
        time.sleep(pause)
        try:
            data, mime = usagi.public_file('https://chameleonjp.com/' + GUIDE)
            prior = data
            for entry in (joya_lab, sruatnec_lab, hashigo_lab, korenanda_lab, santa_lab):
                prior = entry.original_guide(prior)
            if (mime == b'text/html' and santa_lab.ENTRY.encode() in data and korenanda_lab.ENTRY.encode() in data
                    and hashigo_lab.ENTRY.encode() in data and sruatnec_lab.ENTRY.encode() in data
                    and joya_lab.ENTRY.encode() in data
                    and prior != data and irregular_lab.remove(GUIDE, prior) != prior
                    and original(GUIDE, data) != data):
                pending.clear()
        except (ValueError, OSError, subprocess.SubprocessError):
            pass
        if not pending:
            try:
                stats = json.loads(read_public(PUBLISHED))['stats']
                for slug in (usagi.NAME, 'irregular', santa_lab.GAME_ID, korenanda_lab.NAME, hashigo_lab.NAME, sruatnec_lab.NAME, joya_lab.NAME):
                    row = stats.get(slug, {})
                    if (set(row) != {'total_play_count'} or type(row['total_play_count']) is not int
                            or row['total_play_count'] < 0):
                        raise ValueError('Missing play count for ' + slug)
                    print('Verified Lab public snapshot', slug, row['total_play_count'], 'plays')
            except (ValueError, OSError, KeyError, TypeError):
                print('::warning::Lab aggregate unavailable, check the verified counts feed')
            print('Verified Usagi, Irregular, Santa, Korenanda, 100 m Ladder, Ruatnec and Joya Lab cards, guide and play sender on chameleonjp.com')
            return
    raise ValueError('Usagi, Irregular, Santa, Korenanda, 100 m Ladder, Ruatnec or Joya Lab not current: ' + ', '.join(pending))
