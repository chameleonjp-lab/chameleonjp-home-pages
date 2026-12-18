"""Render a verified copy in isolation. Never redirects the old site or reads game storage."""
from porch import check_home
from lab_update import LIST_HEAD_SPINNER, directory_bytes, guide_for_render
import html, re, json, shutil, hashlib, pathlib
from html.parser import HTMLParser
from urllib.parse import urlsplit
Path=pathlib.Path
OLD='https://chameleonjp-lab.github.io'
SITE='https://chameleonjp.com'
LAB='chameleonjp_lab'
support={'aruku_kyou','chameleon-type-pages'}
HERE=Path(__file__).parent
games=json.loads((HERE/'games.json').read_text())
names={row[0] for row in games}
assert len(names)==len(games)==55
class Head(HTMLParser):
 def __init__(self):
  super().__init__()
  self.meta={}
 def handle_starttag(self,tag,attrs):
  if tag=='meta':
   a=dict(attrs)
   self.meta[a.get('property') or a.get('name')]=a.get('content','')
def direct_game(game,title,source,out):
 meta=Head()
 meta.feed(source.split('</head>')[0])
 img=meta.meta['og:image']
 path=urlsplit(img).path
 assert img.startswith(SITE+'/'+game+'/') and (out/path[1:]).is_file(),img
 desc=meta.meta['description']
 url=SITE+'/'+game+'/'
 data=json.dumps({'@context':'https://schema.org','@type':'VideoGame','url':url,'name':title,'description':desc,
    'inLanguage':'ja','image':img,'gamePlatform':'Web Browser','author':{'@type':'Person','name':'カメレオンJP','url':SITE+'/'}},ensure_ascii=False).replace('<',r'\u003c')
 assert meta.meta['og:url']==url
 assert 'id="go-old"' not in source and 'src="/start.js"' not in source
 # Retain the game document and its social metadata. No intermediate page,
 # choice state, request, or reload is required for a first visit.
 if 'application/ld+json' not in source:
  source=re.sub(r'</head>',lambda m:'<script type="application/ld+json" data-lab-game>'+data+'</script>'+m[0],source,1,flags=re.I)
 return source

def lab_text(s,p):
 if p=='games.html':
  # The fetched guide is normalized against the reviewed input manifest.
  return guide_for_render(s.encode()).decode()
 if p=='ranking-files.mjs':
  assert "fetch('./'+path," in s
  return s.replace("fetch('./'+path,",f"fetch('{OLD}/{LAB}/'+path,")
 if p=='sitemap.xml':return s.replace(OLD,SITE)
 if not p.endswith('.html') or p.startswith('records/'):return s
 s=s.replace(OLD+'/'+LAB+'/',SITE+'/'+LAB+'/')
 s=s.replace('const PUBLIC_GAME_ORIGIN = "'+OLD+'"','const PUBLIC_GAME_ORIGIN = "'+SITE+'"')
 s=s.replace('fetch("./public-stats.json", {cache: "no-cache", signal: AbortSignal.timeout(8000)})',
     'fetch("'+OLD+'/'+LAB+'/public-stats.json", {credentials:"omit", redirect:"error", cache:"no-cache", signal:AbortSignal.timeout(8000)})'
     '.catch(() => fetch("./public-stats.json", {credentials:"omit", redirect:"error", cache:"no-cache", signal:AbortSignal.timeout(4000)}))')
 if p=='inubo-ranking.html':
  s=s.replace('href="'+OLD+'/inubo/"','href="/inubo/"')
 if p in ('index.html','games.html'):
  slot='<div class="masthead">'
  assert slot in s
  header='<nav aria-label="ホームと設定" style="display:flex;flex-wrap:wrap;gap:0 16px;align-items:center;justify-content:center;padding:0 6px;margin:0 auto 12px;border:1px solid #647982;border-radius:18px;background:#0d302c;font:700 13px/1.4 system-ui">'
  for target,label in [('/','ホーム'),('/settings/','⚙ 設定')]:
   header+=f'<a href="{target}" rel="noreferrer" style="display:inline-flex;align-items:center;color:#fff9e9;min-height:44px;text-underline-offset:4px">{label}</a>'
  s=s.replace(slot,header+'</nav>'+slot,1)
 return directory_bytes(s.encode()).decode() if p=='index.html' else s

