"""Render a verified copy in isolation. Never redirects the old site or reads game storage."""
import html, re, json, shutil, hashlib, pathlib
from html.parser import HTMLParser
from urllib.parse import urlsplit
Path=pathlib.Path
OLD='https://chameleonjp-lab.github.io'
SITE='https://chameleonjp.com'
LAB='chameleonjp_lab'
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
def entry(game,title,expected,source,out):
 meta=Head()
 meta.feed(source.split('</head>')[0])
 img=meta.meta['og:image']
 path=urlsplit(img).path
 assert img.startswith(SITE+'/'+game+'/') and (out/path[1:]).is_file(),img
 desc=meta.meta['description']
 url=SITE+'/'+game+'/'
 val=lambda s:html.escape(s,quote=True)
 data=json.dumps({'@context':'https://schema.org','@type':'VideoGame','url':url,'name':title,'description':desc,
    'inLanguage':'ja','image':img,'gamePlatform':'Web Browser','author':{'@type':'Person','name':'カメレオンJP','url':SITE+'/'}},ensure_ascii=False).replace('<',r'\u003c')
 return f'''<!doctype html>
<html lang="ja"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<title>{val(expected)}</title>
<meta name="referrer" content="no-referrer">
<meta name="description" content="{val(desc)}">
<link rel="canonical" href="{url}"><link rel="icon" href="/favicon.svg">
<meta property="og:title" content="{val(expected)}"><meta property="og:url" content="{url}">
<meta property="og:type" content="website"><meta property="og:site_name" content="カメレオンJP">
<meta property="og:description" content="{val(desc)}"><meta property="og:image" content="{val(img)}">
<meta name="twitter:card" content="summary_large_image"><meta name="twitter:image" content="{val(img)}">
<script type="application/ld+json">{data}</script>
<link rel="stylesheet" href="/start.css"><script defer src="/start.js"></script></head>
<body data-game="{game}"><main>
<nav><a class="brand" href="/"><img alt="" width="36" height="36" src="/favicon.svg">カメレオンJP</a><a href="/chameleonjp_lab/" data-en="All games →">ゲーム一覧へ →</a></nav>
<article><div class="cover"><img src="{val(img)}" alt="" fetchpriority="high"></div>
<section><h1>{val(title)}</h1><p>{val(desc)}</p>
<p class="choice"><strong data-en="Played here before?">前に遊んだことがある方へ</strong>
<span data-en="Your original saves stay on the old site. Use the same device and browser to continue.">以前の記録は旧サイトに残ります。続きは、前に遊んだ端末とブラウザで開いてください。</span></p>
<a id="go-old" class="cta" rel="noreferrer" href="{OLD}/{game}/" data-en="Continue on the old site">旧サイトで続ける</a>
<a id="go-new" class="cta" href="./play.html" data-en="Play on the new site">新サイトで遊ぶ</a>
<small data-en="Separate saves. Restore supported records before playing here.">新旧の記録は別々です。記録を移したい方は、新サイトで遊ぶ前に下の「記録の引き継ぎ」を開いてください。</small>
</section></article>
<div class="foot"><a href="/continue/" data-en="Transfer records">記録の引き継ぎ</a><a href="/chameleonjp_lab/terms.html" data-en="Terms">利用規約</a></div>
</main></body></html>'''
def lab_text(s,p):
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
 for alias in ('chameleon-type-pages','aruku_kyou'):
  s=s.replace('href="/'+alias+'/"','href="'+OLD+'/'+alias+'/"')
 if p in ('index.html','games.html'):
  slot='<div class="masthead">'
  assert slot in s
  header='<nav aria-label="ホームと記録" style="display:flex;flex-wrap:wrap;gap:0 16px;align-items:center;justify-content:center;padding:0 6px;margin:0 auto 12px;border:1px solid #647982;border-radius:18px;background:#0d302c;font:700 13px/1.4 system-ui">'
  for target,label in [('/','ホーム'),('/continue/','記録の引き継ぎ'),(OLD+'/'+LAB+'/','旧サイトで続ける ↗')]:
   header+=f'<a href="{target}" rel="noreferrer" style="display:inline-flex;align-items:center;color:#fff9e9;min-height:44px;text-underline-offset:4px">{label}</a>'
  s=s.replace(slot,header+'</nav>'+slot,1)
 return s
