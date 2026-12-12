(() => {
  'use strict';
  const root = document.documentElement;
  const motion = window.matchMedia('(prefers-reduced-motion: reduce)');
  const toggle = document.querySelector('[data-motion-toggle]');
  const status = document.querySelector('[data-motion-status]');
  const rail = document.querySelector('[data-scroll-art] > span');
  const revealNodes = [...document.querySelectorAll('[data-reveal]')];
  const revealed = new WeakSet();
  const pressedCards = new Set();
  let manuallyPaused = false;
  let revealObserver;

  let movementFrame = 0;
  const clamp = (value, low, high) => Math.max(low, Math.min(high, value));
  const reduced = () => manuallyPaused || motion.matches;

  const drawMovement = () => {
    movementFrame = 0;
    if (reduced() || document.hidden) return;
    const distance = Math.max(root.scrollHeight - window.innerHeight, 1);
    const progress = clamp(window.scrollY / distance, 0, 1).toFixed(4);
    const top = rail?.parentElement.getBoundingClientRect().top ?? 0;
    const travel = clamp(.6 - top / Math.max(window.innerHeight, 1), -1, 1) * 56;
    // Read the scroll and layout metrics before changing any styles.
    root.style.setProperty('--page-progress', progress);
    rail?.style.setProperty('--rail-x', travel.toFixed(2) + 'px');
  };
  const requestMovement = () => {
    if (reduced() || document.hidden || movementFrame) return;
    movementFrame = window.requestAnimationFrame(drawMovement);
  };
  const releaseCards = () => {
    for (const card of pressedCards) card.removeAttribute('data-pressed');
    pressedCards.clear();
  };
  for (const card of document.querySelectorAll('.link-card-active, .social-list a')) {
    card.addEventListener('pointerdown', event => {
      if (event.button !== 0) return;
      card.dataset.pressed = 'true';
      pressedCards.add(card);
    });
    card.addEventListener('pointerleave', () => {
      card.removeAttribute('data-pressed');
      pressedCards.delete(card);
    });
  }
  window.addEventListener('pointerup', releaseCards);
  window.addEventListener('pointercancel', releaseCards);
  window.addEventListener('blur', releaseCards);
  window.addEventListener('scroll', requestMovement, { passive: true });
  window.addEventListener('resize', requestMovement, { passive: true });

  const showAll = () => {
    revealObserver?.disconnect();
    for (const node of revealNodes) node.removeAttribute('data-reveal-state');

    window.cancelAnimationFrame(movementFrame);
    movementFrame = 0;
    rail?.style.removeProperty('--rail-x');
    root.style.removeProperty('--page-progress');
    releaseCards();
  };
  const startMotion = () => {
    showAll();
    if (toggle) {
      toggle.disabled = motion.matches;
      toggle.setAttribute('aria-pressed', String(reduced()));
      toggle.title = motion.matches ? '端末の設定で動きを停止' : manuallyPaused ? '動きを再開' : '動きを止める';
      toggle.setAttribute('aria-label', toggle.title);
    }
    if (reduced()) { stopEffects(); return; }
    requestMovement();
    if (!('IntersectionObserver' in window)) return;
    try {
      // Everything is visible before JavaScript, including when observers fail.
      revealObserver = new IntersectionObserver(entries => {
        for (const entry of entries) {
          if (!entry.isIntersecting) continue;
          entry.target.dataset.revealState = 'visible';
          revealed.add(entry.target);
          revealObserver.unobserve(entry.target);
        }
      }, { threshold: 0.08, rootMargin: '0px 0px 24px 0px' });
      for (const node of revealNodes) if (!revealed.has(node)) revealObserver.observe(node);
    } catch { showAll(); }
  };
  toggle?.addEventListener('click', () => {
    if (motion.matches) return;
    manuallyPaused = !manuallyPaused;
    if (manuallyPaused) root.dataset.motion = 'paused';
    else root.removeAttribute('data-motion');
    if (status) status.textContent = manuallyPaused ? '動きを止めました。リンクはそのまま使えます。' : '動きを再開しました。';
    startMotion();
  });
  toggle?.removeAttribute('hidden');
  motion.addEventListener('change', startMotion);
  window.addEventListener('pageshow', event => { if (event.persisted) startMotion(); else requestMovement(); });
  document.addEventListener('visibilitychange', () => {
    if (document.hidden) {
      window.cancelAnimationFrame(movementFrame);
      movementFrame = 0;
      releaseCards();
    } else requestMovement();
  });

  const one = selector => document.querySelector(selector);
  const bar = one('.topbar');
  const menu = one('[data-menu]');
  const mobile = matchMedia('(max-width:800px), (max-width:960px) and (max-height:540px)');
  const closeMenu = () => {
    bar.removeAttribute('data-expanded');
    menu.setAttribute('aria-expanded', 'false');
  };
  menu.hidden = false;
  menu.addEventListener('click', () => {
    if (bar.hasAttribute('data-expanded')) return closeMenu();
    bar.setAttribute('data-expanded', '');
    menu.setAttribute('aria-expanded', 'true');
    one('nav a').focus({preventScroll:true});
  });
  mobile.addEventListener('change', closeMenu);
  document.addEventListener('click', event => {
    if (!menu.contains(event.target)) closeMenu();
  });
  document.addEventListener('focusin', event => {
    if (!bar.contains(event.target)) closeMenu();
  });
  document.addEventListener('keydown', event => {
    if (event.key === 'Escape' && bar.hasAttribute('data-expanded')) {
      closeMenu();
      menu.focus();
    }
  });

  const sound = one('[data-sound]');
  let audio;
  const tone = (frequency, delay = 0) => {
    if (!audio || sound.getAttribute('aria-pressed') !== 'true') return;
    const oscillator = audio.createOscillator();
    const gain = audio.createGain();
    const at = audio.currentTime + delay;
    oscillator.frequency.value = frequency;
    oscillator.type = 'triangle';
    gain.gain.setValueAtTime(.0001, at);
    gain.gain.exponentialRampToValueAtTime(.12, at + .01);
    gain.gain.exponentialRampToValueAtTime(.0001, at + .18);
    oscillator.connect(gain).connect(audio.destination);
    oscillator.start(at);
    oscillator.stop(at + .2);
  };
  if (window.AudioContext) {
    sound.hidden = false;
    sound.addEventListener('click', async () => {
      const enabled = sound.getAttribute('aria-pressed') !== 'true';
      if (enabled) {
        try {
          audio ??= new AudioContext();
          await audio.resume();
        } catch {
          status.textContent = 'この環境では音を再生できません。';
          return;
        }
      }
      sound.setAttribute('aria-pressed', String(enabled));
      sound.querySelector('span').textContent = enabled ? 'ON' : 'OFF';
      tone(523); tone(784, .09);
    });
  }

  const stage = one('.stage');
  const swatches = [...document.querySelectorAll('[data-color]')];
  const poke = one('.poke');
  const dice = one('[data-surprise]');
  let skin = 0;
  let taps = 0;
  let happyTimer, lookFrame, lookReset;
  const stopEffects = () => {
    window.cancelAnimationFrame(lookFrame);
    lookFrame = 0;
    stage.style.removeProperty('--x');
    stage.style.removeProperty('--y');
    stage.removeAttribute('data-happy');
    for (const fleck of document.querySelectorAll('.fleck')) fleck.remove();
  };
  function burst(el, count = 12) {
    if (reduced() || !el.animate) return;
    const box = el.getBoundingClientRect();
    const host = el.closest('dialog') || document.body;
    const origin = host === document.body ? null : host.getBoundingClientRect();
    for (let i = 0; i < count; i++) {
      const dot = document.createElement('span');
      dot.className = 'fleck';
      const angle = (i + Math.random()) * 2 * Math.PI / count;
      const r = Math.min(window.innerWidth * .42, 260) * (.6 + Math.random() * .65);
      dot.style.left = box.left + box.width / 2 - (origin?.left || 0) + 'px';
      dot.style.top = box.top + box.height / 2 - (origin?.top || 0) + 'px';
      dot.style.background = ['#ff728d','#ffd945','#ab83fa','#6ed9ff','#8bf55c'][i%5];
      host.append(dot);
      const effect = dot.animate([
        {transform:'scale(.2)', opacity:0},
        {opacity:1, offset:.25},
        {transform:`translate(${Math.cos(angle)*r}px,${Math.sin(angle)*r}px) rotate(270deg)`, opacity:0}
      ], {duration:630, easing:'ease-out'});
      effect.onfinish = effect.oncancel = () => dot.remove();
    }
  }
  function recolor(index, surprise = false) {
    skin = index;
    root.dataset.skin = String(index);
    swatches.forEach((chip,i) => chip.setAttribute('aria-pressed', String(i === index)));
    status.textContent = 'ページの色を' + swatches[index].getAttribute('aria-label') + 'に変えました。';
    tone([523,587,659,784,880][index]);
    if (reduced()) return;
    clearTimeout(happyTimer);
    stage.dataset.happy = '';
    happyTimer = setTimeout(() => stage.removeAttribute('data-happy'), 580);
    if (surprise) {
      burst(stage, 26);
      tone(1046,.12);
    }
  }
  swatches.forEach((chip,i) => chip.addEventListener('click', () => recolor(i)));
  poke.addEventListener('click', () => recolor((skin+1)%swatches.length, ++taps%5===0));
  dice.addEventListener('click', () => {
    recolor((skin+1+Math.floor(Math.random()*(swatches.length-1)))%swatches.length, true);
    if (!reduced()) dice.animate?.([{rotate:'0deg'},{rotate:'360deg'}],{duration:400});
  });
  function followPointer(event) {
    if (reduced() || lookFrame || document.hidden || dialog.open) return;
    lookFrame = requestAnimationFrame(() => {
      lookFrame = 0;
      const rect = stage.getBoundingClientRect();
      if (rect.bottom < 0) return;
      const x = (event.clientX - rect.left) / rect.width - .5;
      const y = (event.clientY - rect.top) / rect.height - .5;
      stage.style.setProperty('--x', clamp(x * 16,-8,8) + 'px');
      stage.style.setProperty('--y', clamp(y * 16,-8,8) + 'px');
    });
  }
  function resetDoodles() {
    stage.style.removeProperty('--x');
    stage.style.removeProperty('--y');
  }
  window.addEventListener('pointermove', event => { if (event.pointerType !== 'touch') followPointer(event); }, {passive:true});
  window.addEventListener('pointerdown', event => {
    if (event.pointerType === 'touch') {
      followPointer(event);
      clearTimeout(lookReset);
      lookReset = setTimeout(resetDoodles, 1050);
    }
  }, {passive:true});
  root.addEventListener('pointerleave', resetDoodles);
  document.querySelectorAll('[data-play]').forEach(el => el.hidden = false);

  const choices = [...document.querySelectorAll('a.project-card')];
  // Reuse the cards so the featured titles and destinations never drift apart.
  const slides = choices.filter(card => card.querySelector('img.cover'));
  const spotlight = document.createElement('a');
  spotlight.className = 'spotlight';
  spotlight.hidden = true;
  let current = 0;
  function showSlide(step) {
    const count = slides.length + 1;
    current = (current + step + count) % count;
    stage.toggleAttribute('data-featured', current !== 0);
    poke.hidden = current !== 0;
    spotlight.hidden = current === 0;
    let title = 'カメレオンJP';
    if (current) {
      const card = slides[current - 1];
      const image = card.querySelector('img.cover').cloneNode();
      image.loading = 'eager';
      const label = document.createElement('span');
      title = card.querySelector('h3').textContent;
      const action = document.createElement('span');
      action.textContent = 'で遊ぶ';
      label.append(title, action);
      spotlight.href = card.href;
      spotlight.target = card.target;
      spotlight.rel = card.rel;
      spotlight.replaceChildren(image, label);
    } else {
      spotlight.removeAttribute('href');
      spotlight.replaceChildren();
    }
    status.textContent = title + '（' + (current + 1) + '／' + count + '）';
    tone(440 + 80 * current);
  }
  if (!slides.length) {
    stage.querySelectorAll('[data-step]').forEach(button => button.remove());
  } else {
    poke.after(spotlight);
    stage.querySelectorAll('[data-step]').forEach(button => {
      button.hidden = false;
      button.addEventListener('click', () => showSlide(Number(button.dataset.step)));
    });
    let startX, startY;
    stage.addEventListener('touchstart', event => {
      startX = event.touches.length === 1 ? event.touches[0].clientX : null;
      startY = event.touches[0].clientY;
    }, {passive:true});
    stage.addEventListener('touchend', event => {
      if (startX == null || event.touches.length) return;
      const dx = event.changedTouches[0].clientX - startX;
      const dy = event.changedTouches[0].clientY - startY;
      if (Math.abs(dx) > 48 && Math.abs(dx) > 2 * Math.abs(dy)) showSlide(dx > 0 ? -1 : 1);
      startX = null;
    }, {passive:true});
  }
  const shuffle = one('[data-shuffle]');
  if (choices.length > 1) {
    shuffle.hidden = false;
    let last;
    shuffle.addEventListener('click', () => {
      const pool = choices.filter(card => card !== last);
      last?.removeAttribute('data-picked');
      last = pool[Math.floor(Math.random()*pool.length)];
      last.dataset.picked = '';
      last.focus({preventScroll:true});
      last.scrollIntoView({behavior:reduced() ? 'instant' : 'smooth', block:'center'});
      status.textContent = last.querySelector('h3').textContent + 'を選びました。';
      tone(392); tone(659,.1);
    });
  }

  const dialog = one('dialog');
  const opener = one('[data-open-game]');
  const start = one('.start');
  const tiles = [...dialog.querySelectorAll('[data-tile]')];
  const message = one('[data-message]');
  const score = one('[data-score]');
  const time = one('[data-time]');
  const high = one('[data-high]');
  const bestKey = 'chameleon-home.stars.v1';
  let target, clock, endAt, points;
  try { high.textContent = String(Number(localStorage.getItem(bestKey)) || 0); } catch { /* private browsing */ }
  function setTarget(next) {
    target?.classList.remove('lit');
    target = next;
    target?.classList.add('lit');
    tiles.forEach((tile,i) => tile.setAttribute('aria-label', (i+1) + '番' + (tile === target ? 'の星' : '')));
  }
  function nextStar() {
    const pool = tiles.filter(tile => tile !== target);
    setTarget(pool[Math.floor(Math.random()*pool.length)]);
    message.textContent = target.dataset.tile + '番に星が出た！';
  }
  function stopGame() {
    clearInterval(clock);
    clock = null;
    setTarget(null);
    for (const tile of tiles) tile.disabled = true;
    start.disabled = false;
  }
  function tick() {
    const left = Math.max(0, Math.ceil((endAt - performance.now()) / 1000));
    time.textContent = String(left);
    if (left > 0) return true;
    stopGame();
    const record = points > Number(high.textContent);
    if (record) {
      high.textContent = String(points);
      try { localStorage.setItem(bestKey, String(points)); } catch { /* session only */ }
    }
    message.textContent = (record ? '新記録！' : 'タイムアップ！') + ' 星を' + points + '個集めたよ。';
    start.textContent = 'もう一度';
    start.focus({preventScroll:true});
    tone(523); tone(659,.1); tone(784,.2);
    if (record) burst(one('.sky'));
    return false;
  }
  function collect(tile) {
    if (!clock || !tick() || tile !== target) return;
    score.textContent = String(++points);
    tone(440 + (points%8)*65);
    nextStar();
  }
  start.addEventListener('click', () => {
    if (clock) return;
    start.disabled = true;
    start.textContent = 'プレイ中';
    tiles.forEach(tile => tile.disabled = false);
    points = 0;
    score.textContent = '0';
    time.textContent = '10';
    endAt = performance.now() + 10000;
    clock = setInterval(tick,100);
    nextStar();
    tone(659);
    target.focus({preventScroll:true});
  });
  tiles.forEach(tile => tile.addEventListener('click', () => collect(tile)));
  dialog.addEventListener('keydown', event => {
    if (/^[1-9]$/.test(event.key) && !event.repeat && !event.metaKey && !event.ctrlKey && !event.altKey) collect(tiles[Number(event.key)-1]);
  });
  if (dialog.showModal) opener.hidden = false;
  opener.addEventListener('click', () => {
    closeMenu();
    message.textContent = '数字キーの1〜9でも遊べます。';
    start.textContent = 'スタート';
    time.textContent = '10';
    score.textContent = '0';
    dialog.showModal();
    start.focus({preventScroll:true});
  });
  one('[data-close-game]').addEventListener('click', () => dialog.close());
  dialog.addEventListener('close', () => {
    stopGame();
    (mobile.matches ? menu : opener).focus({preventScroll:true});
  });
  startMotion();
})();
