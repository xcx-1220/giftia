'use strict';

// The desk holds only revocable references. Manuscripts and selection history stay in the reader.
(() => {
  const panel = byId('room');
  const open = byId('open-room');
  const still = byId('room-still');
  const outfit = byId('room-look');
  try {
    const saved = localStorage.getItem('xiyin-outfit');
    if (Array.from(outfit.options).some(item => item.value === saved)) outfit.value = saved;
  } catch {}
  panel.dataset.outfit = outfit.value;
  outfit.addEventListener('change', () => {
    panel.dataset.outfit = outfit.value;
    try { localStorage.setItem('xiyin-outfit', outfit.value); } catch {}
  });
  const reduced = matchMedia('(prefers-reduced-motion: reduce)');
  const marks = ['bookmark', 'draft'];
  const motion = byId('window-art');
  const painting = byId('window-painting');
  const lip = byId('lip-sync');
  // Keep the login screen and text-only chat light. A failed load leaves the familiar cover in place.
  painting.addEventListener('load', () => { panel.dataset.painted = 'true'; });
  painting.addEventListener('error', () => {
    panel.dataset.painted = 'false';
    painting.removeAttribute('href');
  });
  function showPortrait() {
    if (!panel.hidden && !painting.hasAttribute('href')) {
      painting.setAttribute('href', painting.dataset.src);
    }
  }
  let view = null;
  let sequence = 0;
  let previous = 0;
  let quiet = false;
  let timer = null;
  let lookTimer = null;
  let energyLow = Boolean(navigator.connection?.saveData);
  let voiceFrame = 0;
  let generation = 0;
  let enabled = false;
  let inFlight = false;
  let listening = false;
  let revision = null;
  try { quiet = localStorage.getItem('xiyin-room-still') === '1'; } catch {}
  if (navigator.getBattery) {
    navigator.getBattery().then(battery => {
      function check() {
        energyLow = (!battery.charging && battery.level <= .2) || Boolean(navigator.connection?.saveData);
        syncMotion();
      }
      check();
      battery.addEventListener('levelchange', check);
      battery.addEventListener('chargingchange', check);
    }).catch(() => {});
  }

  function syncMotion() {
    const forced = reduced.matches || energyLow || shell.dataset.presence === 'text';
    const paused = panel.hidden || quiet || document.hidden || forced;
    panel.dataset.still = String(paused);
    still.disabled = forced;
    still.setAttribute('aria-pressed', String(quiet || forced));
    still.textContent = forced ? '已减少动态' : quiet ? '开启动作' : '静态';
    if (paused) silent();
  }
  function look(posture, duration=0) {
    clearTimeout(lookTimer);
    lookTimer = null;
    if (panel.hidden) return;
    panel.dataset.look = posture;
    if (duration) lookTimer = setTimeout(() => {
      lookTimer = null;
      if (!activeSpeech) gaze();
    }, duration);
  }
  function gaze() {
    look(listening ? 'listen' : view?.bookmark ? 'read' : 'rest');
  }
  function wipe() {
    view = null;
    panel.dataset.reading = 'false';
    for (const key of marks) {
      const target = byId('room-' + key);
      target.hidden = true;
      target.querySelector('b').textContent = '';
      target.querySelector('small').textContent = '';
      target.removeAttribute('title');
    }
    byId('room-phase').textContent = '汐音';
    byId('room-shelf').hidden = false;
  }
  function invalidate() {
    sequence++;
    previous = 0;
    inFlight = false;
    wipe();
    if (reader.open && !studioBox.hidden) {
      clearBooks();
      reader.close();
    }
  }
  function reset() {
    enabled = false;
    revision = null;
    silent();
    clearInterval(timer);
    clearTimeout(lookTimer);
    listening = false;
    panel.hidden = open.hidden = true;
    open.setAttribute('aria-pressed', 'false');
    shell.classList.remove('room-open');
    invalidate();
  }
  function update(allowed, latest) {
    if (!allowed) {
      if (enabled) reset();
      return;
    }
    enabled = true;
    open.hidden = false;
    if (typeof latest === 'string' && !writing && revision !== latest) {
      if (revision !== null) {
        if (reader.open && studioData && !studioBox.hidden && studioData.revision !== latest) {
          clearStudio();
          reader.close();
          byId('notice').textContent = '另一处更新了书房。重新打开即可查看。';
        }
        if (!panel.hidden && view?.revision !== latest) refresh(true);
      }
      revision = latest;
    }
  }
  async function refresh(force=false) {
    if (!isPartner || !enabled || panel.hidden || !conversation || document.hidden || !navigator.onLine) return;
    if (!force && (inFlight || Date.now()-previous < 12000)) return;
    const ticket = ++sequence;
    const token = sessionVersion;
    if (force) wipe();
    inFlight = true;
    const current = () => sequence === ticket && isPartner && token === sessionVersion && !panel.hidden;
    try {
      const info = await request('/room');
      if (!current()) return;
      const first = !view;
      view = info;
      previous = Date.now();
      byId('room-phase').textContent = view.phase;
      panel.dataset.dusk = String(view.hour < 6 || view.hour >= 18);
      panel.dataset.tired = String(view.energy < .45);
      panel.dataset.reading = String(!!view.bookmark);
      byId('room-shelf').hidden = !!(view.draft || view.bookmark);
      for (const key of marks) {
        const target = byId('room-' + key);
        target.hidden = !view[key];
        target.querySelector('b').textContent = view[key]?.title || '';
        target.querySelector('small').textContent = view[key]?.hint || '';
        target.title = view[key] ? view[key].title + ' · ' + view[key].hint : '';
      }
      if (!activeSpeech && (first || !lookTimer)) gaze();
    } catch (e) {
      if (!current()) return;
      wipe();
      if (e.status === 401 || e.status === 403) reset();
    } finally {
      if (current()) inFlight = false;
    }
  }
  function toggle() {
    if (!enabled || !isPartner) return;
    const wasNearEnd = timeline.scrollHeight - timeline.clientHeight - timeline.scrollTop < 100;
    panel.hidden = !panel.hidden;
    shell.classList.toggle('room-open', !panel.hidden);
    open.setAttribute('aria-pressed', String(!panel.hidden));
    syncMotion();
    clearInterval(timer);
    if (panel.hidden) {
      sequence++;
      inFlight = false;
      wipe();
    } else {
      showPortrait();
      refresh(true);
      timer = setInterval(refresh, 15000);
    }
    if (wasNearEnd) requestAnimationFrame(() => { timeline.scrollTop = timeline.scrollHeight; });
  }
  async function visit(key) {
    if (!enabled || !isPartner) return;
    const ref = view?.[key];
    const seal = view?.version;
    byId('open-books').click();
    await loadStudio(null, ref?.id);
    if (!studioData || !reader.open || !ref || !isPartner) return;
    if (seal !== studioData.version) {
      refresh(true);
      readerStatus.textContent = '书房有新进展，已打开当前版本。';
      return;
    }
    const card = studioBox.querySelector('[data-step="' + Number(ref.step) + '"]');
    if (card) {
      card.classList.add('marked-card');
      if (key === 'bookmark') card.querySelector('.source-page')?.setAttribute('open', '');
      card.scrollIntoView({block: 'start'});
    }
  }
  function silent() {
    generation++;
    cancelAnimationFrame(voiceFrame);
    motion.dataset.speaking = 'false';
    lip.removeAttribute('transform');
    if (!panel.hidden) gaze();
  }
  function respond(profile) {
    if (panel.hidden) return;
    const feeling = profile?.expression;
    panel.dataset.emotion = Object.hasOwn(expressionNames, feeling) ? feeling : 'calm';
    look(feeling === 'shy' ? 'aside' : feeling === 'firm' ? 'steady' : 'listen', 3600);
  }
  async function sound(job, blob, feeling) {
    if (panel.hidden || panel.dataset.still === 'true' || !job.audio || !blob?.arrayBuffer) return;
    const token = ++generation;
    const bytes = await blob.arrayBuffer().catch(() => null);
    if (!bytes || token !== generation || job !== activeSpeech || bytes.byteLength < 48) return;
    // The voice endpoint returns mono, 16-bit, 24 kHz WAV with a fixed-size header.
    const data = new DataView(bytes);
    if (data.getUint32(0) !== 0x52494646 || data.getUint32(24, true) !== 24000 ||
        data.getUint16(22, true) !== 1 || data.getUint16(34, true) !== 16 || data.getUint32(36) !== 0x64617461) return;
    const samples = new Int16Array(bytes, 44, Math.floor((bytes.byteLength - 44)/2));
    const envelope = new Float32Array(Math.ceil(samples.length / 600));
    for (let i = 0; i < envelope.length; i++) {
      let sum = 0;
      for (let j = i*600; j < Math.min(samples.length, i*600+600); j++) sum += samples[j] * samples[j];
      envelope[i] = Math.min(1, Math.sqrt(sum / 600) / 3900);
    }
    samples.fill(0);
    const player = job.audio;
    respond({expression: feeling});
    let last = -1;
    let changed = performance.now();
    function tick(now) {
      if (generation !== token || job !== activeSpeech || panel.hidden || player.ended || document.hidden) return;
      const n = Math.floor(player.currentTime * 40);
      if (last !== n) { last = n; changed = now; }
      const alive = !player.paused && !player.muted && player.volume > 0 && player.readyState >= 2 && now - changed < 85;
      const amount = alive ? envelope[n] || 0 : 0;
      motion.dataset.speaking = String(amount > .065);
      if (amount > .065) lip.setAttribute('transform', 'scale(' + (.81+amount*.21) + ',' + (.24+amount*.76) + ')');
      voiceFrame = requestAnimationFrame(tick);
    }
    voiceFrame = requestAnimationFrame(tick);
  }
  function compare(choice) {
    const row = node('article', 'choice-sample');
    const outcome = choice.assisted ? '曾有提示' : choice.selected === null ? '没有明确选择' : '独立选择';
    row.append(node('small', '', choice.date + ' · ' + (choice.scene || '选句') + ' · ' + outcome));
    choice.lines.forEach((text, index) => {
      const chosen = choice.selected === index;
      row.append(node('p', chosen ? 'picked' : '', (chosen ? '留下　' : '　　' + (index ? '乙' : '甲') + '　') + text));
    });
    if (choice.reason) row.append(node('small', '', '当时的想法　' + choice.reason));
    return row;
  }
  function choices(target, data) {
    const block = node('div', 'choice-history');
    if (data.linksAvailable) {
      block.append(button(data.links ? '暂停跨页探索' : '恢复跨页探索',
        () => loadStudio({action: 'links', allow: !data.links})));
    }
    if (data.modes?.length > 1) {
      const names = {off:'暂停记录', shadow:'只观察', active:'试着改稿'};
      const hints = {
        off:'新选稿不记录，已有经历只用于核对旧稿。聊天仍然保留。',
        shadow:'记下独立的选择和反例，暂时不用它们影响新稿。',
        active:'有了几次跨天的独立选择，汐音可以在自己的剪贴诗里试一试。'
      };
      const group = node('div', 'study-actions');
      group.setAttribute('role', 'group');
      group.setAttribute('aria-label', '选稿经历的用途');
      for (const mode of data.modes) {
        const option = button(names[mode], () => {
          if (mode !== data.reflection) loadStudio({action: 'reflection', mode});
        }, mode === data.reflection ? 'primary' : 'quiet');
        option.setAttribute('aria-pressed', String(mode === data.reflection));
        group.append(option);
      }
      block.append(node('h4', '', '选稿经历的用途'), group, node('p', 'study-hint', hints[data.reflection]));
    }
    if (data.reflection !== 'off') {
      block.append(node('p', 'study-hint', '可以拿两句稿子问她，例如「车站的开场，你会选哪句？A. 火车刚进站 B. 月台亮灯了」。同一组只算一次，有提示的选择不拿来加深偏好。'));
      for (const pattern of data.patterns || []) {
        const notes = node('div', 'choice-proof');
        notes.append(node('p', 'study-line', pattern.summary),
          node('p', 'study-hint', pattern.maybe + pattern.next),
          node('small', '', '最近核对 ' + pattern.last + ' · 后来在 ' + pattern.confirmed + ' 种新情境中复现'));
        for (const [label, refs] of [['相近的选择', pattern.evidence], ['相反的选择', pattern.against]]) {
          if (!refs.length) continue;
          notes.append(node('h4', '', label));
          for (const ref of refs) {
            const sample = data.choices.find(r => r.reference === ref);
            if (sample) notes.append(compare(sample));
          }
        }
        block.append(studyPanel(pattern.status + ' · ' + pattern.summary, notes));
      }
      if (data.choices?.length) {
        const all = node('div', '');
        for (const row of [...data.choices].reverse()) all.append(compare(row));
        block.append(studyPanel('翻看全部选稿 · ' + data.choices.length, all));
      } else block.append(node('small', '', '还没有可以回看的选稿。'));
    }
    if (data.hasChoices) {
      const erase = node('div', 'study-editor');
      erase.append(node('p', 'study-hint', '清除选稿记录和依赖它们的改稿及后续版本。单独发送的聊天和已有备份不会一并删除。'),
        button('确认清除选稿依据', () => loadStudio({action:'clear_choices', consent:true}), 'quiet danger'));
      block.append(studyPanel('清除选稿依据', erase));
    }
    if (block.childElementCount) target.append(studyPanel('汐音的取舍与读书习惯', block));
  }
  function original(card, step, data) {
    const box = node('div', 'choice-history');
    box.append(node('h4', '', '这次改动之前'), node('p', 'study-text', step.original),
      node('h4', '', '改动之后'), node('p', 'study-text', step.text));
    const sources = (data.choices || []).filter(c => step.influence?.includes(c.reference));
    const explanation = (data.patterns || []).find(p => sources.length && sources.every(c => p.evidence.includes(c.reference)));
    if (explanation) {
      box.append(node('p', 'study-line', explanation.summary),
        node('p', 'study-hint', '现在的看法 · ' + explanation.status + '。' + explanation.maybe + explanation.next));
    }
    if (sources.length) box.append(node('h4', '', '用到的选稿经历'));
    for (const sample of sources) box.append(compare(sample));
    card.append(studyPanel('这一行为什么变了', box));
  }
  function path(target, current) {
    const p = current.path;
    if (!p) return;
    const box = node('div', 'reading-trail');
    box.append(node('small', 'study-kicker', '第 ' + p.page + ' 页  /  原句'), node('blockquote', 'study-quote', p.quote),
      node('p', '', '我的读法　' + p.reading), node('p', 'trail-question', p.question));
    for (const c of p.checks) {
      const step = node('section', 'trail-step');
      step.append(node('small', '', c.at.slice(0, 10)));
      if (c.quote) {
        step.append(button('《' + c.title + '》 · 第 ' + c.page + ' 页 ↗', () => renderStudio(c.id)),
          node('blockquote', 'study-quote', c.quote));
        if (c.bridge) step.append(node('p', 'study-hint', '两页都提到了「' + c.bridge + '」。'));
      }
      step.append(node('p', '', c.reflection));
      if (c.question) step.append(node('p', 'trail-question', c.question));
      box.append(step);
    }
    if (!p.checks.length || p.state === 'paused') box.append(node('p', '', p.next));
    if (p.imagined) box.append(node('small', '', '下面的' + (p.imagined.kind === 'poem' ? '剪贴诗' : '短篇') +
      '是创作，不能拿来证明书里的事情。'));
    target.append(studyPanel('页边的问题 · ' + p.label, box, true));
  }
  open.addEventListener('click', toggle);
  still.addEventListener('click', () => {
    quiet = !quiet;
    try { localStorage.setItem('xiyin-room-still', quiet ? '1' : '0'); } catch {}
    syncMotion();
  });
  for (const key of marks) byId('room-' + key).addEventListener('click', () => visit(key));
  byId('room-shelf').addEventListener('click', () => visit('shelf'));
  reduced.addEventListener('change', syncMotion);
  window.addEventListener('online', showPortrait);
  window.addEventListener('offline', () => { invalidate(); silent(); stopReading(); });
  window.addEventListener('pagehide', () => { silent(); invalidate(); });
  document.addEventListener('visibilitychange', () => {
    syncMotion();
    if (document.hidden) { wipe(); sequence++; inFlight = false; }
    else if (!panel.hidden) refresh(true);
  });
  window.XiyinRoom = {update, reset, invalidate, refresh, choices, path, original, silent, sound, respond, syncMotion,
    listen(value) { listening = value; gaze(); },
    thinking() { look('aside', 5500); }};
})();