def render(src,out,home,manifest):
 assert not out.exists()
 out.mkdir()
 for p in ['.nojekyll','404.html','THIRD_PARTY_NOTICES.txt','_astro','audio','favicon.svg','fonts','images','index.html','llms.txt','og','robots.txt','scripts']:
  if (home/p).is_dir():shutil.copytree(home/p,out/p)
  else:shutil.copyfile(home/p,out/p)
 for p in ('start.css','start.js','continue/index.html'):
  (out/p).parent.mkdir(exist_ok=True)
  shutil.copyfile(HERE/p,out/p)
 f=out/"continue/index.html"
 f.write_text(f.read_text().replace("__SLUGS__",json.dumps(sorted(names))))
 for path,digest in manifest.items():
  raw=(src/path).read_bytes()
  assert hashlib.sha256(raw).hexdigest()==digest,path
  dest=out/path
  dest.parent.mkdir(parents=True,exist_ok=True)
  slug=path.split('/')[0]
  if slug==LAB and dest.suffix in ['.js','.mjs','.html','.xml']:
   raw=lab_text(raw.decode(),path.split('/',1)[1]).encode()
  if slug in names and dest.suffix in ['.js','.mjs','.html','.json','.css']:
   s=raw.decode()
   # Only public site URLs change, never API endpoints, login state or player keys.
   s=s.replace(OLD+'/',SITE+'/')
   if path=='mojisu_mahou/sw.js':
    s=s.replace('  "index.html",','  "index.html", "play.html", "/start.js", "/start.css",').replace('20261210.2-mojisu-first-offline-start','20261212.parallel.1')
   raw=s.encode()
  dest.write_bytes(raw)
 for slug,name,expected in games:
  index=out/slug/'index.html'
  s=index.read_text()
  assert html.unescape(re.search('<title[^>]*>(.*?)</title>',s,re.I|re.S)[1].strip())==expected,slug
  play='<script>history.replaceState(history.state,"","/'+slug+'/"+location.search+location.hash)</script>'
  s,n=re.subn(r'<head(?:\s[^>]*)?>',lambda m:m[0]+play,s,1,flags=re.I)
  assert n==1,slug
  (index.parent/'play.html').write_text(s)
  index.write_text(entry(slug,name,expected,s,out))
 for name in ('index.html','llms.txt'):
  f=out/name
  s=f.read_text()
  for slug in names|{LAB}:s=s.replace(OLD+'/'+slug+'/',SITE+'/'+slug+'/')
  assert SITE+'/'+LAB+'/' in s
  if name=='llms.txt':s+='\n## 作品と記録\n\n- [ゲームの作品一覧](https://chameleonjp.com/chameleonjp_lab/games.html)\n- [過去の記録を使う方法](https://chameleonjp.com/continue/)\n'
  f.write_text(s)
 links=['','chameleonjp_lab/','chameleonjp_lab/games.html','chameleonjp_lab/terms.html','chameleonjp_lab/inubo-ranking.html','continue/']+[slug+'/' for slug in sorted(names)]
 (out/'sitemap.xml').write_text('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'+''.join('<url><loc>'+SITE+'/'+x+'</loc></url>\n' for x in links)+'</urlset>\n')
 assert len(list(out.glob('*/play.html')))==55 and not (out/LAB/'public-stats.json').exists()
 assert not (out/LAB/'boards').exists() and not (out/LAB/'ranking-index.json').exists()
 print('Ready:',len(manifest),'approved files, 55 games, independent URLs. No player data or ranking dumps.',flush=True)
