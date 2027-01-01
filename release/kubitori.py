"""Stage a pinned, static Running Farmer release. Do not run upstream code."""
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import re
import subprocess

import kubitori_scores as scores
from lab_update import COUNT_ONLY_SERVED, DIRECTORY, digest

PREFIX = 'kubitori_hyakushou/'
SITE = 'https://chameleonjp.com/' + PREFIX
IMAGE = 'assets/images/share.jpg'
# Only the thumbnail path from Lab #303, on top of its approved rendering.
SERVED = 'b4f19741a0791cc2ac6d952717ccb4ae0cdfc8ba64c72d0d8e34bb4331b00169'
SLOT = b'    const GAME_THUMBNAILS = new Map([\n'
ROW = f'      ["{PREFIX}", "{IMAGE}"],\n'.encode()
REQUIRED = {'index.html', IMAGE, 'src/app.mjs', 'src/ui/share.mjs',
            'src/i18n/catalog.mjs', 'styles/style.css', 'vendor/three/three.mjs',
            'licenses/three-license.txt', 'licenses/yuji-license.txt'}
PATH = re.compile(r'index\.html|(?:assets|src|styles|vendor|licenses)/(?:[\w-]+/)*[\w-]+\.(?:mjs|webp|jpg|woff|mp3|txt|css)', re.ASCII)


def counter_manifest():
    doc = json.loads(Path(__file__).with_name('kubitori.json').read_bytes())
    files = doc['files']
    if (not re.fullmatch('[a-f0-9]{40}', doc['commit']) or not REQUIRED <= files.keys()
            or any(not PATH.fullmatch(k) or not re.fullmatch('[a-f0-9]{64}', v)
                   for k, v in files.items())):
        raise ValueError('Invalid Running Farmer revision or file list')
    # Keep the reviewed game manifest intact. The counter only changes
    # the start hook and introduces its small browser-side adapter.
    if digest(Path(__file__).with_name('kubitori.json').read_bytes()) != '44f79a97bedb2960ee4e299efbddc6e79eacb07631984adeb344fc2a3e6735ad':
        raise ValueError('Unexpected Running Farmer base manifest')
    files['src/app.mjs'] = 'e8ee2e483d17b08fbd0976678d62f86224660e19988fae4f3e02b591e9ada166'
    files['src/core/starts.mjs'] = '2966fec3e21d9dbc60bc5a6a3f3c5d21cb65934e0d483b54b32fdf4b1fec584a'
    return 'fee2eb4d849471f1adfab87f5597307edff3b216', files


# The X WebView fix changes only these four files from the counted release.
SHARE_REV = '0e56806dee4052e106f188261fcbfc79c9512515'
SHARE_FILES = {
    'index.html': '09e90cb2d5850be03e21d2e65ea4f5785fef2224c301e0186e588d0da6f71002',
    'src/app.mjs': '52df446016fa6f3855297d1939434e98a21281f130b3509ed95dd8c7cc8cf4e5',
    'src/ui/share.mjs': '92f327dff91489404ca756803d04e03dd749fb0849a449a14c2d3ac79abab0c6',
    'styles/language.css': '85c1e95eeae260be5d118e3b27c8e41154c28bf6deaa31410a7766a2af860a02',
}


LABEL_REV = '271cb7a8f6a6cb44d7fae5f40cbd05e1fe5f2b6f'
LABEL_FILES = {
    'index.html': '39a2c3317c01a2ab68a68d3895b36abacf0fee2b302c8bce300ba5ad30da0d0e',
    'src/i18n/ja.mjs': '06208ec438663176b6dc551ec32f8ea7e59af6679c55457f967fab4f5a68aaa8',
}


# Keep the score artwork and its inventory pinned to the reviewed #6 data.
DIRECT_REV = '4f9dca3d1de6eb123dedfd26c5730e659dc92564'
DIRECT_FILES = {
    'index.html': '553c351b9d8c7cfa4915b1901749f0da361d8ecc2dacb827ef4f696b4ea93e4d',
    'styles/language.css': '776e925ae7c5c81c4901772e2d391230d0b7688b780d9cdc99f6bd1688edac81',
    'src/app.mjs': 'df8d19ac04d93e784a43acb7e1761eb7590a7341941d776e2de754e630d02380',
    'src/ui/share.mjs': '7b6ab49f37ef204d06f44e7f390960c8e1e5ec35cd36041c75e15df3c0332ce1',
    'src/i18n/share.mjs': '41aa9eb7de441e60ff832095e209f2c1b35453a95fb2aa40c1fedbfff2258fc1',
}


