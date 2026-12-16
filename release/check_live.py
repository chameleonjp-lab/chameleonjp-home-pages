"""Read-only source comparison for review. No browser, storage or game requests."""
from datetime import datetime, timedelta, timezone
from hashlib import sha256
import json
import time
from head_spinner import read, SITE, REV


def check():
    suffix = '?review=' + str(time.time_ns())
    raw = read(SITE + 'release.json' + suffix)
    manifest = json.loads(raw)
    if not REV.fullmatch(manifest['commit']):
        raise ValueError('Invalid public revision')
    print('Live', datetime.now(timezone(timedelta(hours=9))).isoformat(),
          manifest['commit'], 'release.json', sha256(raw).hexdigest())
    for key in ['index.html', 'style.css', 'src/app.js', 'src/game.js']:
        digest = sha256(read(SITE + key + suffix)).hexdigest()
        print('Live', key, digest)
        if digest != manifest['files'][key]:
            raise ValueError('Public bytes differ from manifest: ' + key)


if __name__ == '__main__':
    check()
