"""Install the reviewed story player only. Do not extract or run the source tree."""
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import re
import stat
import subprocess
import time
from zipfile import ZipFile

from kubitori import public_file

NAME = 'inu_to_amayadori'
PREFIX = NAME + '/'
SITE = 'https://chameleonjp.com/' + PREFIX
PIN = Path(__file__).with_suffix('.json')
REQUIRED = {'index.html', 'edition22/play.js', 'edition22/manuscript.js',
            'edition22/routes.js', 'edition22/reading.js', 'edition22/play.css',
            'art/title.webp', 'art/sunny.webp', 'art/sunny-tall.webp', 'art/share.jpg',
            'art/amayadori.woff', 'art/OFL.txt', 'integration/starts.js'}
PATH = re.compile(r'(?:index|edition1[78])\.html|(?:edition(?:17|18|22)|integration)/[\w-]+\.(?:js|css)|art/[\w-]+\.(?:webp|jpg|woff|svg|txt)', re.ASCII)


def digest(data):
    return sha256(data).hexdigest()


def manifest():
    doc = json.loads(PIN.read_bytes())
    rev, files = doc['commit'], doc['files']
    if (not re.fullmatch('[a-f0-9]{40}', rev) or not REQUIRED <= files.keys()
            or any(not PATH.fullmatch(k) or not re.fullmatch('[a-f0-9]{64}', v)
                   for k, v in files.items())):
        raise ValueError('Invalid Amayadori revision or asset manifest')
    return rev, files


def download(rev):
    url = f'https://codeload.github.com/chameleonjp-lab/{NAME}/zip/{rev}'
    return subprocess.check_output([
        'curl', '-q', '--proto', '=https', '-fsS', '--retry', '2',
        '--max-filesize', '90000000', '--max-time', '100', url
    ], timeout=320)


def verified_files(archive, rev, files):
    base = f'{NAME}-{rev}/dist/'
    data = {}
    size = 0
    with ZipFile(BytesIO(archive)) as source:
        for entry in source.infolist():
            if entry.is_dir() or not entry.filename.startswith(base):
                continue
            key = entry.filename[len(base):]
            size += entry.file_size
            if (key not in files or key in data or not PATH.fullmatch(key)
                    or size > 90000000 or entry.file_size > 4000000
                    or stat.S_ISLNK(entry.external_attr >> 16)):
                raise ValueError('Unexpected archive entry: ' + key)
            body = source.read(entry)
            if digest(body) != files[key]:
                raise ValueError('Content mismatch: ' + key)
            data[key] = body
    if data.keys() != files.keys():
        raise ValueError('Incomplete game package')
    html = data['index.html']
    if any(marker.encode() not in html for marker in (
            f'rel="canonical" href="{SITE}"', f'property="og:url" content="{SITE}"',
            f'property="og:image" content="{SITE}art/share.jpg"',
            f'name="twitter:image" content="{SITE}art/share.jpg"', 'class="warm"')):
        raise ValueError('Incorrect sharing URL or introduction')
    return data


def install(root, fetch=download):
    rev, files = manifest()
    data = verified_files(fetch(rev), rev, files)
    target = root / NAME
    target.mkdir()
    for key, body in data.items():
        output = target / key
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_bytes(body)
    print('Staged Amayadori', rev, len(files), 'files')


def check_additions(outside):
    _, files = manifest()
    actual = {k[len(PREFIX):]: outside.pop(k) for k in list(outside) if k.startswith(PREFIX)}
    if actual != files:
        raise ValueError('Amayadori inventory or digest mismatch')


def verify_live(fetch=public_file):
    rev, files = manifest()
    types = {'.js': {b'text/javascript', b'application/javascript'}, '.html': {b'text/html'},
             '.css': {b'text/css'}, '.jpg': {b'image/jpeg'}, '.webp': {b'image/webp'}}
    pending = {SITE: ('index.html', files['index.html'])}
    pending.update({SITE+k: (k, files[k]) for k in sorted(REQUIRED)})

    def check(url):
        key, expected = pending[url]
        try:
            body, mime = fetch(url)
            allowed = types.get(Path(key).suffix)
            return digest(body) == expected and (not allowed or mime in allowed)
        except (ValueError, OSError, subprocess.SubprocessError):
            return False

    for pause in (0, 6, 15, 30):
        time.sleep(pause)
        with ThreadPoolExecutor(4) as pool:
            failed = [url for url, ok in zip(pending, pool.map(check, pending)) if not ok]
        if not failed:
            print('Verified Amayadori', SITE, rev, 'and all required entry assets')
            return
        pending = {url: pending[url] for url in failed}
    raise ValueError('Amayadori not current: ' + ', '.join(pending))