def home_with_ad(home,lab):
 # Reuse only the standalone loader from the already hash-checked Lab build.
 # Share the loader, but keep the home page's existing placements separate.
 scripts=[s for s in re.findall(r'<script>(.*?)</script>',lab,re.S)
          if 'const slot = document.getElementById("supporterAd");' in s]
 if len(scripts)!=1 or not all(key in scripts[0] for key in ('slot.dataset.phoneAd','slot.dataset.pcAd')):
  raise ValueError('Review the Lab sponsor loader before publishing')
 if home.count('</footer>')!=1 or home.count('</head>')!=1 or 'supporterAd' in home:
  raise ValueError('Expected one home footer without an existing ad')
 style='''<style>
#supporterAd:not([hidden]) {
  display:grid; grid-template: auto var(--ad-height) / minmax(0,1fr);
  justify-items:center; gap:5px; padding-bottom:24px;
  background:var(--paper); color:var(--ink); font-size:12px;
}
#supporterAd iframe { display:block; border:0 }
</style>'''
 slot='''<div id="supporterAd" hidden
  data-phone-ad="https://adm.shinobi.jp/s/f3e893bb219433ff7fdc3ae990f66694"
  data-pc-ad="https://adm.shinobi.jp/s/3ee6e57e9d86ee3109e3ea3a273e69b0"><span aria-hidden="true">広告</span></div>'''
 loader='<script>if (typeof IntersectionObserver === "function") {'+scripts[0]+'}</script>'
 return home.replace('</head>',style+'</head>').replace('</footer>','</footer>'+slot+loader)

