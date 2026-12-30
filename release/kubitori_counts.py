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


# This runs after the story withdrawal. Keep all earlier pins and the sender intact.
FRESH = 'a3c6b2d321c4cea4000de681cb5fab4ee92ce44feec52e227ccfc852e8443063'

DETAIL_COUNT = '''    const farmerSlug = "kubitori_hyakushou";
    const farmerKey = "lab:plays:v1:" + farmerSlug;
    const farmerInterval = 60000;
    let farmerCache = null;

    function rememberFarmerCount(at, stats) {
      farmerCache = {at, totalPlayCount:stats?.totalPlayCount ?? null};
      try { localStorage.setItem(farmerKey, JSON.stringify(farmerCache)); } catch {}
      return stats;
    }

    function cachedFarmerCount() {
      try {
        const entry = JSON.parse(localStorage.getItem(farmerKey));
        if (Number.isSafeInteger(entry?.at) && entry.at <= Date.now() &&
            entry.at > (farmerCache?.at || 0) && (entry.totalPlayCount === null || normalizeStats(entry, true))) {
          farmerCache = entry;
        }
      } catch { /* Storage can be disabled in WebViews. */ }
      return farmerCache;
    }

    // Only the open detail requests a live count. Sorting stays on the shared snapshot.
    async function farmerCount(game) {
      const read = async () => {
        const cached = cachedFarmerCount();
        const previous = normalizeStats(cached, true);
        const now = Date.now();
        if (cached && now >= cached.at && now - cached.at < farmerInterval) return previous;
        try {
          const rows = await requestGameStats("get_game_play_stats", {p_game_slug:farmerSlug});
          const stats = Array.isArray(rows) && rows.length === 1 && normalizeStats(rows[0], true);
          if (stats) return rememberFarmerCount(now, stats);
        } catch { /* Use the most recent available count below. */ }
        const snapshot = await fetchGameStats(game);
        const fallback = snapshot?.totalPlayCount > (previous?.totalPlayCount ?? 0) ? snapshot : previous;
        return rememberFarmerCount(now, fallback);
      };
      if (navigator.locks) {
        try { return await navigator.locks.request(farmerKey, read); } catch {}
      }
      return read();
    }

    function watchFarmerCount(dialog, game) {
      const refresh = () => {
        if (dialog.open && dialog.isConnected && !document.hidden) ensureGameDataLoaded(game);
      };
      const timer = setInterval(refresh, farmerInterval);
      document.addEventListener("visibilitychange", refresh);
      dialog.addEventListener("close", () => {
        clearInterval(timer);
        document.removeEventListener("visibilitychange", refresh);
      }, {once:true});
    }

'''


def fresh_directory(page):
    from story_hidden import PUBLIC
    if digest(page) != PUBLIC[DIRECTORY]:
        raise ValueError('Unexpected directory before Running Farmer live counts')
    text = page.decode()
    edits = {
        '    async function loadStats(game) {': DETAIL_COUNT + '    async function loadStats(game) {',
        '          ensureGameDataLoaded(game);':
            '          ensureGameDataLoaded(game);\n          if (game.slug === farmerSlug) watchFarmerCount(dialog, game);',
        '      if (showPlayCountOnly(game)) playsEl.textContent = "確認中";':
            '      if (game.slug !== farmerSlug && showPlayCountOnly(game)) playsEl.textContent = "確認中";',
        '      const stats = await fetchGameStats(game);':
            '      const stats = game.slug === farmerSlug ? await farmerCount(game) : await fetchGameStats(game);',
        '      if (!playsEl || !stats) return false;':
            '''      if (!playsEl || !stats) return false;
      if (game.slug === farmerSlug) {
        const recent = normalizeStats(cachedFarmerCount(), true);
        if (recent && !(stats.totalPlayCount > recent.totalPlayCount)) stats = recent;
      }''',
    }
    for marker, replacement in edits.items():
        if text.count(marker) != 1:
            raise ValueError('Missing unique Running Farmer detail marker: ' + marker)
        text = text.replace(marker, replacement)
    return text.encode()


def install_fresh(root):
    path = root / DIRECTORY
    page = fresh_directory(path.read_bytes())
    if digest(page) != FRESH:
        raise ValueError('Unexpected Running Farmer live count output')
    path.write_bytes(page)


def check_fresh(outside):
    from story_hidden import PUBLIC
    if outside.get(DIRECTORY) != FRESH:
        raise ValueError('Missing Running Farmer live count')
    outside[DIRECTORY] = PUBLIC[DIRECTORY]


def probe_public_count(page, slug='kubitori_hyakushou'):
    """Check the same public read as the detail view, without recording a play."""
    import json
    import re
    import subprocess

    name = {'kubitori_hyakushou': 'Running Farmer', 'usagi_no_hoshihiroi': 'Usagi',
            'irregular': 'Irregular', 'santa_-flyingdisc': 'Santa', 'korenanda': 'Korenanda',
            '100m_hashigo': '100 m Ladder', 'sruatnec': 'Ruatnec',
            'bonnoumekkyaku_joyanokane': 'Joya'}[slug]
    from canonical import PINS as canonical
    if digest(page) not in (FRESH, canonical['published'][DIRECTORY]):
        raise ValueError('Unexpected Running Farmer directory')
    key = re.search(rb'const SUPABASE_PUBLISHABLE_KEY = "(sb_publishable_[A-Za-z0-9_-]+)"', page)
    if not key:
        raise ValueError('Missing Lab public key')
    # A temporary outage should not block other releases. The detail has a snapshot fallback.
    try:
        response = subprocess.check_output([
            'curl', '-q', '--proto', '=https', '-fsSi', '--max-time', '10', '--max-filesize', '4096',
            '-H', 'apikey: ' + key[1].decode(), '-H', 'content-type: application/json',
            '-H', 'Origin: https://chameleonjp.com', '--data', json.dumps({'p_game_slug': slug}),
            'https://mlpnjgezrnhdxsxolyzj.supabase.co/rest/v1/rpc/get_game_play_stats',
        ], timeout=12)
        headers, body = response.rsplit(b'\r\n\r\n', 1)
        if not re.search(rb'(?im)^access-control-allow-origin: *(?:\*|https://chameleonjp\.com)\s*$', headers):
            raise ValueError('No access for Lab')
        row, = json.loads(body)
        total = row['total_play_count']
        if type(total) is not int or total < 0:
            raise ValueError('Invalid total')
    except (OSError, subprocess.SubprocessError, ValueError, TypeError, KeyError):
        print(f'::warning::{name} live count unavailable, check the snapshot fallback')
        return
    print(f'Verified {name} public count API:', total, 'plays')