TITLE_FILES = {
    'index.html': '4a7ec9a52c9dcb0aa3892712bd39446b370b95662dacb0fa21b4b532d0efe809',
    'src/app.mjs': '82aedd16ae50880495547b4a2e5899a7b5ccc7004e25c9ff72f7d9c61646d62f',
    'src/i18n/index.mjs': 'c285d93e93c54b772eaed05af35d6c3e85e94f14ec91b20cb147e1584bedfcf4',
    'src/ui/share.mjs': '2554a27baf691947a76111be1bab26aa05aeb28787cc18f1c97e5f5f87c27040',
    'assets/images/share.jpg': '790390fefd49296d989bfcd701778675ff39c0d5e676f7daa82c8f43de73b167',
}


# Model study 62: retain the title/score release and all other reviewed files.
MODEL_REV = 'd93053e7ae5c32c5e1e8c83a04becc3f34e86cbb'
MODEL_FILES = {
    'src/models/farmer.mjs': '614162ca3cb34335a133e8fae3fc30c25fbea00fae469d149d1372b0848d8ce2',
    'src/models/horse.mjs': 'baa0515f323084411ee61ed87af076aa13066f08794d5865dbc44adb3d733d1c',
    'src/render/lighting.mjs': '7828ee55036673dd38b8742140009f3f0b7f25058dca321dd968514125789817',
}


def title_manifest():
    parent, files = counter_manifest()
    if parent != 'fee2eb4d849471f1adfab87f5597307edff3b216' or not SHARE_FILES.keys() <= files.keys():
        raise ValueError('Unexpected base for the Running Farmer share update')
    if not LABEL_FILES.keys() <= files.keys():
        raise ValueError('Unexpected Running Farmer label paths')
    if not all(PATH.fullmatch(path) for path in scores.FILES):
        raise ValueError('Unexpected Running Farmer score path')
    if not DIRECT_FILES.keys() <= scores.FILES.keys():
        raise ValueError('Unexpected Running Farmer X composer paths')
    previous = {**files, **SHARE_FILES, **LABEL_FILES, **scores.FILES, **DIRECT_FILES}
    if not TITLE_FILES.keys() <= previous.keys():
        raise ValueError('Unexpected Running Farmer title paths')
    return scores.TITLE_REV, {**previous, **TITLE_FILES}


def model_manifest():
    parent, files = title_manifest()
    if parent != '0888f68b9b902dd2156d207e162ef0f04925078f' or not MODEL_FILES.keys() <= files.keys():
        raise ValueError('Unexpected base for the Running Farmer model update')
    return MODEL_REV, {**files, **MODEL_FILES}


CAMP_REV = '6b1aa502c90dc304bd7463438630c23945cdecb9'
CAMP_FILES = {
    'index.html': 'ddbc6b3f98df0674a2b098b394fc57d655ae0b8c1116f3994759e90c23e89177',
    'src/app.mjs': 'aca3bcb9e4dbe4df65d84aeff80fcf33756c0f5f491d008200ac47911fd22a45',
    'src/ui/share.mjs': '0f0784c936aeed904c0eb259565b8830ae88b64dad9c59421273173c1802c174',
    'styles/language.css': 'e92a9cbbec1e3a9de3cf9e1c7f5c70267a5cae677fcf5702ca7f4f811dc04764',
    'src/core/checkpoint.mjs': '605eba3dc43e918d0606b64f325f2d00e4f260d2b8519d390780178e5f8e07b0',
    'src/i18n/checkpoint.mjs': 'd3ec44fa73c26e55222cae7ae5472ca76b9b66f5b98cd5b7773075fa2234ea91',
}


def camp_manifest():
    parent, files = model_manifest()
    if (parent != MODEL_REV or not re.fullmatch('[a-f0-9]{40}', CAMP_REV)
            or CAMP_FILES.keys() - files.keys() != {'src/core/checkpoint.mjs', 'src/i18n/checkpoint.mjs'}
            or any(not PATH.fullmatch(key) or not re.fullmatch('[a-f0-9]{64}', value)
                   for key, value in CAMP_FILES.items())):
        raise ValueError('Unexpected Running Farmer checkpoint release')
    return CAMP_REV, {**files, **CAMP_FILES}