def render(src,out,home,manifest):
 assert not out.exists()
 out.mkdir()
 for p in ['.nojekyll','404.html','THIRD_PARTY_NOTICES.txt','_astro','audio','favicon.svg','fonts','images','index.html','llms.txt','og','robots.txt','scripts']:
  if (home/p).is_dir():shutil.copytree(home/p,out/p)
  else:shutil.copyfile(home/p,out/p)
 for p in ('start.css','start.js','continue/index.html'):
  (out/p).parent.mkdir(exist_ok=True)
  shutil.copyfile(HERE/p,out/p)
 settings=out/'settings'
 settings.mkdir()
 shutil.copyfile(HERE/'continue/index.html',settings/'index.html')
 for path,digest in manifest.items():
  raw=(src/path).read_bytes()
  assert hashlib.sha256(raw).hexdigest()==digest,path
  dest=out/path
  dest.parent.mkdir(parents=True,exist_ok=True)
  slug=path.split('/')[0]
  if slug==LAB and dest.suffix in ['.js','.mjs','.html','.xml']:
   raw=lab_text(raw.decode(),path.split('/',1)[1]).encode()
  if slug in names|support and dest.suffix in ['.js','.mjs','.html','.json','.css']:
   s=raw.decode()
   # Only public site URLs change, never API endpoints, login state or player keys.
   s=s.replace(OLD+'/',SITE+'/')
   if path=='aruku_kyou/index.html':
    # Only the root images are published. CSS would request all three layers.
    s=s.replace(',\n        url("assets/IMG_7363.JPG"),\n        url("assets/IMG_7363.jpeg")','')
    s=s.replace('IMG_7360.jpeg|assets/IMG_7360.jpeg','IMG_7360.jpeg')
    assert 'assets/IMG_736' not in s
   if path=='mojisu_mahou/sw.js':
    s=s.replace('  "index.html",','  "index.html", "play.html",').replace('20261210.2-mojisu-first-offline-start','20261212.direct.2')
   raw=s.encode()
  dest.write_bytes(raw)
 for slug,name,expected in games:
  index=out/slug/'index.html'
  s=index.read_text()
  assert html.unescape(re.search('<title[^>]*>(.*?)</title>',s,re.I|re.S)[1].strip())==expected,slug
  index.write_text(direct_game(slug,name,s,out))
  # Existing play.html bookmarks still open the game, including the query and fragment.
  play='<script>history.replaceState(history.state,"","/'+slug+'/"+location.search+location.hash)</script>'
  s,n=re.subn(r'<head(?:\s[^>]*)?>',lambda m:m[0]+play,s,1,flags=re.I)
  assert n==1,slug
  (index.parent/'play.html').write_text(s)
  assert 'src="/start.js"' not in index.read_text()
 for name in ('index.html','llms.txt'):
  f=out/name
  s=f.read_text()
  for slug in names|support|{LAB}:s=s.replace(OLD+'/'+slug+'/',SITE+'/'+slug+'/')
  assert SITE+'/'+LAB+'/' in s
  if name=='index.html':s=home_with_ad(s,(out/LAB/'index.html').read_text())
  if name=='llms.txt':s+='\n## 作品と記録\n\n- [ゲームの作品一覧](https://chameleonjp.com/chameleonjp_lab/games.html)\n- [過去の記録を使う方法](https://chameleonjp.com/settings/)\n'
  f.write_text(s)
 links=['','chameleonjp_lab/','chameleonjp_lab/games.html','chameleonjp_lab/terms.html','chameleonjp_lab/inubo-ranking.html','settings/']+[slug+'/' for slug in sorted(names|support|({'head_spinner'} if LIST_HEAD_SPINNER else set()))]
 (out/'sitemap.xml').write_text('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'+''.join('<url><loc>'+SITE+'/'+x+'</loc></url>\n' for x in links)+'</urlset>\n')
 assert len(list(out.glob('*/play.html')))==55 and not (out/LAB/'public-stats.json').exists()
 assert not (out/LAB/'boards').exists() and not (out/LAB/'ranking-index.json').exists()
 guide=(out/LAB/'games.html').read_text()
 links=re.findall(r'<a itemprop="url" href="([^"]+)"',guide)
 expected={'/'+slug+'/' for slug in names-{'porch_pirate'}}|{SITE+'/porch_pirate/'}
 if LIST_HEAD_SPINNER:expected.add(SITE+'/head_spinner/')
 assert 'head_spinner' not in names and not (out/'head_spinner').exists()
 assert guide.count('id="title-head_spinner"')==int(LIST_HEAD_SPINNER) and 'rank-head_spinner' not in guide
 assert len(links)==len(expected) and set(links)==expected
 assert 'src="'+SITE+'/porch_pirate/assets/art/share-frame.jpg?v=2"' in guide
 porch=out/'porch_pirate'
 for entry in ('index.html','play.html'):
  check_home((porch/entry).read_text(),(porch/'assets/art/wordmark.svg').read_text())
 assert (porch/'src/ui/result-ad.mjs').is_file()
 assert 'ranking.html?game=porch_pirate' not in guide
 assert (out/'porch_pirate/src/play-start.mjs').is_file() and (out/LAB/'play-start.js').is_file()
 assert "from './play-start.mjs'" in (out/'porch_pirate/src/app.mjs').read_text()
 for path in ['index.html',LAB+'/index.html',LAB+'/games.html',LAB+'/inubo-ranking.html']:
  content=(out/path).read_text()
  assert 'href="'+OLD+'/' not in content and 'lab-entry-v1.js' not in content,path
 assert 'href="/settings/"' in guide
 directory=(out/LAB/'index.html').read_text()
 assert 'id="go-old"' not in directory
 sponsors=directory.split('id="supporterList"',1)[1].split('</section>',1)[0]
 assert sponsors.count('href="'+SITE+'/"')==1 and 'カメレオンJPのホームへ' in sponsors
 assert 'data-phone-ad="https://adm.shinobi.jp/s/2478af3c29f73284c44952d795f0af96"' in sponsors
 assert 'data-pc-ad="https://adm.shinobi.jp/s/f0a4153772da8b08fd8afc796356afd5"' in sponsors
 assert sponsors.count('https://adm.shinobi.jp/s/')==2
 print('Ready:',len(manifest),'approved files,',len(expected),'listed games. No player data or ranking dumps.',flush=True)
