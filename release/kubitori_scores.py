"""Exact static score links for X. No uploaded user data or execution of game code."""
import json
import lzma
import re

from lab_update import digest

REV = '650764c4d3293b3dc19e18871a5bf365ccd35827'
FILES = {
    'index.html': '05534d60733dbb1fd32d94ee9791a64168e8c322607b98e46d998835592b5c5a',
    'styles/language.css': '51fd99a21b0f633870e607c1ee5d8d1e5ff43b7d94a9bc15bc4ff9f3a58e1850',
    'src/app.mjs': 'e0ff4217d60f064ea17c9f5fa92878e4177cd54028c8cb9a99de5178e6086340',
    'src/ui/share.mjs': 'ab8185f77b4ba0c22f66717a04f79480eca0ab64be5f5a4bf78f543204be7beb',
    'src/ui/score-link.mjs': '62485da56cdfad52b7bbb276cf05cbdadc5f4bf91f58ddc1dcd4d53c57bc2a06',
    'src/i18n/share.mjs': '771a933443187362bddc523af26c7d02f0cd5d94cd5f32a755e47f69e5628573',
}
PREFIX = 'kubitori_hyakushou/r/'
BASE = 'https://chameleonjp.com/' + PREFIX
TITLE_REV = '0888f68b9b902dd2156d207e162ef0f04925078f'
BUNDLE = 'https://raw.githubusercontent.com/chameleonjp-lab/kubitori_hyakushou/' + TITLE_REV + '/tools/score-cards.xz'
FIRST_PACKED = '43d10056b16a0fe76e9d8e69037c0d308b5d0e8e9e15dea0930d164a69825b62'
FIRST_INVENTORY = '124ce2cb166f52232234d1f3368c623ecc1902cad5526482818de1bc5e40aeaf'
FIRST_SAMPLES = {
    '13-0': '6d05b0337cbd0e7fc5c8db8017f506b2b7583e477ec941cbc7c19eaf870a0081',
    '617-37': 'c946424cea23abc2ec6b26add1e76500046425946277f892da798f128eb8956d',
    'clear': '0993d70467a907eb3ae0c7d53c1400d458e6a80210287b58a5b3b6713c388eb0',
    'd37': 'b1bfb819c9f33c6ef63e51c45ec2575b9b89566184643435789d8c43df5dc125',
}
# Keep the previous release pins separate from the corrected edition.
PACKED = '4e922369c2a6ba430ad398827dc121ee723103a60f441ffe1363286b34f785da'
INVENTORY = '72250411aa928be49448e2c6fb8ae3487bbad4ea0ddf85d15fe3f8c60ef6e95c'
SAMPLES = {
    '13-0': '14a92498ac88aa933f6fff45f384475aca2fb25e5d9f03d64e4fcb862e578dd5',
    '617-37': 'cb3b11b371e708c639c813fffea79e29cf4261f47dcb064a24f91e3fd512c416',
    'clear': 'aa973d7fd046de919e902cc53a44f2dea2e5f40110137d8be4b794ea33211d66',
    'd37': '5ee923d818f7ffd9d76956a0db9b40c5bdbd10590bf6b2a0328ee770649416a5',
}
KEY = re.compile(r'clear|(?:d|[0-9]{1,3}-)[0-9]{1,2}')


def page(key):
    if not KEY.fullmatch(key):
        raise ValueError('Unexpected Running Farmer score')
    if key == 'clear':
        result = '本陣突入！ 1,000 m · 回避 66 回'
    elif key.startswith('d'):
        result = f'回避 {key[1:]} 回'
    else:
        metres, dodges = key.split('-')
        result = f'{metres} m · 回避 {dodges} 回'
    title = f'首獲り百姓 | {result}'
    url = BASE + key
    # Keep the metadata on this URL. A browser opens the game without adding a
    # back-button loop. A link unfurler needs neither JavaScript nor a redirect.
    return f"""<!doctype html>
<html lang="ja">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}</title>
<link rel="canonical" href="{url}.html?v=title1">
<meta property="og:type" content="website">
<meta property="og:url" content="{url}.html?v=title1">
<meta property="og:title" content="{title}">
<meta property="og:description" content="Running Farmer · 関ヶ原 先陣突破">
<meta property="og:image" content="{url}.jpg?v=title1">
<meta property="og:image:width" content="800">
<meta property="og:image:height" content="420">
<meta property="og:image:type" content="image/jpeg">
<meta property="og:image:alt" content="{title}">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="{title}">
<meta name="twitter:description" content="Running Farmer · 関ヶ原 先陣突破">
<meta name="twitter:image" content="{url}.jpg?v=title1">
<meta name="twitter:image:alt" content="{title}">
<script>location.replace("../")</script>
</head>
<body><a href="../">首獲り百姓を遊ぶ · Play Running Farmer</a></body>
</html>
""".encode()


def cards(packed):
    if digest(packed) != PACKED:
        raise ValueError('Unexpected Running Farmer score archive')
    # The archive contains only an ASCII key and length followed by JPEG bytes.
    data = lzma.decompress(packed, format=lzma.FORMAT_XZ, memlimit=32 << 20)
    offset = 0
    seen = set()
    while offset < len(data):
        end = data.index(b'\n', offset, offset + 32)
        key, length = data[offset:end].decode('ascii').split(' ')
        length = int(length)
        if key in seen or not KEY.fullmatch(key) or not 2000 < length < 100000:
            raise ValueError('Invalid score key or size')
        seen.add(key)
        offset = end + 1 + length
        image = data[end + 1:offset]
        if len(image) != length or not image.startswith(b'\xff\xd8') or not image.endswith(b'\xff\xd9'):
            raise ValueError('Invalid score JPEG')
        yield key, image
    if len(seen) != 2190 or not SAMPLES.keys() <= seen:
        raise ValueError('Incomplete score cards')


def install(root, fetch):
    directory = root / PREFIX
    directory.mkdir()
    for key, image in cards(fetch(BUNDLE)):
        (directory / (key + '.jpg')).write_bytes(image)
        (directory / (key + '.html')).write_bytes(page(key))
    print('Staged Running Farmer score links and JPEGs')


def check(outside):
    paths = {k: outside.pop(k) for k in list(outside) if k.startswith(PREFIX)}
    if digest(json.dumps(paths, sort_keys=True, separators=(',', ':')).encode()) != INVENTORY:
        raise ValueError('Unexpected Running Farmer score inventory')
    print('Verified Running Farmer score pages and images:', len(paths))


def public_checks():
    for key, expected in SAMPLES.items():
        for suffix in ('', '?v=title1'):
            yield BASE + key + '.html' + suffix, key + '.html', digest(page(key))
            yield BASE + key + '.jpg' + suffix, key + '.jpg', expected
