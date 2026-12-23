// Run the pinned Lab public exporter in a disposable folder. Only its verified
// board files leave this folder. The public counts use their own signed-off feed.
import {readFile} from 'node:fs/promises';
import {publishStatistics} from './scripts/publish-statistics.mjs';

const routes = JSON.parse(await readFile('routes.json','utf8'));
const api = 'https://mlpnjgezrnhdxsxolyzj.supabase.co';
const site = 'https://chameleonjp.com';
process.env.LAB_PUBLIC_ORIGIN = site;
await publishStatistics('output', async (input, options) => {
  const url = new URL(input);
  if (url.origin !== api && url.href !== site+'/chameleol/release.json')
    throw Error('Unexpected public ranking endpoint');
  const response = await fetch(url, {...options,redirect:'error'});
  if (url.pathname !== '/rest/v1/rpc/lab_public_stats_v1' || !response.ok) return response;
  const snapshot = await response.json();
  // Rewrite metadata before the exporter's per-file checksums are computed.
  for (const game of snapshot.games) {
    const target = routes[game.game_slug];
    if (!Object.hasOwn(routes, game.game_slug) || !target.startsWith(site+'/') || !game.game_url)
      throw Error('Review new ranking URL before publication');
    if (game.share_text) game.share_text = game.share_text.replaceAll(game.game_url, target);
    game.game_url = target;
  }
  return Response.json(snapshot);
});
