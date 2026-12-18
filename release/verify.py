"""Verify the two public origins without cookies, redirects or score writes."""
from render import *
import subprocess, concurrent.futures
def get(url):
 r=subprocess.check_output(['curl','-q','--proto','=https','-fsS','--retry','2','--max-time','35','--max-filesize','4000000','-w','\n%{http_code}',url])
 data,status=r.rsplit(b'\n',1)
 assert status==b'200',url
 return data
def verify(game):
 slug,title,expected=game
 path='/'+slug+'/'
 for origin in (OLD,SITE):
  page=get(origin+path).decode()
  actual=html.unescape(re.search(r'<title[^>]*>(.*?)</title>',page,re.I|re.S)[1].strip())
  assert actual==expected,(slug,actual)
  if origin==SITE:
   head=Head()
   head.feed(page.split('</head>')[0])
   assert head.meta['og:url']==origin+path
   assert head.meta['og:image'].startswith(origin+path)
   assert 'rel="canonical" href="'+origin+path+'"' in page
   for token in ('id="go-old"', 'id="go-new"', 'src="/start.js"', 'chameleonjp:launch:v1:'):
    assert token not in page,(slug,token)
   assert '<script' in page
   if slug=='porch_pirate':
    check_home(page,get(origin+path+'assets/art/wordmark.svg?v=2').decode())
   live=get(origin+path+'play.html').decode()
   assert 'history.replaceState(history.state,"","'+path+'"' in live
   game_html=re.sub(r'<script type="application/ld\+json" data-lab-game>[^<]*</script>','',page,count=1)
   assert live.replace('<script>history.replaceState(history.state,"","'+path+'"+location.search+location.hash)</script>','',1)==game_html,slug
   assert html.unescape(re.search(r'<title[^>]*>(.*?)</title>',live,re.I|re.S)[1].strip())==expected
 return slug
def transfer(name):
 path='/chameleonjp_lab/records/'+name
 assert get(OLD+path)==get(SITE+path),path
if __name__=='__main__':
 with concurrent.futures.ThreadPoolExecutor(6) as pool:
  results=list(pool.map(verify,games))
  print(len(results),'old pages, new entry points and play pages OK',flush=True)
  list(pool.map(transfer,['','indexed.mjs','page.mjs','records.mjs','languages.mjs','pending.mjs','style.css']))
  print('Transfer files match on both sites',flush=True)
 for origin in (OLD,SITE):
  assert 'カメレオンJPの実験場' in get(origin+'/chameleonjp_lab/').decode()
 assert 'カメレオンJP' in get(SITE+'/').decode()
 sitemap=get(SITE+'/sitemap.xml').decode()
 assert sitemap.count('<loc>')==63+int(LIST_HEAD_SPINNER)
 assert sitemap.count('<loc>'+SITE+'/head_spinner/</loc>')==int(LIST_HEAD_SPINNER)
 if LIST_HEAD_SPINNER:
  assert get(SITE+'/'+LAB+'/games.html').count(b'id="title-head_spinner"')==1
  assert b'const spinnerSince = 1797603900000;' in get(SITE+'/'+LAB+'/play-start.js')
 settings=get(SITE+'/settings/').decode()
 assert OLD+'/'+LAB+'/?legacy=1' in settings and OLD+'/'+LAB+'/records/' in settings
 assert '次回から選び直す' not in settings
 for path in ('/chameleonjp_lab/','/chameleonjp_lab/games.html'):
  body=get(SITE+path).decode()
  assert 'href="/settings/"' in body and 'href="'+OLD+'/' not in body
 assert 'href="'+SITE+'/porch_pirate/"' in get(SITE+'/'+LAB+'/games.html').decode()
 assert b'countDayStart' in get(SITE+'/porch_pirate/src/app.mjs')
 assert b'/chameleonjp_lab/play-start.js' in get(SITE+'/porch_pirate/src/play-start.mjs')
 stats=json.loads(get(SITE+'/'+LAB+'/public-stats.json'))
 assert [g['game_url'] for g in stats['games'] if g['game_slug']=='porch_pirate']==[SITE+'/porch_pirate/']
 assert stats['stats']['porch_pirate']['total_play_count']>=0
 for slug in support:
  assert '<title>' in get(SITE+'/'+slug+'/').decode()
 print('Home, sitemap, Lab, settings and related pages OK')
