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
      toggle.title = motion.matches ? '端末の設定で動きを停止中' : manuallyPaused ? 'ページの動きを再開' : 'ページの動きを止める';
      if (toggle.closest('footer')) toggle.textContent = toggle.title;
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
    if (manuallyPaused) {
      root.dataset.motion = 'paused';
      setPlayback(false);
    }
    else root.removeAttribute('data-motion');
    if (status) status.textContent = manuallyPaused ? '動きを止めました。リンクはそのまま使えます。' : '動きを再開しました。';
    startMotion();
  });
  toggle?.removeAttribute('hidden');
  motion.addEventListener('change', () => {
    if (motion.matches) setPlayback(false);
    startMotion();
  });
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
  let audio, output, song, track;
  const tone = (frequency, delay = 0) => {
    if (!output || document.hidden) return;
    const oscillator = audio.createOscillator();
    const gain = audio.createGain();
    const at = audio.currentTime + delay;
    oscillator.frequency.value = frequency;
    oscillator.type = 'triangle';
    gain.gain.setValueAtTime(.0001, at);
    gain.gain.exponentialRampToValueAtTime(.12, at + .01);
    gain.gain.exponentialRampToValueAtTime(.0001, at + .18);
    oscillator.connect(gain).connect(output);
    oscillator.start(at);
    oscillator.stop(at + .2);
  };
  async function loadSong() {
    const request = new AbortController();
    const timeout = setTimeout(() => request.abort(), 15000);
    let data;
    try {
      const response = await fetch('/audio/color-hop.mp3', {signal: request.signal});
      if (!response.ok) throw new Error();
      data = await response.arrayBuffer();
    } finally {
      clearTimeout(timeout);
    }
    if (!data.byteLength) throw new Error();
    const buffer = await audio.decodeAudioData(data);
    if (buffer.duration < 60.24) throw new Error();
    return buffer;
  }
  async function playSong(channel) {
    try {
      // Share an in-flight download, but only the latest ON may start a loop.
      song ??= loadSong().catch(error => { song = null; throw error; });
      const buffer = await song;
      if (output !== channel) return;
      const volume = audio.createGain();
      volume.gain.setValueAtTime(0, audio.currentTime);
      volume.gain.linearRampToValueAtTime(.29, audio.currentTime + .09);
      track = audio.createBufferSource();
      track.buffer = buffer;
      track.loop = true;
      // Color Hop! 32 bars at 128 BPM. Skip the circular padding at both ends.
      track.loopStart = .24;
      track.loopEnd = 60.24;
      track.connect(volume).connect(channel);
      track.start(0, track.loopStart);
    } catch {
      if (output === channel) status.textContent = 'BGMを読み込めませんでした。効果音だけで続けます。';
    }
  }
  if (window.AudioContext) {
    sound.hidden = false;
    let startedFor, enabled = true;
    const displaySound = () => {
      sound.setAttribute('aria-pressed', String(enabled));
      sound.querySelector('span').textContent = enabled ? 'ON' : 'OFF';
    };
    const stopSound = () => {
      enabled = false;
      startedFor = null;
      output?.disconnect();
      output = null;
      track?.stop();
      track = null;
      displaySound();
      audio?.suspend().catch(() => {});
    };
    const failed = () => {
      stopSound();
      status.textContent = 'この環境では音を再生できません。';
    };
    const resume = async channel => {
      try {
        await audio.resume();
        // A blocked context may resume on the same tap as a pending request.
        if (channel === output && audio.state === 'running' && !document.hidden &&
            channel.gain.value && startedFor !== channel) {
          startedFor = channel;
          playSong(channel);
        }
      } catch (error) {
        if (error.name !== 'NotAllowedError' && output === channel && !document.hidden) failed();
      }
    };
    const startSound = feedback => {
      try {
        enabled = true;
        audio ??= new AudioContext();
        output = audio.createGain();
        output.connect(audio.destination);
        displaySound();
        status.textContent = '';
        if (!document.hidden) resume(output);
        if (feedback) { tone(523); tone(784, .09); }
      } catch { failed(); }
    };
    sound.addEventListener('click', () => enabled ? stopSound() : startSound(true));
    // On iOS, call resume directly inside a user gesture. A tap on mute
    // must never unlock the default soundtrack on its way to turning it off.
    const unlock = event => {
      if (!enabled || document.hidden || sound.contains(event.target)) return;
      if (!output) startSound(false);
      else if (audio.state !== 'running') resume(output);
    };
    for (const type of ['touchend', 'click', 'keydown']) document.addEventListener(type, unlock, true);
    const pause = () => {
      if (!output) return;
      output.gain.value = 0;
      audio.suspend().catch(() => {});
    };
    const restore = () => {
      if (!output || document.hidden) return;
      output.gain.value = 1;
      resume(output);
    };
    document.addEventListener('visibilitychange', () => document.hidden ? pause() : restore());
    window.addEventListener('pagehide', pause);
    window.addEventListener('pageshow', restore);
    // Check autoplay without opening the physical audio device on a blocked page.
    // The real context is created immediately when allowed, or on the first gesture.
    try {
      const probe = 'setSinkId' in AudioContext.prototype && new AudioContext({sinkId:{type:'none'}});
      const allowed = !probe || probe.state === 'running';
      if (probe) probe.close().catch(() => {});
      if (allowed) startSound(false);
    } catch { startSound(false); }
  }

  const stage = one('.stage');
  const swatches = [...document.querySelectorAll('[data-color]')];
  const poke = one('.poke');
  const dice = one('[data-surprise]');
  const player = one('[data-color-play]');
  const dialog = one('dialog');
  let skin = 0;
  let taps = 0;
  let happyTimer, lookFrame, lookReset;
  const portraits = [...document.querySelectorAll('.portrait img, .profile-mark, .game-icon, .game-face')];
  const original = portraits[0]?.getAttribute('src');
  const favicon = one('link[rel="icon"]');
  const initialIcon = favicon?.getAttribute('href');
  const browserColor = one('meta[name="theme-color"]');
  const initialColor = browserColor?.content;
  const variants = new Map();
  let artwork, decoded;

  // Some browsers defer toBlob until an idle frame. Don't wait for the next
  // play interval with the previous portrait showing on a busy tab.
  async function portraitBlob(canvas) {
    const blob = await new Promise(resolve => {
      const fallback = setTimeout(() => resolve(null), 350);
      canvas.toBlob(value => {
        clearTimeout(fallback);
        resolve(value);
      });
    });
    if (blob) return blob;
    const png = atob(canvas.toDataURL().split(',')[1]);
    const bytes = new Uint8Array(png.length);
    for (let i = 0; i < bytes.length; i++) bytes[i] = png.charCodeAt(i);
    return new Blob([bytes], {type:'image/png'});
  }

  // Always sample the original. Only the green part of the drawing changes hue.
  async function tintPortrait(index) {
    if (!artwork) {
      artwork = new Image();
      artwork.src = original;
      decoded = artwork.decode().catch(error => {
        artwork = null;
        throw error;
      });
    }
    await decoded;
    const canvas = document.createElement('canvas');
    const size = Math.min(artwork.naturalWidth, 1000);
    canvas.width = canvas.height = size;
    const ctx = canvas.getContext('2d', {willReadFrequently:true});
    ctx.fillStyle = getComputedStyle(swatches[index].firstElementChild).backgroundColor;
    ctx.fillRect(0,0,1,1);
    const rgb = [...ctx.getImageData(0,0,1,1).data].slice(0,3);
    // The lightest green in the source already contains about 92 levels of grey.
    const peak = Math.max(...rgb);
    const [red,green,blue] = rgb.map(value => clamp((value-92)/(peak-92),0,1));
    ctx.drawImage(artwork,0,0,size,size);
    const pixels = ctx.getImageData(0,0,size,size);
    const p = pixels.data;
    for (let i=0; i<p.length; i+=4) {
      const r = p[i], g = p[i+1], b = p[i+2];
      if (g <= Math.max(r,b)+6) continue;
      const grey = (r+b)/2, chroma = g-grey;
      p[i] = grey + chroma*red;
      p[i+1] = grey + chroma*green;
      p[i+2] = grey + chroma*blue;
    }
    ctx.putImageData(pixels,0,0);
    const blob = await portraitBlob(canvas);
    const icon = document.createElement('canvas');
    icon.width = icon.height = 64;
    icon.getContext('2d').drawImage(canvas,0,0,64,64);
    const tab = icon.toDataURL();
    canvas.width = canvas.height = 0;
    return { portrait:URL.createObjectURL(blob), tab };
  }
  async function syncPortrait(index) {
    if (!original) return;
    let portrait = original, tab = initialIcon;
    if (index) {
      // At most four variants, generated only on demand and shared by all sizes.
      if (!variants.has(index)) variants.set(index, tintPortrait(index));
      try {
        ({portrait,tab} = await variants.get(index));
      } catch {
        variants.delete(index);
      }
    }
    if (index !== skin) return;
    for (const img of portraits) img.src = portrait;
    if (favicon && tab) favicon.href = tab;
  }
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
      dot.style.background = ['var(--heart)','var(--highlight)','var(--sticker)','var(--shade)','var(--skin)'][i%5];
      host.append(dot);
      const effect = dot.animate([
        {transform:'scale(.2)', opacity:0},
        {opacity:1, offset:.25},
        {transform:`translate(${Math.cos(angle)*r}px,${Math.sin(angle)*r}px) rotate(270deg)`, opacity:0}
      ], {duration:630, easing:'ease-out'});
      effect.onfinish = effect.oncancel = () => dot.remove();
    }
  }
  function recolor(index, surprise = false, automatic = false) {
    if (!automatic && playing) setPlayback(false);
    skin = index;
    root.dataset.skin = String(index);
    if (browserColor) browserColor.content = index ? getComputedStyle(root).getPropertyValue('--tint').trim() : initialColor;
    syncPortrait(index);
    swatches.forEach((chip,i) => chip.setAttribute('aria-pressed', String(i === index)));
    if (!automatic) {
      status.textContent = 'ページの色を' + swatches[index].getAttribute('aria-label') + 'に変えました。';
      tone([523,587,659,784,880][index]);
    }
    if (reduced()) return;
    clearTimeout(happyTimer);
    stage.dataset.happy = '';
    happyTimer = setTimeout(() => stage.removeAttribute('data-happy'), 580);
    if (surprise) {
      burst(stage, 26);
      tone(1046,.12);
    }
  }
  const randomSkin = () => (skin + 1 + Math.floor(Math.random() * (swatches.length - 1))) % swatches.length;
  let playing = false, colorTimer;
  function scheduleColors() {
    clearTimeout(colorTimer);
    if (!playing || document.hidden || dialog.open) return;
    colorTimer = setTimeout(() => {
      if (!playing || document.hidden || dialog.open) return;
      recolor(randomSkin(), false, true);
      scheduleColors();
    }, 3000);
  }
  function setPlayback(enabled) {
    if (!player) return;
    playing = enabled;
    player.setAttribute('aria-pressed', String(playing));
    player.title = playing ? 'カメレオンの色を一時停止' : 'カメレオンの色をランダムに再生';
    player.setAttribute('aria-label', player.title);
    scheduleColors();
  }
  if (player) {
    setPlayback(false);
    player.hidden = false;
    player.addEventListener('click', () => {
      setPlayback(!playing);
      if (playing) recolor(randomSkin(), false, true);
      status.textContent = playing ? '3秒ごとにカメレオンの色が変わります。' : 'この色で止めました。';
    });
    document.addEventListener('visibilitychange', scheduleColors);
    window.addEventListener('pagehide', () => clearTimeout(colorTimer));
    window.addEventListener('pageshow', scheduleColors);
  }
  swatches.forEach((chip,i) => chip.addEventListener('click', () => recolor(i)));
  poke.addEventListener('click', () => recolor((skin+1)%swatches.length, ++taps%5===0));
  dice.addEventListener('click', () => {
    recolor(randomSkin(), true);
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

  const opener = one('[data-open-game]');
  const start = one('.start');
  const tiles = [...dialog.querySelectorAll('[data-tile]')];
  const message = one('[data-message]');
  const score = one('[data-score]');
  const time = one('[data-time]');
  const high = one('[data-high]');
  const face = dialog.querySelector('.game-face');
  // Reuse the original key so the new target keeps the existing 10-second record.
  const bestKey = 'chameleon-home.stars.v1';
  let target, clock, endAt, points;
  try { high.textContent = String(Number(localStorage.getItem(bestKey)) || 0); } catch { /* private browsing */ }
  function setTarget(next) {
    target?.classList.remove('lit');
    target = next;
    target?.classList.add('lit');
    if (face) (target || tiles[4]).append(face);
    tiles.forEach((tile,i) => tile.setAttribute('aria-label', (i+1) + '番' + (tile === target ? 'のカメレオンJP' : '')));
  }
  function nextTarget() {
    const pool = tiles.filter(tile => tile !== target);
    setTarget(pool[Math.floor(Math.random()*pool.length)]);
    message.textContent = target.dataset.tile + '番にカメレオンJP！';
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
    message.textContent = (record ? '新記録！' : 'タイムアップ！') + ' ' + points + '回タップしたよ。';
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
    nextTarget();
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
    nextTarget();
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
    scheduleColors();
    start.focus({preventScroll:true});
  });
  one('[data-close-game]').addEventListener('click', () => dialog.close());
  dialog.addEventListener('close', () => {
    stopGame();
    scheduleColors();
    (mobile.matches ? menu : opener).focus({preventScroll:true});
  });
  startMotion();
})();