SOUND_REV = 'b2179ad23460d9e6284ebeca9e3b19ebc3eb37fb'
SOUND_FILES = {
    'index.html': 'de6cd2652cb4ec14f7462ecab8f915a259d7efc1d35b62c45c3dbbb62fe92e7c',
    'src/app.mjs': 'e38b009c647d2c8ad3e9b7d68479170b09aed1a2b904f55ad65876d6af25ebed',
    'src/audio/sound.mjs': '85375fc49c0f00c24bc637f8a55f8e3573cca546af24944fae93620b57b897e3',
    'src/audio/selection.mjs': 'f3af68bf8d81c0233b9b0cbde2f0dff7d422b6ea52208c59a5410084fa71be45',
    'assets/audio/advance.mp3': 'fe2c5edead508a3e16504599600c98bd219ce9e950a735e0b779efecbe3c660e',
    'assets/audio/clash.mp3': '68cea44ecdcb3634883d999958d4b7545b4b778bd0634287cc36a7a50943b116',
    'assets/audio/finish-b.mp3': 'c290c3d7323a01c5d5cd357a7c2d7db0b0cc663aff8ee3ddec40f43bbd5076cf',
    'assets/audio/honours.mp3': 'e2f0f7ba2670f7ad1e52493a8a9eeeba04e2a5cdebbd3a633bcd47f4ca2be8be',
    'assets/audio/rank0-b.mp3': 'f203b70500f43d10b15c242df3a7ad213945b621bac610e45b263fcaaaa7af4f',
    'assets/audio/rank1-b.mp3': 'ee14f5d6e0b576f3508bb0046bb1c1450091b7592e93aaf1eee17c3f98396611',
    'assets/audio/rank10-b.mp3': '9cf3af445f1ac2ff15398514b3e6360ee619b2dbe329fd6aa0036b4207f5676e',
    'assets/audio/rank11-b.mp3': '58f14b3be4c59eb453e8e160cd804be2b974859399fab318cefa44c68952dbc6',
    'assets/audio/rank12-b.mp3': '47163826dde9d83391cab4dfd95d86ac7cf2daaef04ada5eaa33016edb5c7427',
    'assets/audio/rank13-b.mp3': '6c609240c9c377e566731fccb22ec36b53e444132a7aeab406c1c93afa3c5fa3',
    'assets/audio/rank2-b.mp3': '57a7c749418e12bea78c1e1d06511f9918e22012137742c6f67c1d2e8779507a',
    'assets/audio/rank3-b.mp3': 'de5d05ea61eeae26f98040ebcd53e6845fad50d2825d02ca32857da45ddc268a',
    'assets/audio/rank4-b.mp3': 'dfca5e4d84d554c35bb1b4470134dec9e56520772a16ea7eb7799f301fa5b31e',
    'assets/audio/rank5-c.mp3': 'd288deea525d1fe17dac5098976510ad197f87ae0036e60947fbfb7da90e0aff',
    'assets/audio/rank6-b.mp3': 'b622faa5fe1a8311dd892e58a34b2f0ff4d6d017ce970b87da484491d61eb9ac',
    'assets/audio/rank7-b.mp3': '7e75d864b37915422aba7ac9ad898a059494098c1b277519ff0ec0cc8c66711c',
    'assets/audio/rank8-b.mp3': '2f07256e4ff691bdc62cb3a0e2de607d44e29c2368d95eefb40bbaf892e3b07a',
    'assets/audio/rank9-b.mp3': '5d05d274a8798a8fac991178709ed6f5cd0974995d74589d35f2079c1b9ddcfa',
    'assets/audio/triumph-b.mp3': 'b32218d8b8e1f82427f757ffad96c9e667ecf60d956ece4817d2df93f7478fe6',
}


def sound_manifest():
    parent, files = camp_manifest()
    if (parent != CAMP_REV or not re.fullmatch('[a-f0-9]{40}', SOUND_REV)
            or SOUND_FILES.keys() & files.keys() != {'index.html', 'src/app.mjs', 'src/audio/sound.mjs'}
            or any(not PATH.fullmatch(key) or not re.fullmatch('[a-f0-9]{64}', value)
                   for key, value in SOUND_FILES.items())):
        raise ValueError('Unexpected Running Farmer sound release')
    return SOUND_REV, {**files, **SOUND_FILES}


WARRIOR_REV = 'ec2904e4011454d199316f8a191809a953afc8d8'
WARRIOR_FILES = {
    'index.html': '2d6eb5475ee821e7d493e62e76a01c407da12c3c05038b72d076418fda28e5b8',
    'src/app.mjs': 'ecdcda5d8a6f6b7b380464e292508cad161923f276465b8e9f945b46d92325b7',
    'src/render/paint.mjs': 'a3129e0279b5dbb843e2b3c97b326c7b4b105f30bcaf7fcaf34473f9f8f2bfed',
    'src/models/warrior.mjs': 'dcb35d53c5795ddcd05433718faaa0fdf05ba38ca8fb5d654bf64b269d437ae8',
}


