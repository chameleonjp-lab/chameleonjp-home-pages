"""Offline comparison of two local, already fetched commits. No dispatch or upload."""
from hashlib import sha256
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch
import catalog
import head_spinner as spinner
from lab_update import IMAGE


def compare(repo, old, new):
    if not all(spinner.REV.fullmatch(sha) for sha in (old, new)) or old == new:
        raise ValueError('Provide two distinct commit IDs')
    editions = {sha: spinner.collect(repo, sha) for sha in (old, new)}
    key = 'assets/head-spinner-share.jpg'
    if sha256(editions[new][key]).hexdigest() != IMAGE:
        raise ValueError('Image mismatch')
    outside = {'home.html': sha256(b'unchanged').hexdigest()}
    with TemporaryDirectory() as tmp, patch.object(catalog,'LIQUID',{}), patch.object(catalog,'OUTSIDE',catalog.catalog(outside)):
        root = Path(tmp)
        (root / '.nojekyll').touch()
        (root / 'home.html').write_bytes(b'unchanged')
        game = root / 'head_spinner'
        game.mkdir()
        for sha in (old, new, new, old):
            for path in game.rglob('*'):
                if path.is_file():
                    path.unlink()
            files = editions[sha]
            for name, data in files.items():
                path = game / name
                path.parent.mkdir(parents=True,exist_ok=True)
                path.write_bytes(data)
            hashes = {name:sha256(data).hexdigest() for name,data in files.items()}
            manifest = (json.dumps(dict(commit=sha,files=hashes),sort_keys=True,indent=2)+'\n').encode()
            (game / 'release.json').write_bytes(manifest)
            digest = sha256(manifest).hexdigest()
            catalog.verify(root,digest,sha)
            print('Offline manifest', digest)
            unexpected = new if sha == old else old
            try:
                catalog.verify(root,digest,unexpected)
            except ValueError:
                continue
            raise ValueError('Wrong edition accepted')


if __name__ == '__main__':
    compare(*sys.argv[1:])
