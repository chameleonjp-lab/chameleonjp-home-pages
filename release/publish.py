"""Only fetch reviewed public files. Fail closed on changes."""
from render import *
import input_pages
from lab_update import PINS, GUIDE, guide_bytes
from concurrent.futures import ThreadPoolExecutor
import subprocess, tempfile, sys

# The Pages source has moved on. Keep this game's approved build intact
# until its assets, gameplay and existing records are reviewed together.
PORCH_REVISION = 'a79a73f0cd2d016e256f96c06d1f45e2f105edd2'
LAB_REVISION = PINS['revision']
# Lab #301: only the checked date and its two cache-key references.
LAB_DATE_REVISION = '70892de0215291768522ca1c90a64775a88c925c'
LAB_DATE_FILES = {LAB+'/index.html', LAB+'/lab-catalog.js'}
RECORDS_REVISION = '185a72573d3747531e51f900d11c8f0f300a8701'
LAB_RANKING_URL = ('https://raw.githubusercontent.com/chameleonjp-lab/chameleonjp_lab/'
                   '185a72573d3747531e51f900d11c8f0f300a8701/ranking.html')
LAB_RANKING_RAW_SHA256 = 'ea0f958dbc975b17dc409fb99ff6bf1f56b9722b1cd3cdf0311d29837415fd77'

# Preserve the two license notices from Galaxy Shark's reviewed revision.
GALAXY_LICENSE_REVISION = '09ff327cc2f9e871124a427febd89ca682ac76f6'
GALAXY_LICENSE_FILES = {
 'galaxy_shark/vendor/fonts.LICENSE',
 'galaxy_shark/vendor/three.LICENSE',
}

# Hanabin #85: pin only its reviewed HTML and gameplay controller together.
HANABIN_REVISION = '2d11d2fee5b9318f3c60c0237db36aa54ab7c744'
HANABIN_TEMPLATE = 'b9fdf32d3bbbd3a36c99658b0321b540810a6a5b1e18284ea8e037bb1cbfdf71'
HANABIN_CONTROLLER = 'd638a4c30a18eeea9af2d799758af51f5b7fc1b42da243b97f7a8d5a5fd851e2'
HANABIN_FILES = {'hanabin/index.html', 'hanabin/src/game/controller.js'}

# These two generated assets have been replaced upstream. Keep only the
# reviewed bytes already served on this domain. Each tuple lists which URL
# occurrences render() changed, leaving pre-existing custom URLs untouched.
PREVIOUS_GAME = {
 'takkeu/index.html': ('takkeu/play.html', (0,1,2,3,4)),
 'takkeu/assets/index-_2-DcTWr.js': ('takkeu/assets/index-_2-DcTWr.js', (0,3)),
}
# Use only the reviewed result and board files while the game's
# original Pages deployment catches up. The manifest also pins every byte.
# Liquid #52 runtime is a separate three-file pin; other Liquid assets keep their prior revision.
LIQUID_BOARD_REVISION = '1165e63254a48db28966108f7b6a798b7f5260bd'
LIQUID_BOARD_FILES = {
 'liquid_reversi/src/render/board.js',
 'liquid_reversi/src/render/flat-board.js',
 'liquid_reversi/src/ui/hud.js',
}
LIQUID_REVISION = 'cb3a22a9fefa142b99794cf0610cc52229c27965'
LIQUID_PLACEMENT = {
 'liquid_reversi/index.html', 'liquid_reversi/assets/result-sponsor.html',
 'liquid_reversi/src/render/flat-board.js',
 'liquid_reversi/src/ui/result-sponsor.js', 'liquid_reversi/styles/results-layout.css',
}

# Recovery inputs were verified against the last successful public artifact.
# Keep both the delivered-byte hash here and the existing pre-render hash in the main manifest.
RECOVERY = json.loads((HERE/'recovery-baseline.json').read_text())['files']

def recover_published(key,raw):
 entry=RECOVERY[key]
 if hashlib.sha256(raw).hexdigest()!=entry['digest']:
  return None
 if 'candidate' not in entry:
  return raw
 slug=key.split('/')[0]
 history=('<script>history.replaceState(history.state,"","/'+slug+'/"+location.search+location.hash)</script>').encode()
 if entry['candidate']!=key:
  if raw.count(history)!=1:
   return None
  raw=raw.replace(history,b'',1)
 parts=raw.split((SITE+'/').encode())
 if len(parts)!=entry['site_occurrences']+1:
  return None
 keep=set(entry['keep'])
 decoded=parts[0]+b''.join(((SITE if i in keep else OLD)+'/').encode()+tail for i,tail in enumerate(parts[1:]))
 if decoded.replace((OLD+'/').encode(),(SITE+'/').encode())!=raw:
  return None
 return decoded