def warrior_manifest():
    parent, files = sound_manifest()
    models = {'index.html', 'src/app.mjs', 'src/render/paint.mjs', 'src/models/warrior.mjs'}
    if (parent != SOUND_REV or not re.fullmatch('[a-f0-9]{40}', WARRIOR_REV)
            or WARRIOR_FILES.keys() != models or not models <= files.keys()
            or any(not re.fullmatch('[a-f0-9]{64}', value) for value in WARRIOR_FILES.values())):
        raise ValueError('Unexpected Running Farmer warrior release')
    return WARRIOR_REV, {**files, **WARRIOR_FILES}


WALK_REV = '57142edb1f905935acada4c187d5a20d4f20faa4'
WALK_FILES = {
    'index.html': '89b5e0d3bdb54f85a967ed1a0e772ba68e2f41ad3c48b1985c2d1d447e449f91',
    'src/app.mjs': '2850b123981fad5ba4372e7040af24e03bacce17bb6813fc80a553e678a9f771',
    'src/render/lighting.mjs': '73c0588b29da84d081660254ab070f602c1a5bb77850f9506067cd9cc098456f',
    'src/render/paint.mjs': 'a5741cee58850c6cd1aff23faf4f1379e017380f2d41cac298315df6c576b685',
}


def walk_manifest():
    parent, files = warrior_manifest()
    walking = {'index.html', 'src/app.mjs', 'src/render/lighting.mjs', 'src/render/paint.mjs'}
    if (parent != WARRIOR_REV or not re.fullmatch('[a-f0-9]{40}', WALK_REV)
            or WALK_FILES.keys() != walking or not walking <= files.keys()
            or any(not re.fullmatch('[a-f0-9]{64}', value) for value in WALK_FILES.values())):
        raise ValueError('Unexpected Running Farmer walking release')
    return WALK_REV, {**files, **WALK_FILES}


STRIKE_REV = '234aa601e72720640cd0a1cf9d597144a38397cb'
STRIKE_FILES = {
    'index.html': 'c6a625d55390816ffefb7427887c8a91586e74c65970c75b80887a7c1c6daa7a',
    'src/app.mjs': 'd92fcd548481ff0ee16afccb13c540d86e26d90069b7ceddc2bc525372105b19',
    'src/audio/sound.mjs': '0d90e5efc3ef87af90e298b91245d297eb3601dc64d045da62bc4b1333c7876c',
    'src/core/checkpoint.mjs': '18bf80a74ec8f8dde3bc5b5647ba5e0ace51bdd4734dc3f8503f680598cebb35',
    'src/core/defeat.mjs': 'edac75b539fdd079a149bd6a7f09f965e826eae964ba09088f6af6ed5e87ec02',
    'src/core/front.mjs': '97131fc9657c1bce5f9a5d80cfe39720d12e00849e66d42be150d7c4878c8ab0',
    'src/core/sim.mjs': 'f71b86c5f7ce62436f083a8d1a592799632226a609080c0a5a4392cf2540774b',
    'src/render/paint.mjs': '94f947d2a65cb26e781bc6e341f0c03b79cafebf0d80974e3cc28f0f82eed1d9',
    'src/render/ranges.mjs': '7faa30510a2f87b5cb9a8e0fe67a492d2013d41b48b5334694a6b68c3b9013bb',
}


def strike_manifest():
    parent, files = walk_manifest()
    attack = {'index.html', 'src/app.mjs', 'src/audio/sound.mjs', 'src/core/checkpoint.mjs',
              'src/core/defeat.mjs', 'src/core/front.mjs', 'src/core/sim.mjs',
              'src/render/paint.mjs', 'src/render/ranges.mjs'}
    if (parent != WALK_REV or not re.fullmatch('[a-f0-9]{40}', STRIKE_REV)
            or STRIKE_FILES.keys() != attack or not attack <= files.keys()
            or any(not re.fullmatch('[a-f0-9]{64}', value) for value in STRIKE_FILES.values())):
        raise ValueError('Unexpected Running Farmer attack release')
    return STRIKE_REV, {**files, **STRIKE_FILES}


