"""Only fetch reviewed public files. Fail closed on changes."""
from render import *
from concurrent.futures import ThreadPoolExecutor
import subprocess, tempfile

# The Pages source has moved on. Keep this game's approved build intact
# until its assets, gameplay and existing records are reviewed together.
PORCH_REVISION = '065e5a7d3592d37396a2272106c872beee665a32'

def readlist():
 manifest={}
 for part in sorted(HERE.glob('files-*.json')):
  batch=json.loads(part.read_text())
  assert not manifest.keys() & batch.keys()
  manifest.update(batch)
 for key,value in manifest.items():
  assert re.fullmatch('[a-zA-Z0-9._@/-]+',key) and '..' not in key and not key.startswith('/')
  assert key.split('/')[0] in names|{LAB,'Medjedshin_ha_mamotteru','entry.css','entry.js'}
  assert re.fullmatch('[0-9a-f]{64}',value)
  if key.startswith(LAB+'/'):
   assert key not in (LAB+'/public-stats.json',LAB+'/ranking-index.json')
   assert not key.startswith((LAB+'/boards/',LAB+'/special/'))
 return manifest
def fetch(key,root,expected):
 out=root/key
 out.parent.mkdir(parents=True,exist_ok=True)
 source=key[:-10] if key.endswith('/index.html') else key
 urls=[OLD+'/'+source,OLD+'/'+source+'?release='+expected[:16]]
 if key.startswith('porch_pirate/'):
  path=key.split('/',1)[1]
  urls.insert(0,'https://raw.githubusercontent.com/chameleonjp-lab/porch_pirate/'+PORCH_REVISION+'/'+path)
 for url in urls:
  r=subprocess.run(['curl','-q','--proto','=https','-fsS','--retry','2','--retry-delay','2','--max-time','45','--max-filesize','30000000','-o',str(out),'-w','%{http_code}',url],capture_output=True)
  if not r.returncode and r.stdout==b'200' and hashlib.sha256(out.read_bytes()).hexdigest()==expected:return True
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
  from snapshot import include_snapshot
  public=subprocess.check_output(['curl','-q','--proto','=https','-fsS','--retry','3','--max-time','25','--max-filesize','2097152',OLD+'/'+LAB+'/public-stats.json'])
  include_snapshot(public,'_site')
