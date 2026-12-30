"""Final, SHA-256 pinned cutover after the historical site and game checks."""
import json
import os
import re
import shutil
import santa_lab
import korenanda_lab
import hashigo_lab
import sruatnec_lab
import joya_lab
import subprocess
import tempfile
from hashlib import sha256
from pathlib import Path

HERE = Path(__file__).resolve().parent
SITE = 'https://chameleonjp.com'
OLD = 'https://chameleonjp-lab.github.io'
CODEBERG = 'https://chameleonjp.codeberg.page'
LAB = 'chameleonjp_lab/'
DIRECTORY = LAB + 'index.html'
CATALOG = LAB + 'lab-catalog.js'
SENDER = LAB + 'play-start.js'
LIQUID = 'liquid_reversi/src/game/play-count.js'
LAB_REV = '8f9986805bb2e96084f3617b901f48f63cdf23bc'
LIQUID_REV = '53be2df517f918ef6b4d7f4bcaa9eb4a0c776d0c'
PINS = json.loads((HERE / 'canonical.json').read_bytes())

# These are route changes only. Database IDs (including difficulty and online
# variants), local storage namespaces and ranking board identifiers stay intact.
RENAMED = {
    'torani_yasashiku': 'toraniyasashiku',
    'nayuta_no_himatsubushi': 'himatubushi',
    'suiteki_catch': 'suitekicatch',
    'jouzuni_kakerukana': 'jouzunikakerukana',
    'juden_ga': 'juuden_ga',
    'maketara_omae_no_sei_dakara': 'maketara_omaenoseidakara',
    'kodomo_demo_tokechau': 'kodomodemo_toketyau',
    'toreba_iinoyo': 'torebaiinoyo',
    'machigai_mikke': 'matigaimikke',
    'Medjedshin_ha_mamotteru': 'medjedshin_ha_mamotteru',
}
GAMES = {row[0] for row in json.loads((HERE / 'games.json').read_bytes())}
GAMES.update({'head_spinner', 'kubitori_hyakushou', 'inu_to_amayadori', 'usagi_no_hoshihiroi', 'irregular', santa_lab.NAME, korenanda_lab.NAME, hashigo_lab.NAME, sruatnec_lab.NAME, joya_lab.NAME})


def digest(data):
    return sha256(data).hexdigest()


def game_url(url):
    origin, sep, path = url.rstrip('/').rpartition('/')
    if origin not in (OLD, CODEBERG, SITE) or not sep or not url.endswith('/'):
        raise ValueError('Unexpected game origin')
    path = RENAMED.get(path, path)
    if path not in GAMES:
        raise ValueError('Unpublished game route')
    return f'{SITE}/{path}/'


def public_games(rows):
    result = []
    for row in rows:
        source = row['game_url']
        target = game_url(source)
        item = dict(row, game_url=target)
        if row.get('share_text'):
            item['share_text'] = row['share_text'].replace(source, target)
        result.append(item)
    if any(domain in json.dumps(result) for domain in (OLD, CODEBERG)):
        raise ValueError('Legacy URL in game metadata')
    return result


def routes():
    rows = public_games(json.loads((HERE / 'lab-listing-stats.json').read_bytes())['games'])
    result = {r['game_slug']: r['game_url'] for r in rows}
    for slug in ('kubitori_hyakushou', 'inu_to_amayadori', 'usagi_no_hoshihiroi', 'irregular'):
        result[slug] = f'{SITE}/{slug}/'
    result[santa_lab.GAME_ID] = santa_lab.SITE
    result[korenanda_lab.NAME] = korenanda_lab.SITE
    result[hashigo_lab.NAME] = hashigo_lab.SITE
    result[sruatnec_lab.NAME] = sruatnec_lab.SITE
    result[joya_lab.NAME] = joya_lab.SITE
    return result


def download(key):
    repo, path = key.split('/', 1)
    revision = LIQUID_REV if key == LIQUID else LAB_REV
    url = f'https://raw.githubusercontent.com/chameleonjp-lab/{repo}/{revision}/{path}'
    body = subprocess.check_output(['curl', '-q', '--proto', '=https', '-fsS', '--retry', '2',
                                    '--max-time', '25', '--max-filesize', '500000', url])
    if digest(body) != PINS['sources'][key]:
        raise ValueError('Unexpected upstream file: ' + key)
    return body


def canonical_links(text):
    # Convert embedded offline entries and shares as well as live links.
    # Accept legacy links from an older cached catalog as input only.
    for old, new in RENAMED.items():
        for domain in (OLD, CODEBERG):
            text = text.replace(f'{domain}/{old}/', f'{SITE}/{new}/')
    return text.replace(OLD + '/', SITE + '/').replace(CODEBERG + '/', SITE + '/')