SORTIE_REV = 'c700906abde8c56ad44fc54a324f1bdab5a57e22'
SORTIE_FILES = {
    'index.html': 'c50a3c830217d079d367bdf303c42bd045e4dab1230e0fb840ffbe2fefaa508c',
    'src/app.mjs': 'fe6c891f72d3bd8d0f95676f898589c08a87907c913fa4bd586a420e7142d047',
    'src/core/checkpoint.mjs': '39004ec8b6732740cdfbada72f840813326b38c82e936010e13796e5a9b6d799',
    'src/core/defeat.mjs': '0bc01c6ca74913fe6a66a159b47a62c1ab6693a1a37020b3b932c738463c0f57',
    'src/core/entry.mjs': '198e8b41fd0dfa4ba595988a7b59b969976b1d48d1a206d57b7c07963d149c9f',
    'src/core/frames.mjs': 'fe796a2644bdbc59afda76a49e4253b208835f4e1e95e0e7c7fd4806cf783892',
    'src/core/sim.mjs': '07a6afa8ba61139e766481db8e4416aafd2dec46313b6a3bfcebdc24c0d12ade',
    'src/core/sortie.mjs': 'a7d4e187efa9265bef9b55da6125482109602de7ac9c1432d2b25611ec5a2ded',
    'src/i18n/sortie.mjs': '1f6cbd693e126a28d64299f07a138a4c439e012d18aa868832d48c3c2818dfb1',
    'src/render/barrage.mjs': '1796ed0bb668aeed6a01108e2201d35449f0c441666eb0272e3360e91219b78c',
    'src/render/culling.mjs': 'e4fd7eadac25ef902f1640e2a6a66d6431978441a2c91b667c245a8c0c338082',
    'src/render/land.mjs': '09641519dbee686b2c738113d830a0912878e980d10db51fda1070ba5c34b628',
    'src/render/opening.mjs': '013daf11541c2d5d89f26810394f58f4a7d136275c932f55305fd48828a99076',
    'src/render/paint.mjs': 'db775c0bad8a9677f9a744288e57131864076ceda332094b48281e93389d35d3',
    'src/render/ranges.mjs': '3f6d9f6eec28ccf660cf0c6393707a87fe2efdc49aa1676f65af662208a17ba1',
    'styles/language.css': '8fa51208cfbce4b558cb0d54e23a9bb409fe2d299d7e02e6d44d553a5aa9489b',
}
SORTIE_MODULES = {'src/app.mjs', 'styles/language.css',
                  'src/core/checkpoint.mjs', 'src/core/defeat.mjs', 'src/core/entry.mjs',
                  'src/core/frames.mjs', 'src/core/sim.mjs', 'src/render/barrage.mjs',
                  'src/render/culling.mjs', 'src/render/land.mjs', 'src/render/opening.mjs',
                  'src/render/paint.mjs', 'src/render/ranges.mjs'}


def sortie_manifest():
    parent, files = strike_manifest()
    added = {'src/core/sortie.mjs', 'src/i18n/sortie.mjs'}
    if (parent != STRIKE_REV or not re.fullmatch('[a-f0-9]{40}', SORTIE_REV)
            or SORTIE_FILES.keys() != SORTIE_MODULES | added | {'index.html'}
            or SORTIE_FILES.keys() - files.keys() != added
            or any(not PATH.fullmatch(key) or not re.fullmatch('[a-f0-9]{64}', value)
                   for key, value in SORTIE_FILES.items())):
        raise ValueError('Unexpected Running Farmer sortie release')
    return SORTIE_REV, {**files, **SORTIE_FILES}


