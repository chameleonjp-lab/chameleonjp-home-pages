"""Verify the staged tree against two independent sources before upload."""
from hashlib import sha256
import json
import os
from pathlib import Path
import stat

from head_spinner import REQUIRED, REV, PATH, verified_head

# Pages artifact 17279039376 plus exactly two Galaxy Shark license notices.
OUTSIDE = '582d2e6c500919348436cc09fce0c0f91f71619520d9de226293fba615b418c7'
# Reviewed pre-notice output used only for the existing historical archive check.
HISTORICAL_LAB_OUTSIDE = '5860c9bf63659cba3070cdc56a05da589aa2fa2a0e7f4d719c26f564fa196d27'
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


# Make the first date release fail closed if the live Lab or game changed.
# Once the exact two files are public, subsequent game releases are unaffected.
DATE_PREVIOUS_CATALOG = '50b3b1eda1ec9159599be16bb358422cf521d5ecda7ebbe3f2fa64f48df3097c'
DATE_PREVIOUS_INDEX = 'c70b193101937bbbc94974fd8501c227d2b0ca7fe9ae73ef61a38a6860605815'
DATE_TARGET_CATALOG = 'fec0d6575ab00cdb8fc53e196800dd3d48e2594df29191073f03d033e817719a'
DATE_GAME_RECEIPT = '499c56dfe93958fbb872e4eec931f6a3e9c877abd5b5454bf5d30dc79415b477'
DATE_PUBLIC_STATS = 'e55a9c4802636688a6c20d6c2f019d5d63785519dcbd0c0ce0b5861eacc507e6'
DATE_LAB = 'https://chameleonjp.com/chameleonjp_lab/'
DATE_GAME = 'https://chameleonjp.com/head_spinner/release.json'


def verify_date_rollout(root, wanted_catalog, wanted_index, read):
    refresh = '?review=' + wanted_catalog[:12]
    pairs = [(sha256(read(DATE_LAB + 'lab-catalog.js' + suffix)).hexdigest(),
              sha256(read(DATE_LAB + suffix)).hexdigest())
             for suffix in ('', refresh)]
    if pairs == [(wanted_catalog, wanted_index)] * 2:
        return
    if pairs != [(DATE_PREVIOUS_CATALOG, DATE_PREVIOUS_INDEX)] * 2:
        raise ValueError('Unexpected or mixed public Lab files; date release stopped')
    staged = sha256((root / 'head_spinner/release.json').read_bytes()).hexdigest()
    if (staged != DATE_GAME_RECEIPT or
            sha256(read(DATE_GAME + refresh)).hexdigest() != DATE_GAME_RECEIPT):
        raise ValueError('Head Spinner game revision changed; date release stopped')
    # Do not use the legacy pre-listing snapshot conversion for this release.
    if sha256(read(DATE_LAB + 'public-stats.json')).hexdigest() != DATE_PUBLIC_STATS:
        raise ValueError('Published statistics snapshot changed; date release stopped')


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
    publishing = os.environ.get('GITHUB_EVENT_NAME') in ('push', 'workflow_dispatch')
    wanted_catalog = PINS['files']['chameleonjp_lab/lab-catalog.js']['served']
    if publishing and wanted_catalog == DATE_TARGET_CATALOG:
        from head_spinner import read
        wanted_index = PINS['files']['chameleonjp_lab/index.html']['served']
        verify_date_rollout(Path('_site'), wanted_catalog, wanted_index, read)
    require_listable(Path('_site'), listed=LIST_HEAD_SPINNER and publishing)
