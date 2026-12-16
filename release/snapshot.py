"""Public counts only. Never fetch, persist or republish any player rows."""
import json,re
from pathlib import Path
def include_snapshot(raw, folder):
 v=json.loads(raw)
 assert v['schema_version']==1 and set(v)=={'schema_version','generated_at','games','stats','monthly','summary'}
 assert isinstance(v['generated_at'],str) and len(v['generated_at'])<=40
 assert 0<len(v['games'])<500
 assert all(g['is_active'] is True and set(g)=={'description','display_order','game_slug','game_url','is_active','release_date','share_text','title'} for g in v['games'])
 assert all(re.fullmatch(r'[a-z0-9_-]+',key) and set(row)==({'total_play_count'} if key=='head_spinner' else {'player_count','total_play_count'}) and all(type(n)==int and n>=0 for n in row.values()) for key,row in v['stats'].items())
 assert all(set(row)=={'game_slug','play_count'} and re.fullmatch(r'[a-z0-9_-]+',row['game_slug']) and type(row['play_count'])==int for row in v['monthly'])
 spinner=[g for g in v['games'] if g['game_slug']=='head_spinner']
 if spinner:
  assert len(spinner)==1 and spinner[0]['game_url']=='https://chameleonjp.com/head_spinner/'
  assert 'head_spinner' in v['stats']
 porch=[g for g in v['games'] if g['game_slug']=='porch_pirate']
 assert len(porch)==1 and porch[0]['game_url']=='https://chameleonjp.com/porch_pirate/'
 assert v['stats']['porch_pirate']['total_play_count']>=0
 assert set(v['summary'])=={'ranked_players','total_plays','today_plays','last_7_plays','last_30_plays'} and all(type(n)==int for n in v['summary'].values())
 (Path(folder)/'chameleonjp_lab/public-stats.json').write_bytes(raw)