# Result banners use one optional module. Keep the title artwork, score pages and shared start counter pinned.
MUSTER_REV = '1605c2e37d1d8049080a7420afc24c2909d2ac42'
MUSTER_FILES = {
    'index.html': 'a22ffbf75940b9ae04e800d07989b1c921c6308a6fc341e8ec0544fb5aed0702',
    'src/app.mjs': '24ce08cecd0d2859653f98165387702c02de7ed8ac76bf85a0ada07a6c546ed7',
    'src/audio/sound.mjs': 'a1324de97b5df11ef5c11aea100a8ed4643d3fea813128fcaf6e34f255f72823',
    'src/core/checkpoint.mjs': 'aa7791768c59e7f9a32e639213baefa84eb9e8b8f6214c024d7ffaf80734ff76',
    'src/core/defeat.mjs': 'f2e5b8c919d80fb219c20e1ad982196e2b394f090567766717309fdbe193051d',
    'src/core/entry.mjs': 'c979d839c3c8d4484b12940dc27d787180caba291f334a441c2417703f6460fa',
    'src/core/frames.mjs': '5a087e463fd4e0e9aacc80d7dbc84861a9baf46d9978297a38b2f7a24583f41b',
    'src/core/sim.mjs': '41969f00abd4a41b6fc2d4d95dfe1337ac2f0b2d7baab470c4f207f560ba2f73',
    'src/i18n/sortie.mjs': 'e7bba9a51c4f43196daee4b4798be43a9229a574662e1a359697223cfa571ec5',
    'src/models/warrior.mjs': '9106ff921088e667b371ca7c6879a49854ce6c996d539dfcd1361b4c7c8ff5d9',
    'src/render/barrage.mjs': '25a36ceb7ca382c09d0d1125d21ebba46187b7ee133fb65a624a09993f35fd9d',
    'src/render/culling.mjs': '3f9b354078e6c950c01f0ea1dc4d92cf8cbd47acee0d5dd0a0120a7330acef2a',
    'src/render/land.mjs': '7c2e5603acbf11e3dac2edc229ba82c4b7c743d2e19ecf8f667bf5ce3c5a8f40',
    'src/render/lighting.mjs': 'e1ddbb02fa43efb3274ef314fd25e4b3b7695b53088e917140f76e79a34caaf4',
    'src/render/opening.mjs': 'b594e0a01fc40cd548b7f04e70def5bfa552b50ee7a8c8c91acc1b5fbe0d6764',
    'src/render/paint.mjs': '1f7d7ad99f8e689a7b4603627513f269141d9ff01c05cbe66dd4c18df5bcd409',
    'src/render/ranges.mjs': '21ea1a2e42e435ce0afdfbe4c78f5ddd337322aa11cbd130547c65e1082ea0e6',
    'src/ui/ending.mjs': 'f657debe1d80a42809c428e3bb734b6a03349f8fde8fb71dff59a28a4173511e',
    'src/ui/result-footer.mjs': '2ad1020cab21f5e7117ba4ab5382a91ab5e2ae2758d0d54497a21e97ee62626e',
    'src/ui/share.mjs': 'fa5b60206409c74441684512213f3fa22240870ce4ff5844ff0121534a45317d',
    'styles/language.css': 'c3b6f51f38a95cc0662042cef1c2010116bd9b99e299a00d2e2dc368df4ad507',
    'styles/style.css': 'ef042d774a188ab9c90a6c65b1db584763c7c515814ac614dab6b9d41d5eda03',
}
# Every versioned URL referenced by this page, including unchanged imports.
MUSTER_MODULES = {
    'src/app.mjs', 'src/audio/sound.mjs', 'src/core/checkpoint.mjs', 'src/core/defeat.mjs',
    'src/core/entry.mjs', 'src/core/frames.mjs', 'src/core/sim.mjs', 'src/i18n/sortie.mjs',
    'src/models/warrior.mjs', 'src/render/barrage.mjs', 'src/render/culling.mjs',
    'src/render/land.mjs', 'src/render/lighting.mjs', 'src/render/opening.mjs',
    'src/render/paint.mjs', 'src/render/ranges.mjs', 'src/ui/ending.mjs',
    'src/ui/result-footer.mjs', 'src/ui/share.mjs', 'styles/language.css', 'styles/style.css',
}
MUSTER_VERSIONS = {
    **dict.fromkeys(MUSTER_MODULES, 'field3'),
    'src/app.mjs': 'record1',
    'src/ui/result-footer.mjs': 'record1',
    'src/ui/share.mjs': 'field5',
    'styles/language.css': 'field5',
    'styles/style.css': 'record1',
    'src/core/frames.mjs': 'field6',
    'src/i18n/sortie.mjs': 'field4',
    'src/models/warrior.mjs': 'field6',
    'src/render/barrage.mjs': 'field6',
    'src/render/culling.mjs': 'field6',
    'src/render/land.mjs': 'field6',
    'src/render/lighting.mjs': 'field4',
    'src/render/opening.mjs': 'field6',
    'src/render/paint.mjs': 'field6',
    IMAGE: 'title1',
    'src/i18n/share.mjs': 'direct1',
}


def manifest():
    parent, files = sortie_manifest()
    expected = MUSTER_MODULES | {'index.html'}
    if (parent != SORTIE_REV or not re.fullmatch('[a-f0-9]{40}', MUSTER_REV)
            or MUSTER_FILES.keys() != expected or expected - files.keys() != {'src/ui/result-footer.mjs'}
            or not MUSTER_VERSIONS.keys() <= (files.keys() | expected)
            or any(not re.fullmatch('[a-zA-Z0-9_]+', value) for value in MUSTER_VERSIONS.values())
            or any(not PATH.fullmatch(key) or not re.fullmatch('[a-f0-9]{64}', value)
                   for key, value in MUSTER_FILES.items())):
        raise ValueError('Unexpected Running Farmer muster release')
    return MUSTER_REV, {**files, **MUSTER_FILES}


