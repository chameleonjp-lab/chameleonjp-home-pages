"""Read-only inventory of the approved Pages archive and the two live cache views."""
import json
import sys
import tarfile
import time
from hashlib import sha256
from pathlib import Path
from zipfile import ZipFile
from urllib.error import HTTPError

from catalog import BASELINE, CURRENT_PRE_NOTICE_OUTSIDE, HISTORICAL_LAB_OUTSIDE, catalog
from head_spinner import PATH, REV, SITE, read


def inventory(archive):
    if sha256(archive.read_bytes()).hexdigest() != 'dda79e589cb1e0dce4ca62dd542d4c21452b319c63c3784ac9799d0061f5e95a':
        raise ValueError('Unknown Pages artifact')
    outside = {}
    with ZipFile(archive) as z, z.open('artifact.tar') as stream, tarfile.open(fileobj=stream, mode='r|') as tar:
        for entry in tar:
            key = entry.name.removeprefix('./')
            if entry.isfile() and not key.startswith('head_spinner/'):
                data = tar.extractfile(entry).read()
                if key == 'chameleonjp_lab/games.html':
                    guide = data
                outside[key] = sha256(data).hexdigest()
    if catalog(outside) != BASELINE:
        raise ValueError('Wrong baseline')
    print('Approved outside', len(outside), catalog(outside))
    print('Guide', outside['chameleonjp_lab/games.html'])
    from lab_update import candidate, COUNT_ONLY_SERVED, DIRECTORY, GUIDE, PINS
    updated = candidate(outside, guide)
    if updated.get(DIRECTORY) != COUNT_ONLY_SERVED or catalog(updated) != CURRENT_PRE_NOTICE_OUTSIDE:
        raise ValueError('Candidate differs from the current pre-notice archive: ' + catalog(updated))
    # Restore only the old count label in a separate inventory for the historical check.
    historical = {**updated, DIRECTORY: PINS['files'][DIRECTORY]['served']}
    if catalog(historical) != HISTORICAL_LAB_OUTSIDE:
        raise ValueError('Candidate differs from the historical archive: ' + catalog(historical))
    print('Reviewed guide', updated[GUIDE], 'new inventory', catalog(updated))
    Path('outside.json').write_text(json.dumps(outside, sort_keys=True))
    return outside


def context(mode, suffix, files):
    # An old game's manifest need not include the listing image. Record
    # that separately from the byte-for-byte comparison with its own release.
    image = 'assets/head-spinner-share.jpg'
    if image not in files:
        try:
            digest = sha256(read(SITE + image + suffix)).hexdigest()
        except HTTPError as exc:
            if exc.code != 404:
                raise
            digest = '404'
        print(mode, image, digest)
    # Only static files. No client code, counters or database connections.
    for key in ('index.html', 'games.html', 'lab-catalog.js', 'play-start.js', 'release.json'):
        path = 'chameleonjp_lab/' + key
        data = read('https://chameleonjp.com/' + path + suffix)
        print(mode, path, sha256(data).hexdigest(), 'spinner-reference', b'head_spinner' in data)


def audit():
    versions = []
    for mode, suffix in [('ordinary', ''), ('refresh', '?review=' + str(time.time_ns()))]:
        data = json.loads(read(SITE + 'release.json' + suffix))
        if not REV.fullmatch(data['commit']) or not data['files']:
            raise ValueError('Invalid manifest')
        print(mode, data['commit'], len(data['files']), flush=True)
        for name, digest in data['files'].items():
            if not PATH.fullmatch(name) or sha256(read(SITE + name + suffix)).hexdigest() != digest:
                raise ValueError('Mismatch: ' + name)
            print(mode, name, digest)
        if sha256(read(SITE + suffix)).hexdigest() != data['files']['index.html']:
            raise ValueError('Root differs')
        context(mode, suffix, data['files'])
        versions.append(data)
    if versions[0] != versions[1]:
        raise ValueError('Cache views disagree')
    print('Both views agree on every asset')


if __name__ == '__main__':
    if len(sys.argv) == 2:
        inventory(Path(sys.argv[1]))
    else:
        audit()
