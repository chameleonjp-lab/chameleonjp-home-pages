"""Verify the staged tree against two independent sources before upload."""
from hashlib import sha256
import json
import os
from pathlib import Path
import stat

import kubitori
import amayadori
import amayadori_lab
import kubitori_card
import kubitori_counts
import kubitori_scores
import story_hidden
import usagi
import input_pages
import irregular
import santa
import nail_art
import sruatnec
import joya
import pdca
import jimaku
import ohmygod
import korenanda
import hashigo
from head_spinner import REQUIRED, REV, PATH, verified_head

# Verified deployed artifact 17310725176 plus two Galaxy Shark license notices.
OUTSIDE = '80a0447701123a37eb6869b50f1889bca554d4cdb519909b5e7ccdaa23551b17'
# Older reviewed rendering of the Lab listing, for the historical archive check only.
HISTORICAL_LAB_OUTSIDE = '5860c9bf63659cba3070cdc56a05da589aa2fa2a0e7f4d719c26f564fa196d27'
# Current listing as deployed before the two notices.
CURRENT_PRE_NOTICE_OUTSIDE = '740a6dcab07242417a050ca9a4c70f2352c1b5047b9836511116bef14f3b6bb4'
COUNT_PREVIOUS_INDEX = '67bd2a072254fea73bf51d89e34199cdb596b993c04e1130f5886e192e5707d1'
COUNT_GAME_RECEIPT = 'a1d29b1d3656de38b7860d73302b6c44fba51aaa8e2f43f40d8a1f788611567b'
BASELINE = '9f415b28b87391e548dc06e4c452a859ab1ce5b09f58b329f3708ad153777c47'
LIQUID = {
    'liquid_reversi/src/render/board.js': 'cb42af17c4fd89f9b2763dccd86614056e5b5c1684faf7ba68ee06de29b7575d',
    'liquid_reversi/src/render/flat-board.js': 'a96f28af1a0391f03b428b026539e9b8715a05222458a98b1222a6d28056cc42',
    'liquid_reversi/src/ui/hud.js': '8cc6291714afad37bcc2fd3de1ad8d8b37bf90a1a5417075a44f2a0f4bf5d794',
}


def catalog(files):
    return sha256(json.dumps(files, sort_keys=True, separators=(',', ':')).encode()).hexdigest()


def verify(root, expected, head, *, farmer=False, story=False, bunny=False, horror=False, disc=False, nails=False, quiz=False, ladder=False, race=False, voices=False, bell=False, cycle=False, controls=False, subtitles=False):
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
    if controls:
        input_pages.check_inventory(outside)
    if subtitles:
        jimaku.check_additions(outside)
    if cycle:
        pdca.check_additions(outside)
    if bell:
        joya.check_additions(outside)
    if voices:
        ohmygod.check_additions(outside)
    if race:
        sruatnec.check_additions(outside)
    if ladder:
        hashigo.check_additions(outside)
    if quiz:
        korenanda.check_additions(outside)
    if nails:
        nail_art.check_additions(outside)
    if disc:
        santa.check_additions(outside)
    if horror:
        irregular.check_additions(outside)
    if bunny:
        usagi.check_additions(outside)
    if story:
        kubitori_card.check_title(root, outside)
        kubitori_counts.check_fresh(outside)
        story_hidden.check(outside)
        kubitori_counts.check(outside)
        amayadori_lab.check_additions(outside)
        amayadori.check_additions(outside)
    if farmer:
        kubitori_card.check(root, outside)
        kubitori_scores.check(outside)
        kubitori.check_additions(outside)
    # Normalize only the two identical, reviewed settings pages for the
    # historical whole-site digest. No other file is exempt from comparison.
    for key in ('settings/index.html', 'continue/index.html'):
        if key in outside:
            if outside[key] != 'a368efd2422c94b75b28c1afb6768894524c9eaec379594d1ec99b01a3339583':
                raise ValueError('Unexpected settings page')
            outside[key] = '2264e51938c9803c534b67b1e208b9c9d05183a0239125cb775a7579b7842992'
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
# Public index before Joya, paired with the unchanged canonical catalog.
PREVIOUS_CANONICAL_INDEX = '15b7206945930cdb887a37136059f1d1b043bc5bfa2f27d7ba2b436c994fba5c'