def download(url):
    return subprocess.check_output([
        'curl', '-q', '--proto', '=https', '-fsS', '--retry', '2',
        '--max-filesize', '4000000', '--max-time', '35', url
    ], timeout=115)


def install(root, fetch=download):
    revision, files = manifest()
    base = f'https://raw.githubusercontent.com/chameleonjp-lab/{PREFIX}{revision}/'
    directory = root / DIRECTORY
    prior = directory.read_bytes()
    if digest(prior) != COUNT_ONLY_SERVED or prior.count(SLOT) != 1:
        raise ValueError('Unexpected Lab before thumbnail registration')
    updated = prior.replace(SLOT, SLOT + ROW, 1)
    if digest(updated) != SERVED:
        raise ValueError('Unexpected Lab after thumbnail registration')

    def load(key):
        data = fetch(base + key)
        if digest(data) != files[key]:
            raise ValueError('Unexpected Running Farmer file: ' + key)
        return data

    # Verify the complete set before creating any paths in the upload.
    with ThreadPoolExecutor(6) as pool:
        data = dict(zip(files, pool.map(load, files)))
    preview = IMAGE + ('?v=title1' if revision in (scores.TITLE_REV, MODEL_REV, CAMP_REV, SOUND_REV, WARRIOR_REV, WALK_REV, STRIKE_REV, SORTIE_REV, MUSTER_REV) else '')
    if any(s.encode() not in data['index.html'] for s in (
            f'rel="canonical" href="{SITE}"', f'property="og:image" content="{SITE}{preview}"',
            f'name="twitter:image" content="{SITE}{preview}"')):
        raise ValueError('Incorrect Running Farmer sharing URL')
    game = root / PREFIX
    game.mkdir()
    for key, content in data.items():
        output = game / key
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_bytes(content)
    directory.write_bytes(updated)
    print('Staged Running Farmer', revision, len(files), 'files')


def check_additions(outside):
    """Verify both additions independently, then compare the original site inventory."""
    _, files = manifest()
    actual = {key[len(PREFIX):]: outside.pop(key) for key in list(outside) if key.startswith(PREFIX)}
    if actual != files or outside.get(DIRECTORY) != SERVED:
        raise ValueError('Unexpected Running Farmer upload or Lab thumbnail registration')
    outside[DIRECTORY] = COUNT_ONLY_SERVED


def public_file(url):
    """No cookies, redirects, player interaction or requests to third-party hosts."""
    output = subprocess.check_output([
        'curl', '-q', '--proto', '=https', '-fsS', '--max-filesize', '4000000',
        '--max-time', '12', '-w', '\n%{http_code} %{content_type}', url
    ], timeout=15)
    body, status = output.rsplit(b'\n', 1)
    code, _, mime = status.partition(b' ')
    if code != b'200':
        raise ValueError('Unexpected HTTP response for ' + url)
    return body, mime.split(b';', 1)[0].strip().lower()