def before_render(key,raw):
 if key.endswith('/index.html'):
  slug=key.split('/')[0]
  history='<script>history.replaceState(history.state,"","/'+slug+'/"+location.search+location.hash)</script>'
  raw=raw.replace(history.encode(),b'',1)
 parts=raw.split((SITE+'/').encode())
 restored=PREVIOUS_GAME[key][1]
 return parts[0]+b''.join(((OLD if i in restored else SITE)+'/').encode()+tail for i,tail in enumerate(parts[1:]))

def previous_bundle(key):
 # These Vite assets disappeared from their source Pages sites. Only the
 # old manifest's keys are requested. The deployed play page has no JSON-LD
 # inserted by direct_game(), so its original template is recoverable.
 if not re.fullmatch(r'(?:sabasaba|inubo)/(?:index\.html|assets/[A-Za-z0-9_-]+(?:\.[A-Za-z0-9_-]+)*\.js)',key):
  return None
 path=key.replace('/index.html','/play.html')
 return SITE+'/'+path

# Pre-migration source templates sometimes include both domains. Retain
# these original canonical positions, checked against the pinned input hashes.
CANONICAL_POSITIONS = {
 'chameleol/v/0.1.0-12d470b4fd/src/ui/ranking.js': (2, (0,)),
 'chameleol/v/0.1.0-12d470b4fd/src/ui/time-attack-result.js': (2, (0,)),
 'chameleol/v/0.1.0-12d470b4fd/src/ui/share.js': (2, (0,)),
 'goriragouu/src/play-start-handoff.js': (2, (0,)),
 'ikagetto/src/ranking/share.js': (3, (1,)),
 'iroate/js/lab-start-capture.js': (2, (0,)),
 'johba/index.html': (13, (9,)),
 'koroshine/index.html': (13, (9,)),
 'kanijan/index.html': (14, (10,)),
 'kuma_no_fpsagashi/index.html': (12, (7, 9)),
 'matigaimikke/common.js': (3, (0,)),
 'matigaimikke/index.html': (10, (7,)),
 'meoshi_wo_seisu/index.html': (16, (9, 12)),
 'mojisu_mahou/js/lab.js': (4, (1, 3)),
 'paripari/src/js/play-start-handoff.js': (2, (0,)),
 'saisupi/js/saisupi-config.js': (4, (1,)),
 'sandoicchi/index.html': (15, (9, 11)),
 'shiwakezaru/play-start-handoff.js': (2, (0,)),
 'songen_wo_kakeyouka2/index.html': (19, (13, 15, 17)),
 'tomatooku/src/main.js': (3, (1,)),
 'toremeshi/play-start-handoff.mjs': (2, (0,)),
 'uchikaeru/index.html': (13, (8,)),
}


def restore_bundle(key,raw,expected):
 # The only rendering operations for these bundles are the history script
 # and domain rewrite. Keep existing custom-domain links when no rewrite
 # was needed. The original manifest and final catalog are both mandatory.
 if key.endswith('/index.html'):
  slug=key.split('/')[0]
  history=('<script>history.replaceState(history.state,"","/'+slug+'/"+location.search+location.hash)</script>').encode()
  if raw.count(history)!=1:return None
  raw=raw.replace(history,b'',1)
 if hashlib.sha256(raw).hexdigest()==expected:return raw
 source=raw.replace((SITE+'/').encode(),(OLD+'/').encode())
 # Keep the canonical branches in the reviewed dual-origin builds.
 # Inubo uses its Pages base URL for both share links and keeps the first
 # ranking arm (#58). Sabasaba keeps the first arm of its Lab selector (#78).
 keep={'inubo/assets/legacy-main-2wGLD250.js':(1,),
       'sabasaba/assets/index-DSc7leux.js':(2,)}
 if key in keep:
  parts=raw.split((SITE+'/').encode())
  if len(parts)!=5:return None
  source=parts[0]+b''.join(((SITE if i in keep[key] else OLD)+'/').encode()+tail
                           for i,tail in enumerate(parts[1:]))
 elif key in CANONICAL_POSITIONS:
  size, positions=CANONICAL_POSITIONS[key]
  parts=raw.split((SITE+'/').encode())
  if len(parts)!=size+1:return None
  source=parts[0]+b''.join(((SITE if i in positions else OLD)+'/').encode()+tail
                           for i,tail in enumerate(parts[1:]))
 elif key.startswith(('elevator_jump/assets/index-', 'haken_no_santaclaus/assets/index-',
                      'kakomare/assets/index-', 'tsunawataru/assets/index-')):
  # The canonical arm of the origin selector precedes the fallback.
  parts=raw.split((SITE+'/').encode())
  source=parts[0]+b''.join(((SITE if re.search(rb"""[?]\s*['"`]$""",prefix) else OLD)+'/').encode()+tail
                           for prefix,tail in zip(parts,parts[1:]))
 if (source.replace((OLD+'/').encode(),(SITE+'/').encode())==raw and
     hashlib.sha256(source).hexdigest()==expected):
  return source
 return None