def verify_date_rollout(root, wanted_catalog, wanted_index, read, *, previous=None, game_receipt=None):
    previous = (DATE_PREVIOUS_CATALOG, DATE_PREVIOUS_INDEX) if previous is None else previous
    game_receipt = DATE_GAME_RECEIPT if game_receipt is None else game_receipt
    refresh = '?review=' + wanted_index[:12]
    pairs = [(sha256(read(DATE_LAB + 'lab-catalog.js' + suffix)).hexdigest(),
              sha256(read(DATE_LAB + suffix)).hexdigest())
             for suffix in ('', refresh)]
    if pairs == [(wanted_catalog, wanted_index)] * 2:
        return
    # On subsequent releases both live reads must match the pinned #303 edition.
    if wanted_index == kubitori.COUNT_ONLY_SERVED and pairs == [(wanted_catalog, kubitori.SERVED)] * 2:
        return
    if wanted_index == kubitori.COUNT_ONLY_SERVED and pairs == [(wanted_catalog, kubitori_card.LISTED)] * 2:
        return
    if (wanted_index == kubitori.COUNT_ONLY_SERVED and wanted_catalog == DATE_TARGET_CATALOG
            and pairs == [amayadori_lab.pair()] * 2):
        return
    if (wanted_index == kubitori.COUNT_ONLY_SERVED and wanted_catalog == DATE_TARGET_CATALOG
            and pairs == [(amayadori_lab.pair()[0], kubitori_counts.COUNTED)] * 2):
        return
    current = story_hidden.PUBLIC
    if (wanted_index == kubitori.COUNT_ONLY_SERVED and wanted_catalog == DATE_TARGET_CATALOG
            and pairs == [(current[story_hidden.CATALOG], current[story_hidden.DIRECTORY])] * 2):
        return
    if (wanted_index == kubitori.COUNT_ONLY_SERVED and wanted_catalog == DATE_TARGET_CATALOG
            and pairs == [(current[story_hidden.CATALOG], kubitori_counts.FRESH)] * 2):
        return
    if (wanted_index == kubitori.COUNT_ONLY_SERVED and wanted_catalog == DATE_TARGET_CATALOG
            and pairs == [(current[story_hidden.CATALOG], kubitori_card.TITLED)] * 2):
        return
    from counts_browser_origin import AFTER as STATS_DIRECTORY
    if (wanted_index == kubitori.COUNT_ONLY_SERVED and wanted_catalog == DATE_TARGET_CATALOG
            and pairs == [(current[story_hidden.CATALOG], STATS_DIRECTORY)] * 2):
        return
    from usagi_lab import INDEX_HASH, INDEX_HASH_PREVIOUS
    from irregular_lab import INDEX_HASH as IRREGULAR_INDEX, INDEX_HASH_PREVIOUS as PRIOR_IRREGULAR_INDEX
    if (wanted_index == kubitori.COUNT_ONLY_SERVED and wanted_catalog == DATE_TARGET_CATALOG
            and pairs in ([(current[story_hidden.CATALOG], INDEX_HASH_PREVIOUS)] * 2,
                          [(current[story_hidden.CATALOG], INDEX_HASH)] * 2,
                          [(current[story_hidden.CATALOG], PRIOR_IRREGULAR_INDEX)] * 2,
                          [(current[story_hidden.CATALOG], IRREGULAR_INDEX)] * 2)):
        return
    from canonical import PINS as canonical, CATALOG, DIRECTORY
    if (wanted_index == kubitori.COUNT_ONLY_SERVED and wanted_catalog == DATE_TARGET_CATALOG
            and any(pairs == [(canonical['published'][CATALOG], index)] * 2
                    for index in (PREVIOUS_CANONICAL_INDEX, canonical['published'][DIRECTORY]))):
        return
    if pairs != [previous] * 2:
        raise ValueError('Unexpected or mixed public Lab files; date release stopped')
    staged = sha256((root / 'head_spinner/release.json').read_bytes()).hexdigest()
    if (staged != game_receipt or
            sha256(read(DATE_GAME + refresh)).hexdigest() != game_receipt):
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


def stage_games(root):
    # The second directory patch is pinned to the result of the first one.
    kubitori.install(root)
    kubitori_scores.install(root, kubitori.download)
    kubitori_card.install(root)
    amayadori.install(root)
    amayadori_lab.install(root)
    kubitori_counts.install(root)
    story_hidden.install(root)
    kubitori_counts.install_fresh(root)
    kubitori_card.install_title(root)
    usagi.install(root)
    irregular.install(root)
    santa.install(root)
    nail_art.install(root)
    korenanda.install(root)
    hashigo.install(root)
    sruatnec.install(root)
    joya.install(root)
    pdca.install(root)
    jimaku.install(root)
    ohmygod.install(root)


if __name__ == '__main__':
    from lab_update import COUNT_ONLY_SERVED, DIRECTORY, PINS, GUIDE, GUIDE_SERVED, LIST_HEAD_SPINNER, digest
    verify(Path('_site'), os.environ['EXPECTED'], verified_head(), controls=True)
    served = {**{k:v['served'] for k,v in PINS['files'].items()},GUIDE:GUIDE_SERVED}
    if LIST_HEAD_SPINNER:
        served[DIRECTORY] = COUNT_ONLY_SERVED
    for key, expected in served.items():
        if digest((Path('_site')/key).read_bytes()) != expected:
            raise ValueError('Unexpected rendered Lab file: ' + key)
    publishing = os.environ.get('GITHUB_EVENT_NAME') in ('push', 'workflow_dispatch')
    wanted_catalog = PINS['files']['chameleonjp_lab/lab-catalog.js']['served']
    if publishing and wanted_catalog == DATE_TARGET_CATALOG:
        from head_spinner import read
        wanted_index = served[DIRECTORY]
        if LIST_HEAD_SPINNER:
            verify_date_rollout(Path('_site'), wanted_catalog, wanted_index, read,
                                previous=(DATE_TARGET_CATALOG, COUNT_PREVIOUS_INDEX),
                                game_receipt=COUNT_GAME_RECEIPT)
        else:
            verify_date_rollout(Path('_site'), wanted_catalog, wanted_index, read)
    require_listable(Path('_site'), listed=LIST_HEAD_SPINNER and publishing)
    # Only after verifying the base tree, install the game and verify the entire upload.
    stage_games(Path('_site'))
    verify(Path('_site'), os.environ['EXPECTED'], verified_head(), farmer=True, story=True, bunny=True, horror=True, disc=True, nails=True, quiz=True, ladder=True, race=True, voices=True, bell=True, cycle=True, controls=True, subtitles=True)
    import usagi_lab
    usagi_lab.stage(Path('_site'), preview=True)
    # Rehearse the exact final transforms and exporter with synthetic scores
    # in the disposable inventory job. PRs cannot activate this output.
    if os.environ.get('GITHUB_EVENT_NAME') == 'pull_request':
        import canonical
        import counts_browser_origin
        counts_browser_origin.apply('_site')
        usagi_lab.stage(Path('_site'))
        canonical.install(Path('_site'), preview=True)
