"""Prepare only the Irregular file list from a merged main commit. Never run game code."""
from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory
from urllib.request import Request, build_opener

from head_spinner import NoRedirect
import irregular

REPO = 'chameleonjp-lab/irregular'
API = 'https://api.github.com/repos/' + REPO
ORIGIN = 'https://github.com/' + REPO + '.git'
PIN = Path(irregular.__file__).with_suffix('.json')


def api(path):
    req = Request(API + path, headers={'Accept': 'application/vnd.github+json'})
    with build_opener(NoRedirect()).open(req, timeout=20) as response:
        return json.load(response)


def revision(value):
    if not re.fullmatch('[0-9a-f]{40}', value):
        raise ValueError('Invalid Irregular revision')
    return value


def merged_head(read=api):
    current = revision(read('/git/ref/heads/main')['object']['sha'])
    for pr in read(f'/commits/{current}/pulls'):
        base = pr['base']
        if (base['repo']['id'] == 1507705828 and base['ref'] == 'main'
                and pr.get('merged_at') and pr['merge_commit_sha'] == current):
            return current
    return None


def prepare(rev, repo):
    # Git plumbing reads static blobs without a checkout, hooks or build steps.
    def git(*args):
        return subprocess.check_output(['git', *args], cwd=repo, timeout=90)

    revision(rev)
    rows = git('ls-tree', '-rz', rev, '--', 'index.html', 'css', 'assets', 'src', 'vendor')
    files = {}
    for row in rows.split(b'\0'):
        if not row:
            continue
        info, name = row.decode('ascii').split('\t', 1)
        mode, kind, blob = info.split()
        if (mode not in ('100644', '100755') or kind != 'blob'
                or not irregular.PATH.fullmatch(name)):
            raise ValueError('Unapproved Irregular runtime path: ' + repr(name))
        files[name] = sha256(git('cat-file', 'blob', blob)).hexdigest()
    return (json.dumps({'commit': rev, 'files': files}, indent=2) + '\n').encode()


def update(expected, read=api):
    rev = revision(expected)
    if merged_head(read) != rev:
        raise ValueError('Irregular merge changed or was not verified')
    if irregular.manifest()[0] == rev:
        print('Irregular already pinned', rev)
        return
    with TemporaryDirectory() as directory:
        repo = Path(directory) / 'game.git'
        subprocess.run(['git', 'clone', '--bare', '--single-branch', '-b', 'main',
                        '--depth=1', '--no-tags', ORIGIN, str(repo)], check=True, timeout=100)
        data = prepare(rev, repo)
        previous = PIN.read_bytes()
        try:
            PIN.write_bytes(data)
            # Re-read independently from the archive and enforce the regular Pages checks.
            irregular.install(Path(directory))
            if merged_head(read) != rev:
                raise ValueError('Newer Irregular revision during staging')
        except BaseException:
            PIN.write_bytes(previous)
            raise


if __name__ == '__main__':
    update(sys.argv[1])
