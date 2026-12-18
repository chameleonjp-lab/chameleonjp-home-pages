"""Offline proposal for a future, separately approved statistics change."""
from datetime import datetime
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import sys

from catalog import catalog, OUTSIDE
from lab_update import digest
from snapshot import include_snapshot

KEY = 'chameleonjp_lab/public-stats.json'
PRE_LISTING = '01b087ea3bc9fc9ec3a194f9687c9a89bd4658b3d34d36980ea73bd5a29cadd2'
CURRENT = 'e55a9c4802636688a6c20d6c2f019d5d63785519dcbd0c0ce0b5861eacc507e6'


def proposed(outside, previous, candidate):
    if not __debug__ or catalog(outside) != OUTSIDE or outside[KEY] != CURRENT or digest(previous) != CURRENT:
        raise ValueError('Wrong reference tree or snapshot')
    with TemporaryDirectory() as folder:
        (Path(folder)/'chameleonjp_lab').mkdir()
        for raw in [previous, candidate]:
            include_snapshot(raw,folder)
    old, new = map(json.loads, [previous,candidate])
    def stamp(doc):
        value = datetime.fromisoformat(doc['generated_at'])
        if value.tzinfo is None:
            raise ValueError('Missing time zone')
        return value
    if stamp(new) <= stamp(old) or new['summary']['total_plays'] < old['summary']['total_plays']:
        raise ValueError('Older statistics')
    def games(doc):
        rows = {game['game_slug']:game for game in doc['games']}
        if len(rows) != len(doc['games']):
            raise ValueError('Duplicate games')
        return rows
    current, incoming = games(old), games(new)
    for rows in [current, incoming]:
        rows.pop('head_spinner', None)
    if (current != incoming or 'head_spinner' not in games(new)
            or set(new['stats']) != set(old['stats']) | {'head_spinner'}):
        raise ValueError('Check catalog changes separately')
    for slug, row in old['stats'].items():
        if new['stats'][slug]['total_play_count'] < row['total_play_count']:
            raise ValueError('Play total decreased: ' + slug)
    total = new['stats']['head_spinner']['total_play_count']
    monthly = [row['play_count'] for row in new['monthly'] if row['game_slug']=='head_spinner']
    if len(monthly) != 1 or not 0 <= monthly[0] <= total:
        raise ValueError('Missing or inconsistent period')
    return digest(candidate), catalog({**outside, KEY:digest(candidate)})


if __name__ == '__main__':
    root = Path(sys.argv[1])
    outside = {p.relative_to(root).as_posix():digest(p.read_bytes()) for p in root.rglob('*')
               if p.is_file() and p.name != '.nojekyll' and 'head_spinner' not in p.relative_to(root).parts[:1]}
    public, new = proposed(outside, (root/KEY).read_bytes(), Path(sys.argv[2]).read_bytes())
    print('Proposed public-stats.json',public)
    print('Proposed OUTSIDE',new)
