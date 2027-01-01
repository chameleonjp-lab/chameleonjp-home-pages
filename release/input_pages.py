"""Pin both game entries and their compatibility pages through deployment."""
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import time

PINS = json.loads(Path(__file__).with_suffix('.json').read_bytes())
SOURCES = {
    f'{slug}/index.html': f"https://raw.githubusercontent.com/chameleonjp-lab/{slug}/{PINS[slug]['commit']}/index.html"
    for slug in ('johba', 'kuma_no_fpsagashi')
}
PAGES = {f'{slug}/{name}': PINS[slug][name] for slug in ('johba', 'kuma_no_fpsagashi')
         for name in ('index.html', 'play.html')}


def check_inventory(outside):
    # Compare the four exact new digests before reconstructing the old catalog.
    for key, pin in PAGES.items():
        if outside.get(key) != pin['current']:
            raise ValueError('Unexpected game page: ' + key)
    outside.update({key: pin['previous'] for key, pin in PAGES.items()})


def verify_live(fetch, sleep=time.sleep):
    pending = set(PAGES)
    for delay in (0, 6, 15, 30):
        sleep(delay)
        for key in sorted(pending):
            url = 'https://chameleonjp.com/' + key.removesuffix('index.html')
            try:
                body, mime = fetch(url)
            except (ValueError, OSError, subprocess.SubprocessError):
                continue
            if mime == b'text/html' and sha256(body).hexdigest() == PAGES[key]['current']:
                pending.remove(key)
        if not pending:
            print('Verified Johba and Kuma entries and play.html')
            return
    raise ValueError('Stale game pages: ' + ', '.join(sorted(pending)))
