// Preload in the offline fixture only. Exercise the late time-attack title
// import, a common first page, a dedicated first page and score filtering.
import assert from 'node:assert/strict';

const generated_at = new Date().toISOString();
const games = ['iroate','chameleol','inubo'].map(game_slug => ({
  game_slug, is_active:true, title:game_slug,
  game_url:'https://chameleonjp-lab.github.io/'+game_slug+'/'
}));
const stats = Object.fromEntries(games.map(g => [g.game_slug,{total_play_count:3,player_count:1}]));
const summary = {total_plays:9,ranked_players:3,today_plays:1,last_7_plays:4,last_30_plays:7};
const row = {rank_no:1,display_name:'Sample',first_score:1,best_score:2,play_count:3,private_note:'PRIVATE'};
const tabs = Object.fromEntries(['first','best','plays'].map(t => [t,{rows:[row],more:false}]));
const modeId='chameleol_time_attack';
const page = {ok:true,version:1,nextAfter:null,restarted:false,nameCount:1,rows:[]};
const fixtures = {
  lab_public_stats_v1:{games,stats,summary,generated_at,schema_version:1,monthly:[]},
  lab_common_board_exports_v1:{iroate:{generated_at,tabs}},
  games, inubo_ranking_board:[{rank:1,display_name:'Sample',value:2}],
  'release.json':{env:'production',rankingApi:'https://mlpnjgezrnhdxsxolyzj.supabase.co/functions/v1/kamereoru',
    timeAttack:{available:true,rulesVersion:'kamereoru-time-attack-rules-v3'}},
  ranking:{...page,rows:[{position:1,rank:1,name:'Sample',average:9700,buildings:24}]},
  'hall-of-fame':{...page,version:'a'.repeat(32),rows:[{ordinal:1,name:'Sample',average:9960}]},
  'time-attack-stats':{ok:true,modeId,totalPlays:3,participantCount:1},
  'time-attack-ranking':{...page,modeId,course:'all',rows:[{position:1,rank:1,name:'Sample',elapsedCs:2501,
    family:'all',titleId:'ta.title.01',officialAt:generated_at}]}
};
globalThis.fetch = async input => {
  const url = new URL(input);
  const name = url.pathname.split('/').at(-1);
  if (name === 'release.json') assert.equal(url.href, 'https://chameleonjp.com/chameleol/release.json');
  assert.ok(Object.hasOwn(fixtures,name),name);
  return Response.json(fixtures[name]);
};
