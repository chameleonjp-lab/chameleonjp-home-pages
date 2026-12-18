"""Verify the staged tree against two independent sources before upload."""
from hashlib import sha256
import json
import os
from pathlib import Path
import stat

from head_spinner import REQUIRED, REV, PATH, verified_head

# Baseline from Pages artifact 16949908148. OUTSIDE includes the reviewed Lab delta through a2a95d8 (artifact 17129383603 + two Lab files).
OUTSIDE = '781fb41a619c194fae124fcdbf309bb1bae57551ebcb1e7c2184a8a1748ff4c8'
BASELINE = '9f415b28b87391e548dc06e4c452a859ab1ce5b09f58b329f3708ad153777c47'
LIQUID = {
    'liquid_reversi/src/render/board.js': 'cb42af17c4fd89f9b2763dccd86614056e5b5c1684faf7ba68ee06de29b7575d',
    'liquid_reversi/src/render/flat-board.js': 'a96f28af1a0391f03b428b026539e9b8715a05222458a98b1222a6d28056cc42',
    'liquid_reversi/src/ui/hud.js': '8cc6291714afad37bcc2fd3de1ad8d8b37bf90a1a5417075a44f2a0f4bf5d794',
}


def catalog(files):
    return sha256(json.dumps(files, sort_keys=True, separators=(',', ':')).encode()).hexdigest()


def verify(root, expected, head):
    def fail(error):
        raise error

    if not stat.S_ISDIR(root.lstat().st_mode):
        raise ValueError('Invalid site directory')
    outside, game = {}, {}
    for folder, dirs, names in os.walk(root, followlinks=False, onerror=fail):
        for name in dirs:
            if name.startswith('.') or not stat.S_ISDIR((Path(folder) / name).lstat().st_mode):
                raise ValueError('Invalid directory: ' + name)
        for name in names:
            path = Path(folder) / name
            key = path.relative_to(root).as_posix()
            if not stat.S_ISREG(path.lstat().st_mode) or (name.startswith('.') and key != '.nojekyll'):
                raise ValueError('Invalid path: ' + key)
            table = game if key.startswith('head_spinner/') else outside
            key = key.removeprefix('head_spinner/')
            if key in table:
                raise ValueError('Duplicate path: ' + key)
            table[key] = sha256(path.read_bytes()).hexdigest()

    if outside.pop('.nojekyll', None) != sha256(b'').hexdigest():
        raise ValueError('Missing or modified packaging-only .nojekyll')
    if any(outside.get(path) != digest for path, digest in LIQUID.items()):
        raise ValueError('Liquid #52 runtime changed')
    if catalog(outside) != OUTSIDE:
        raise ValueError('Unapproved change outside Head Spinner: ' + catalog(outside))
    if game.pop('release.json', None) != expected:
        raise ValueError('Manifest differs from package output')
    release = json.loads((root / 'head_spinner/release.json').read_bytes())
    if (not REV.fullmatch(head) or head != release['commit'] or release['files'] != game
            or not REQUIRED <= game.keys() or any(not PATH.fullmatch(key) for key in game)):
        raise ValueError('Unverified revision, path or content')
    print('Verified', head, len(game), 'runtime files + manifest,', len(outside), 'other files')


def require_listable(root, *, listed=True):
    from lab_update import IMAGE, digest
    from head_spinner import read, SITE
    key = 'assets/head-spinner-share.jpg'
    if digest((root / 'head_spinner' / key).read_bytes()) != IMAGE:
        raise ValueError('Unreviewed share image')
    if not listed:
        # Bootstrap the reviewed image alongside the game before advertising it.
        return
    # The independent game release has to be available before the listing.
    # Later game-only releases can change every other byte.
    for suffix in ['', '?review=' + IMAGE[:16]]:
        if (json.loads(read(SITE + 'release.json' + suffix))['files'].get(key) != IMAGE or
                digest(read(SITE + key + suffix)) != IMAGE):
            raise ValueError('Release the reviewed game and image before listing')


if __name__ == '__main__':
    from lab_update import PINS, GUIDE, GUIDE_SERVED, LIST_HEAD_SPINNER, digest
    verify(Path('_site'), os.environ['EXPECTED'], verified_head())
    for key, expected in {**{k:v['served'] for k,v in PINS['files'].items()},GUIDE:GUIDE_SERVED}.items():
        if digest((Path('_site')/key).read_bytes()) != expected:
            raise ValueError('Unexpected rendered Lab file: ' + key)
    require_listable(Path('_site'), listed=LIST_HEAD_SPINNER and
                     os.environ.get('GITHUB_EVENT_NAME') in ('push', 'workflow_dispatch'))
