// Compatibility for a cached copy of the retired choice screen only.
// The current game documents do not load this script.
(() => {
  const slug = document.body?.dataset.game;
  if (location.origin !== 'https://chameleonjp.com' || !/^[a-z0-9_-]+$/.test(slug || '')) return;
  const path = '/' + slug + '/';
  if (location.pathname !== path && location.pathname !== path + 'index.html') return;
  location.replace(path + 'play.html' + location.search + location.hash);
})();