def catalog_links(text):
    start = text.index('const VERIFIED_PLAY_URL_MOVES = new Map([')
    end = text.index(']);', start) + 3
    before, after = canonical_links(text[:start]), canonical_links(text[end:])
    # Preserve only the old keys of the alias map for reading cached snapshots.
    aliases = re.sub(r'("https://[^"]+", )"([^"]+)"',
                     lambda m: m[1] + json.dumps(game_url(m[2])), text[start:end])
    a = after.index('// Keep lookup keys stable')
    b = after.index('if (!url) return game;', a)
    after = after[:a] + '''const url = VERIFIED_PLAY_URL_MOVES.get(original) ||
        (typeof original === "string" && original.startsWith("https://chameleonjp-lab.github.io/")
          ? "https://chameleonjp.com/" + original.split("/").slice(3).join("/") : null);
      ''' + after[b:]
    return before + aliases + after


def transform(key, body, sources):
    text = body.decode()
    if key == SENDER:
        text = sources[key].decode().replace(
            f"const officialOrigin = '{OLD}';\nconst officialOrigins = new Set([officialOrigin, '{SITE}']);",
            f"const officialOrigins = new Set(['{SITE}']);")
    elif key in (LAB + 'play-start-batch.mjs', LAB + 'ranking-files.mjs'):
        return sources[key]
    elif key == LIQUID:
        text = sources[key].decode().replace(f'location.origin === "{OLD}" || ', '')
    elif key in ('liquid_reversi/index.html', 'liquid_reversi/play.html'):
        text = text.replace('<script defer src="./src/game/play-count.js?v=20261212-retry-v1">',
                            '<script defer data-counts="daily-v2" src="./src/game/play-count.js?v=20261223-daily-v2">')
    elif key == CATALOG:
        text = catalog_links(text)
    elif key == DIRECTORY:
        text = canonical_links(text).replace('lab-catalog.js?v=' + PINS['previous'][CATALOG][:12],
                                             'lab-catalog.js?v=' + PINS['published'][CATALOG][:12])
        listed = korenanda_lab.rewrite(key, santa_lab.rewrite(key, text.encode()))
        listed = sruatnec_lab.rewrite(key, hashigo_lab.rewrite(key, listed))
        text = joya_lab.rewrite(key, listed).decode()
    elif key == LAB + 'ranking.html':
        from render import lab_text
        source = sources[key].decode().replace('</head>', '<meta name="lab-public-statistics" content="1">\n</head>', 1)
        text = catalog_links(lab_text(source, 'ranking.html')).replace('ranking-files.mjs?v=1', 'ranking-files.mjs?v=2')
    elif key == LAB + 'play-start-retain.js':
        text = text.replace(f'globalThis.location?.origin === "{OLD}" || ', '')
    elif key in (LAB + 'chameleol-hof.js', LAB + 'chameleol-ranking.js'):
        text = re.sub(r"""\(globalThis.location\?\.origin === "https://chameleonjp.com" \? ('[^']+') : '[^']+'\)""",
                      r'\1', text)
    else:
        raise ValueError('Unexpected release path: ' + key)
    return text.encode()


def stage(root, sources):
    files = {}
    for key, before in PINS['previous'].items():
        path = root / key
        data = path.read_bytes()
        if path.is_symlink() or digest(data) != before:
            raise ValueError('Unexpected pre-migration file: ' + key)
        updated = transform(key, data, sources)
        if digest(updated) != PINS['published'][key]:
            raise ValueError('Unexpected canonical output: ' + key)
        files[path] = updated
    for path, data in files.items():
        path.write_bytes(data)
    starts = (root / santa_lab.PREFIX / 'js/starts.js').read_text()
    if '/' + SENDER + '?v=94bd501c11a6' not in starts:
        raise ValueError('Santa must use the reviewed common sender')
    quiz = (root / korenanda_lab.PREFIX / 'js/app.js').read_text()
    ladder = (root / hashigo_lab.PREFIX / 'js/main.js').read_text()
    race = (root / sruatnec_lab.PREFIX / 'js/starts.js').read_text()
    bell = (root / joya_lab.PREFIX / 'game/starts.js').read_text()
    if '/' + SENDER + '?v=' + PINS['published'][SENDER][:12] not in bell:
        raise ValueError('Joya must use the reviewed common sender')
    if '/' + SENDER + '?v=438e30a15e27' not in race:
        raise ValueError('Ruatnec must use the reviewed common sender')
    if '/' + SENDER + '?v=513566cb6b75' not in ladder:
        raise ValueError('100 m Ladder must use the reviewed common sender')
    if '/' + SENDER + '?v=7c43f48cf941' not in quiz:
        raise ValueError('Korenanda must use the reviewed common sender')
    for url in set(routes().values()):
        if not (root / url.removeprefix(SITE + '/') / 'index.html').is_file():
            raise ValueError('Missing canonical game: ' + url)
    print('Verified canonical routes and cumulative senders for', len(routes()), 'modes')