def readlist():
 manifest={}
 for part in sorted(HERE.glob('files-*.json')):
  batch=json.loads(part.read_text())
  assert not manifest.keys() & batch.keys()
  manifest.update(batch)
 for key,value in manifest.items():
  assert re.fullmatch('[a-zA-Z0-9._@/-]+',key) and '..' not in key and not key.startswith('/')
  assert key.split('/')[0] in names|support|{LAB,'Medjedshin_ha_mamotteru','entry.css','entry.js'}
  assert re.fullmatch('[0-9a-f]{64}',value)
  if key.startswith(LAB+'/'):
   assert key not in (LAB+'/public-stats.json',LAB+'/ranking-index.json')
   assert not key.startswith((LAB+'/boards/',LAB+'/special/'))
 if manifest.get('hanabin/src/game/controller.js')!=HANABIN_CONTROLLER:
  raise ValueError('Review the Hanabin controller and revision together')
 return manifest
def canonical_url(key):
 # The normal game page includes an extra JSON-LD block. The compatibility
 # document retains the approved game template and one history script.
 slug=key.split('/',1)[0]
 if slug in names and key==slug+'/index.html':
  return SITE+'/'+slug+'/play.html'
 return SITE+'/'+key


def canonical_source(key,raw,expected):
 # Preserve the input manifest, including its pre-migration URL spelling.
 # The previous hostname is a string in verified source files only.
 if hashlib.sha256(raw).hexdigest()==expected:
  return raw
 slug=key.split('/',1)[0]
 if slug in names:
  return restore_bundle(key,raw,expected)
 if slug in support:
  return raw.replace((SITE+'/').encode(),(OLD+'/').encode())
 return raw


