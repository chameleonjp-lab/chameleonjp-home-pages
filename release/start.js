(() => {
  const slug = document.body.dataset.game;
  const current = new URL(location.href);
  const home = '/' + slug + '/';
  if (current.origin !== 'https://chameleonjp.com' || ![home,home+'index.html'].includes(current.pathname)) return;
  const old = document.getElementById('go-old');
  const fresh = document.getElementById('go-new');
  const key = 'chameleonjp:launch:v1:' + slug;
  const jp = (current.searchParams.get('lang') || navigator.language || 'ja').startsWith('ja');
  if (!jp) {
    document.documentElement.lang = 'en';
    document.querySelectorAll('[data-en]').forEach(node => {node.textContent = node.dataset.en});
  }
  const choose = current.searchParams.has('choose');
  current.searchParams.delete('choose');
  // Do not create a game save until the player chooses this site.
  // Keep game parameters on the selected first-party page. No storage is copied.
  const suffix = current.search + current.hash;
  old.href = 'https://chameleonjp-lab.github.io' + home + suffix;
  fresh.href = home + 'play.html' + suffix;
  if (!choose) {
    try {
      if (localStorage.getItem(key) === 'new') {
        location.replace(fresh.href);
        return;
      }
    } catch {}
  }
  fresh.addEventListener('click', (event) => {
    if (event.ctrlKey || event.shiftKey || event.metaKey || event.altKey || event.button !== 0) return;
    event.preventDefault();
    try { localStorage.setItem(key,'new'); } catch {}
    location.replace(fresh.href);
  });
  old.addEventListener('click', () => {
    try { localStorage.removeItem(key); } catch {}
  });
})();