def check_live(fetch=public_file, *, listed=False, story=False):
    import kubitori_card
    import amayadori_lab
    revision, files = manifest()
    types = {'.mjs': {b'application/javascript', b'text/javascript'},
             '.mp3': {b'audio/mpeg', b'audio/mp3', b'application/octet-stream'},
             '.css': {b'text/css'}, '.html': {b'text/html'}, '.jpg': {b'image/jpeg'}}
    checks = [(SITE, 'index.html', files['index.html']),
              ('https://chameleonjp.com/chameleonjp_lab/', DIRECTORY, amayadori_lab.pair()[1] if story else (kubitori_card.LISTED if listed else SERVED))]
    if story:
        import kubitori_counts as counts
        checks[1] = (checks[1][0], DIRECTORY, kubitori_card.TITLED)
        types['.js'] = types['.mjs']
        checks.append(('https://chameleonjp.com/' + counts.SENDER + '?v=kubitori1', counts.SENDER, counts.BATCHED))
    checks += [(SITE + key, key, expected) for key, expected in files.items()]

    # Check the actual cache keys referenced by the page and its module graph.
    if revision in (scores.TITLE_REV, MODEL_REV, CAMP_REV, SOUND_REV, WARRIOR_REV, WALK_REV, STRIKE_REV, SORTIE_REV, MUSTER_REV):
        versions = {'styles/language.css': 'direct1', 'src/i18n/share.mjs': 'direct1',
                    'src/app.mjs': 'title1', 'src/ui/share.mjs': 'title1', IMAGE: 'title1'}
        if revision in (CAMP_REV, SOUND_REV, WARRIOR_REV, WALK_REV, STRIKE_REV, SORTIE_REV):
            versions.update(dict.fromkeys(('styles/language.css', 'src/app.mjs', 'src/ui/share.mjs'), 'camp1'))
        if revision in (SOUND_REV, WARRIOR_REV, WALK_REV, STRIKE_REV, SORTIE_REV):
            versions.update({'src/app.mjs': 'se1', 'src/audio/sound.mjs': 'se1'})
        if revision in (WARRIOR_REV, WALK_REV, STRIKE_REV, SORTIE_REV):
            versions.update(dict.fromkeys(('src/app.mjs', 'src/render/paint.mjs', 'src/models/warrior.mjs'), 'v142a'))
        if revision in (WALK_REV, STRIKE_REV, SORTIE_REV):
            versions.update(dict.fromkeys(('src/app.mjs', 'src/render/paint.mjs', 'src/render/lighting.mjs'), 'walk1'))
        if revision in (STRIKE_REV, SORTIE_REV):
            versions.update(dict.fromkeys(('src/app.mjs', 'src/audio/sound.mjs', 'src/core/checkpoint.mjs',
                                           'src/core/defeat.mjs', 'src/core/sim.mjs', 'src/render/paint.mjs',
                                           'src/render/ranges.mjs'), 'strike1'))
        if revision == SORTIE_REV:
            versions.update(dict.fromkeys(SORTIE_MODULES, 'sortie1'))
        elif revision == MUSTER_REV:
            versions = MUSTER_VERSIONS
        checks += [(SITE + key + '?v=' + version, key, files[key]) for key, version in versions.items()]
        checks.extend(scores.public_checks())

    def match(item):
        url, key, expected = item
        data, mime = fetch(url)
        if story and key in (counts.SENDER, DIRECTORY) and fetch is public_file:
            from canonical import PINS
            expected = PINS['published'][key]
        elif story and key == counts.SENDER:
            from usagi_lab import original
            data = original(key, data)
        elif story and key == DIRECTORY:
            from counts_browser_origin import restore_title_version
            data = restore_title_version(data)
        required = types.get(Path(key).suffix)
        if digest(data) != expected or (required and mime not in required):
            raise ValueError('Public content or type mismatch for ' + url)
        return data if key == DIRECTORY else None

    with ThreadPoolExecutor(5) as pool:
        verified = list(pool.map(match, checks))
    if story and fetch is public_file:
        page = verified[1]
        counts.probe_public_count(page)
        counts.probe_public_count(page, 'usagi_no_hoshihiroi')
        counts.probe_public_count(page, 'irregular')
        counts.probe_public_count(page, 'santa_-flyingdisc')
        counts.probe_public_count(page, 'korenanda')
        counts.probe_public_count(page, '100m_hashigo')
        counts.probe_public_count(page, 'sruatnec')
        counts.probe_public_count(page, 'bonnoumekkyaku_joyanokane')
    if revision in (scores.TITLE_REV, MODEL_REV, CAMP_REV, SOUND_REV, WARRIOR_REV, WALK_REV, STRIKE_REV, SORTIE_REV, MUSTER_REV):
        print('Verified Running Farmer title, #首獲り百姓, ?v=title1 and score HTML/JPEG pairs for',
              ', '.join(scores.SAMPLES))
    if listed:
        guide, mime = fetch('https://chameleonjp.com/chameleonjp_lab/games.html')
        if mime != b'text/html':
            raise ValueError('Expected a public HTML guide')
        kubitori_card.original_guide(amayadori_lab.unlisted_guide(guide) if story else guide)
        print('Verified public Running Farmer card in Lab directory and games.html')
        if story:
            print('Verified public Running Farmer live detail count and browser batch sender')
    print('Verified public Running Farmer', SITE, revision, len(files),
          'files, root, module types, share image and Lab directory')


def verify_live(*, story=False):
    import time
    for delay in (0, 6, 15, 30):
        time.sleep(delay)
        try:
            return check_live(listed=True, story=story)
        except (ValueError, OSError, subprocess.SubprocessError) as exc:
            print('Waiting for Running Farmer on Pages:', exc, flush=True)
    raise ValueError('Public Running Farmer release does not match the approved build')