def fetch(key,root,expected):
 out=root/key
 out.parent.mkdir(parents=True,exist_ok=True)
 canonical=canonical_url(key)
 urls=[canonical]
 # These two inputs changed upstream. Use the same pinned Git sources as
 # the rest of their releases, retaining the original manifest checksums.
 if key == GUIDE:
  urls=[SITE+'/'+key]
 elif key in PINS['files'] and key != LAB+'/release.json':
  revision=LAB_DATE_REVISION if key in LAB_DATE_FILES else LAB_REVISION
  urls=['https://raw.githubusercontent.com/chameleonjp-lab/chameleonjp_lab/'+revision+'/'+key.split('/',1)[1]]
 elif key=='liquid_reversi/src/game/play-count.js':
  urls=['https://raw.githubusercontent.com/chameleonjp-lab/liquid_reversi/1165e63254a48db28966108f7b6a798b7f5260bd/src/game/play-count.js']
 elif key in {LAB+'/play-start-batch.mjs',LAB+'/play-start-retain.js',LAB+'/chameleol-hof.js',
              LAB+'/chameleol-ranking.js',LAB+'/ranking-files.mjs',LAB+'/sitemap.xml',LAB+'/terms.html',LAB+'/inubo-ranking.html'}:
  urls=['https://raw.githubusercontent.com/chameleonjp-lab/chameleonjp_lab/'+LAB_REVISION+'/'+key.split('/',1)[1]]
 elif key=='aruku_kyou/index.html':
  urls=['https://raw.githubusercontent.com/chameleonjp-lab/aruku_kyou/c360030603e7ddaac4abfe8c067c6a764a4f8abc/index.html']
 elif key in LIQUID_BOARD_FILES:
  urls=['https://raw.githubusercontent.com/chameleonjp-lab/liquid_reversi/'+LIQUID_BOARD_REVISION+'/'+key.split('/',1)[1]]
 elif key in GALAXY_LICENSE_FILES:
  urls=['https://raw.githubusercontent.com/chameleonjp-lab/galaxy_shark/'+GALAXY_LICENSE_REVISION+'/'+key.split('/',1)[1]]
 elif key in input_pages.SOURCES:
  urls=[input_pages.SOURCES[key]]
 elif key in HANABIN_FILES:
  urls=['https://raw.githubusercontent.com/chameleonjp-lab/hanabin/'+HANABIN_REVISION+'/'+key.split('/',1)[1]]
 elif key.startswith('porch_pirate/'):
  path=key.split('/',1)[1]
  # The old Pages entry redirects. Use only the reviewed source or matching
  # bytes already on the canonical site, never the legacy game URL.
  urls=['https://raw.githubusercontent.com/chameleonjp-lab/porch_pirate/'+PORCH_REVISION+'/'+path,
        SITE+'/'+key]
 elif key=='toremeshi/index.html':
  # Only the reviewed game HTML changes; do not depend on the legacy URL.
  urls=['https://raw.githubusercontent.com/chameleonjp-lab/toremeshi/b70650f065a6a211d2350e18420f20fb6e640791/index.html']
 elif key==LAB+'/records/records.mjs':
  urls.insert(0,'https://raw.githubusercontent.com/chameleonjp-lab/chameleonjp_lab/'+RECORDS_REVISION+'/scripts/domain-transfer/records.mjs')
 elif key==LAB+'/release.json':
  # Generated by Lab Pages at build time. Reproduce only the approved bytes.
  metadata=(json.dumps({'commit':LAB_REVISION},separators=(',',':'))+'\n').encode()
  if hashlib.sha256(metadata).hexdigest()==expected:
   out.write_bytes(metadata)
   return True
 previous=None
 if key in PREVIOUS_GAME:
  previous=SITE+'/'+PREVIOUS_GAME[key][0]
  urls.insert(0,previous)
 if key in LIQUID_PLACEMENT and key not in LIQUID_BOARD_FILES:
  path=key.split('/',1)[1]
  urls.insert(0,'https://raw.githubusercontent.com/chameleonjp-lab/liquid_reversi/'+LIQUID_REVISION+'/'+path)
 recovery_url=None
 # The two reviewed Hanabin files cannot fall back to an older public revision.
 if key in RECOVERY and key not in (HANABIN_FILES | LIQUID_BOARD_FILES | GALAXY_LICENSE_FILES):
  candidate=RECOVERY[key].get('candidate',key)
  expected_candidate=key[:-len('index.html')]+'play.html' if key.endswith('/index.html') else key
  if candidate not in (key,expected_candidate):
   raise ValueError('Unexpected recovery path: '+key)
  recovery_url=SITE+'/'+candidate
  urls.append(recovery_url)
 # Keep independent Head Spinner releases reproducible when upstream games
 # advance. These additional sources still have to match the reviewed digest.
 if key in ('mojisu_mahou/js/app.js', 'mojisu_mahou/sw.js'):
  urls.append('https://raw.githubusercontent.com/chameleonjp-lab/mojisu_mahou/8e7a9dd77affca8a98190a4558f3cee1bffb2de0/'+key.split('/',1)[1])
 elif key == 'rotation_reversi/assets/js/game.js':
  urls.append('https://raw.githubusercontent.com/chameleonjp-lab/rotation_reversi/760ac0ccd8c8133180b63e841dac0b485fc183b8/assets/js/game.js')
 elif (key == 'liquid_reversi/src/ui/hud.js' and
       expected == '0f9827fb0dc9ab6d8cc635949b0d84d5464d13a2508fa70a6aab88f667e3010d'):
  urls.append('https://raw.githubusercontent.com/chameleonjp-lab/liquid_reversi/'+LIQUID_REVISION+'/src/ui/hud.js')
 if key == LAB+'/ranking.html':
  # The pinned source still has to reproduce both reviewed digests.
  urls.append(LAB_RANKING_URL)
 bundle=previous_bundle(key)
 if bundle:urls.append(bundle)
 for url in dict.fromkeys(urls):
  if not url.startswith((SITE+'/', 'https://raw.githubusercontent.com/chameleonjp-lab/')):
   raise ValueError('Unapproved release origin for '+key)
  r=subprocess.run(['curl','-q','--proto','=https','-fsS','--retry','2','--retry-delay','2','--max-time','45','--max-filesize','30000000','-o',str(out),'-w','%{http_code}',url],capture_output=True)
  if r.returncode or r.stdout!=b'200':continue
  raw=out.read_bytes()
  data=guide_bytes(raw) if key==GUIDE else raw
  if key==LAB+'/inubo-ranking.html':
   data=raw.replace(b'</head>',b'<meta name="lab-public-statistics" content="1">\n</head>',1)
  if key==LAB+'/ranking.html' and url==LAB_RANKING_URL:
   # Reproduce exactly the public statistics build, then check the manifest below.
   meta=b'<meta name="lab-public-statistics" content="1">\n'
   if (hashlib.sha256(raw).hexdigest()!=LAB_RANKING_RAW_SHA256 or
       raw.count(b'</head>')!=1 or b'<meta name="lab-public-statistics"' in raw):
    continue
   data=raw.replace(b'</head>',meta+b'</head>',1)
  if key=='hanabin/index.html':
   # Verify the exact unstamped template before insertion. The manifest then
   # checks the stamped bytes, before render() rewrites links and adds JSON-LD.
   prefix=b'<!doctype html>\n<html lang="ja">\n  <head>\n    <meta charset="utf-8" />\n'
   if hashlib.sha256(raw).hexdigest()!=HANABIN_TEMPLATE or not raw.startswith(prefix):continue
   stamp=f'    <meta name="release-revision" content="{HANABIN_REVISION}" />\n'.encode()
   data=prefix+stamp+raw[len(prefix):]
  if bundle and url==bundle:
   data=restore_bundle(key,raw,expected)
   if data is None:
    print('Published bundle did not match the original manifest:',key,flush=True)
    continue
  elif recovery_url and url==recovery_url:
   data=recover_published(key,data)
   if data is None:continue
  elif url==previous:data=before_render(key,data)
  elif url==canonical and key!=GUIDE:
   data=canonical_source(key,data,expected)
   if data is None:continue
  if key==LAB+'/index.html' and url.startswith('https://raw.githubusercontent.com/'):
   # Match Lab's statistics build. Never serve a live database client here.
   data=raw.replace(b'<script defer src="https://cdn.jsdelivr.net/npm/@supabase/supabase-js@2"></script>',b'',1)
   data=data.replace(b'</head>',b'<meta name="lab-public-statistics" content="1">\n</head>',1)
  # A small entry script only runs on the old hostname. Check the original
  # document digest after removing that single, exact tag from Lab pages.
  if key.startswith(LAB+'/') and key.count('/')==1 and key.endswith('.html'):
   data=data.replace(b'<script src="./lab-entry-v1.js"></script>',b'',1)
  if hashlib.sha256(data).hexdigest()!=expected:continue
  if data!=raw:out.write_bytes(data)
  return True
 print('Unavailable or changed:',key,flush=True)
 return False
if __name__=='__main__':
 manifest=readlist()
 print('Checking',len(manifest),'public assets against SHA-256.',flush=True)
 with tempfile.TemporaryDirectory() as d:
  root=Path(d)
  with ThreadPoolExecutor(8) as pool:
   results=list(pool.map(lambda key:fetch(key,root,manifest[key]),manifest))
  assert all(results),'Public version has changed. Review the identified files before deploying.'
  render(root,Path('_site'),Path('.'),manifest)
  # A release must remain reproducible after it replaces the fallback files.
  for key,(path,_) in PREVIOUS_GAME.items():
   assert hashlib.sha256(before_render(key,(Path('_site')/path).read_bytes())).hexdigest()==manifest[key],key
  from snapshot import include_snapshot
  from review_snapshot import CURRENT
  # Keep the reviewed baseline for catalog.py's all-file comparison.
  # The verified statistics-only step selects the live or newer data after
  # that check and does not serve this fixture as a freshness signal.
  public=(HERE/'lab-listing-stats.json').read_bytes()
  if hashlib.sha256(public).hexdigest()!=CURRENT:
   raise ValueError('Unreviewed public statistics snapshot')
  include_snapshot(public,'_site')
