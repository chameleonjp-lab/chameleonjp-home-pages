"""Read-only audit of the last approved Pages tar. Never extract or execute files."""
from hashlib import sha256
from pathlib import Path
import tarfile
import sys
from zipfile import ZipFile
from catalog import catalog

archive = Path(sys.argv[1])
if sha256(archive.read_bytes()).hexdigest() != 'dda79e589cb1e0dce4ca62dd542d4c21452b319c63c3784ac9799d0061f5e95a':
    raise ValueError('Unexpected artifact')
old = {}
with ZipFile(archive) as bundle, bundle.open('artifact.tar') as stream, tarfile.open(fileobj=stream, mode='r|') as tar:
    for entry in tar:
        if entry.isfile():
            old[entry.name.removeprefix('./')] = sha256(tar.extractfile(entry).read()).hexdigest()
current = {p.relative_to('_site').as_posix(): sha256(p.read_bytes()).hexdigest()
           for p in Path('_site').rglob('*') if p.is_file()}
print('Previous catalog', len(old), catalog(old))
print('Static outside catalog', catalog({k: v for k, v in old.items()
      if not k.startswith('head_spinner/') and k != 'chameleonjp_lab/public-stats.json'}))
for key in sorted(old.keys() | current.keys()):
    if current.get(key) != old.get(key):
        print('Delta', key, old.get(key), current.get(key))
