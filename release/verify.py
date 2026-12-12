"""Verify the two public origins without cookies, redirects or score writes."""
from render import *
import subprocess, concurrent.futures
from urllib.parse import urljoin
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
   assert 'href="'+OLD+path+'"' in page and 'id="go-new"' in page
   assert 'id="go-old"' in page and 'href="/continue/"' in page
   live=get(origin+path+'play.html').decode()
   assert 'history.replaceState(history.state,"","'+path+'"' in live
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
 assert len(re.findall('<loc>',get(SITE+'/sitemap.xml').decode()))==61
 assert all(x in get(SITE+'/continue/').decode() for x in ['旧サイトで続ける','新サイトで記録を復元する'])
 print('Home, sitemap, Lab and record guide OK')
