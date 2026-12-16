"""Verify the staged tree against two independent sources before upload."""
from hashlib import sha256
import json
import os
from pathlib import Path
import stat

from head_spinner import REQUIRED, REV, PATH, verified_head

# Published Pages artifact 16949908148, excluding only head_spinner/ (#44).
OUTSIDE = '22355b612a51d90bf352fa700af91425909149f7d77fe884e64f49b6522d5b3a'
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


if __name__ == '__main__':
    verify(Path('_site'), os.environ['EXPECTED'], verified_head())