def boards(root, sources, *, preview=False):
    # Do not publish private rows, original API responses, or ranking history.
    # Use the identical public allowlists, field filters, limits and checksums
    # as the Lab exporter. Failure stops the upload, preserving the last site.
    with tempfile.TemporaryDirectory() as folder:
        tmp = Path(folder)
        for key, data in sources.items():
            if key.startswith(LAB):
                dest = tmp / key.removeprefix(LAB)
                dest.parent.mkdir(exist_ok=True)
                dest.write_bytes(data)
        (tmp / 'package.json').write_text('{"type":"module"}')
        (tmp / 'routes.json').write_text(json.dumps(routes()))
        shutil.copyfile(HERE / 'public_boards.mjs', tmp / 'public_boards.mjs')
        out = tmp / 'output'
        out.mkdir()
        for name in ('index.html', 'ranking.html', 'inubo-ranking.html'):
            shutil.copyfile(root / LAB / name, out / name)
        node = ['node']
        if preview:
            node.extend(['--import', (HERE / 'test_public_boards.mjs').as_uri()])
        subprocess.run([*node, 'public_boards.mjs'], cwd=tmp, check=True, timeout=165,
                       env={'PATH': os.environ['PATH']})
        docs = [out / 'ranking-index.json']
        for category in ('boards', 'special'):
            docs.extend(sorted((out / category).iterdir()))
        if preview:
            expected = {'ranking-index.json', 'boards/iroate.json', 'special/inubo.json', 'special/chameleol.json'}
            if {p.relative_to(out).as_posix() for p in docs} != expected:
                raise ValueError('Missing fixture ranking')
            if any(b'PRIVATE' in p.read_bytes() or OLD.encode() in p.read_bytes() for p in docs):
                raise ValueError('Invalid public ranking projection')
        for file in docs:
            name = file.relative_to(out).as_posix()
            if name != 'ranking-index.json' and file.stem not in routes():
                raise ValueError('Unexpected ranking file')
            doc = json.loads(file.read_bytes())
            if doc['path'] != name or not re.fullmatch(r'[0-9a-f]{64}', doc['sha256']):
                raise ValueError('Invalid public ranking output')
            target = root / LAB / name
            target.parent.mkdir(exist_ok=True)
            with target.open('xb') as fp:
                fp.write(file.read_bytes())
        print('Prepared', len(docs), 'filtered public ranking files on the canonical origin')


def install(root, *, preview=False):
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(4) as pool:
        sources = dict(zip(PINS['sources'], pool.map(download, PINS['sources'])))
    stage(root, sources)
    boards(root, sources, preview=preview)


def verify_live():
    from concurrent.futures import ThreadPoolExecutor
    import time
    from kubitori import public_file
    pending = dict(PINS['published'])
    for name in ('settings/index.html', 'continue/index.html'):
        pending[name] = digest((HERE / 'continue/index.html').read_bytes())
    pending[LAB] = pending[DIRECTORY]
    for suffix in ('kubitori1', 'amayadori1', 'adcb85af67f9', 'b6915d96a876', '17f465f2fe35', '94bd501c11a6', '7c43f48cf941', '513566cb6b75', '438e30a15e27', pending[SENDER][:12]):
        pending[SENDER + '?v=' + suffix] = pending[SENDER]
    pending[CATALOG + '?v=' + pending[CATALOG][:12]] = pending[CATALOG]
    pending[LAB + 'ranking-files.mjs?v=2'] = pending[LAB + 'ranking-files.mjs']
    pending[LIQUID + '?v=20261223-daily-v2'] = pending[LIQUID]

    def check(key):
        try:
            data, mime = public_file(SITE + '/' + key)
            if key.split('?')[0].endswith(('.mjs', '.js')) and mime not in (b'application/javascript', b'text/javascript'):
                return None
            if digest(data) == pending[key]:
                return key
        except (OSError, subprocess.SubprocessError, ValueError):
            pass

    for pause in (0, 6, 15, 30):
        time.sleep(pause)
        with ThreadPoolExecutor(5) as pool:
            for key in pool.map(check, list(pending)):
                if key:
                    del pending[key]
        if not pending:
            for name in ('ranking-index.json', 'boards/iroate.json', 'special/inubo.json'):
                data, mime = public_file(SITE + '/' + LAB + name)
                doc = json.loads(data)
                if doc['path'] != name or not doc['sha256']:
                    raise ValueError('Invalid deployed ranking file')
                if name == 'ranking-index.json':
                    if any(routes().get(row['game_slug']) != row['game_url'] for row in doc['data']['games']):
                        raise ValueError('Unexpected ranking link')
            print('Verified canonical sender versions, public rankings, Liquid Reversi and settings on chameleonjp.com')
            return
    raise ValueError('Public migration files do not match: ' + ', '.join(pending))
