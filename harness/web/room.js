'use strict';

// The desk holds only revocable references. Manuscripts and selection history stay in the reader.
(() => {
  const panel = byId('room');
  const open = byId('open-room');
  const still = byId('room-still');
  const outfit = byId('room-look');
  const weather = byId('room-weather');
  const companion = byId('open-companion');
  const focus = byId('room-focus');
  const leave = byId('room-leave');
  const smallWindow = byId('room-pip');
  const clock = byId('room-clock');
  const reduced = matchMedia('(prefers-reduced-motion: reduce)');
  const marks = ['project', 'bookmark', 'draft'];
  const seasons = {spring:'春', summer:'夏', autumn:'秋', winter:'冬'};
  const accents = {spring:'petals', summer:'fireflies', autumn:'leaves', winter:'snow'};
  const activities = {read:'read', write:'write', think:'aside', rest:'rest', play:'aside', sort:'read',
    compose:'write', weave:'read', solve:'read'};
  const practicing = {compose:'melody',weave:'weave',solve:'nonogram'};
  const motion = byId('window-art');
  const painting = byId('window-painting');
  const portrait = window.XiyinWindowMotion?.create(motion);
  // Keep the login screen and text-only chat light. A failed load leaves the familiar cover in place.
  painting.addEventListener('load', () => { panel.dataset.painted = 'true'; pose(); updateSmallWindow(); });
  painting.addEventListener('error', () => {
    panel.dataset.painted = 'false';
    painting.removeAttribute('href');
    pose();
    updateSmallWindow();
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
  let energyLow = false;
  let inView = true;
  let thinkingTimer = null;
  let openPage = null;
  let openDraft = null;
  let enabled = false;
  let inFlight = false;
  let recheck = false;
  let listening = false;
  let revision = null;
  let together = false;
  let walking = false;
  let restore = null;
  let clockTimer = null;
  let floating = null;
  const house = window.XiyinDesk?.create(enterDesk, exitDesk, visit, () => refresh(true));
  for (const [control, key] of [[outfit, 'xiyin-outfit'], [weather, 'xiyin-window-weather']]) {
    try {
      const saved = localStorage.getItem(key);
      if (Array.from(control.options).some(item => item.value === saved)) control.value = saved;
    } catch {}
    control.addEventListener('change', () => {
      try { localStorage.setItem(key, control.value); } catch {}
      decorate();
    });
  }
  decorate();
  try { quiet = localStorage.getItem('xiyin-room-still') === '1'; } catch {}
  if (navigator.getBattery) {
    navigator.getBattery().then(battery => {
      function check() {
        energyLow = !battery.charging && battery.level <= .2;
        syncMotion();
      }
      check();
      battery.addEventListener('levelchange', check);
      battery.addEventListener('chargingchange', check);
    }).catch(() => {});
  }
  navigator.connection?.addEventListener?.('change',syncMotion);
  if ('IntersectionObserver' in window) {
    new IntersectionObserver(([entry]) => {
      if (inView === entry.isIntersecting) return;
      inView = entry.isIntersecting;
      syncMotion();
    }).observe(panel);
  }
  // A modal book does not change intersection or document visibility. A reader
  // can spend an hour on a page, so also rest the portrait behind the book.
  new MutationObserver(() => {
    if (!panel.hidden) syncMotion();
  }).observe(reader, {attributes:true, attributeFilter:['open']});

  function syncMotion() {
    const forced = reduced.matches || energyLow || navigator.connection?.saveData || shell.dataset.presence === 'text';
    const paused = panel.hidden || reader.open || !inView || quiet || document.hidden || forced;
    panel.dataset.still = String(paused);
    still.disabled = forced;
    still.setAttribute('aria-pressed', String(quiet || forced));
    still.textContent = forced ? '已减少动态' : quiet ? '开启动作' : '静态';
    pose();
    updateSmallWindow();
  }
  function pose() {
    const d = panel.dataset;
    const active = Boolean(view && !panel.hidden && d.painted === 'true' && d.still === 'false' && !document.hidden);
    const resume = active && motion.dataset.active !== 'true' && activeSpeech?.clip;
    if (resume && !activeSpeech.held) {
      d.emotion = Object.hasOwn(expressionNames, resume.feeling) ? resume.feeling : 'calm';
      d.look = expressionLook(resume.feeling);
    }
    // A temporary finger mark is tied to the actual sheet, not a title, a
    // pinned thumbnail or an elapsed timer. It is never a new book progress.
    const work = view?.project;
    const sheet = d.activity === 'read' ? view?.bookmark : d.activity === 'write' ? view?.draft :
      work?.id && work.kind && work.kind === practicing[d.activity] && work.id === view.trail?.id &&
      work.number === view.trail.number && !['joint','gift'].includes(work.variant) ? view.trail : null;
    const place = sheet?.id && (sheet.step != null || sheet.number) ?
      [d.activity,sheet.id,sheet.step ?? sheet.number].join('/') : null;
    portrait?.set({active, place, look:d.look, activity:d.activity, feeling:d.emotion, tired:d.tired === 'true'});
    if (resume) portrait?.speak(activeSpeech.audio,resume.blob);
    if (!view || !d.look || d.painted !== 'true' || !inView) return;
    // Once per actual bookmark/draft in this view. Re-polling the same page, changing
    // clothes, or allowing motion again must not imply that she has written another line.
    const page = view.bookmark && view.bookmark.id + '/' + view.bookmark.step;
    const draft = view.draft && view.draft.id + '/' + view.draft.step;
    if (d.activity === 'read' && d.look === 'read' && page !== openPage && page) {
      openPage = page;
      if (active) portrait?.page();
    }
    if (d.activity === 'write' && d.look === 'write' && d.object === 'pencil' && draft !== openDraft && draft) {
      openDraft = draft;
      if (active) portrait?.write();
    }
  }
  function look(posture, duration=0) {
    clearTimeout(thinkingTimer);
    clearTimeout(lookTimer);
    thinkingTimer = lookTimer = null;
    if (panel.hidden) return;
    panel.dataset.look = posture;
    pose();
    updateSmallWindow();
    if (duration) lookTimer = setTimeout(() => {
      lookTimer = null;
      if (!activeSpeech) gaze();
    }, duration);
  }
  function gaze() {
    panel.dataset.emotion = 'calm';
    const work = panel.dataset.activity;
    look(listening ? 'listen' : (activities[work] || (view?.bookmark ? 'read' : 'rest')));
  }
  function decorate(background) {
    const desk = (background || view)?.desk;
    const season = Object.hasOwn(seasons, desk?.season) ? desk.season : '';
    const chosen = ['tide', 'spring', 'night'].includes(desk?.outfit) ? desk.outfit : 'tide';
    panel.dataset.outfit = outfit.value === 'auto' ? chosen : outfit.value;
    panel.dataset.season = season;
    panel.dataset.weather = weather.value === 'auto' ? (accents[season] || 'clear') : weather.value;
    panel.dataset.activity = Object.hasOwn(activities, desk?.activity) ? desk.activity : '';
    panel.dataset.object = ['leaf','pencil','ticket','riddle','score','cloth','grid'].includes(desk?.object) ? desk.object : 'none';
    const hour = (background || view)?.hour;
    panel.dataset.dusk = String(hour < 6 || hour >= 18);
    panel.dataset.light = hour < 6 || hour >= 19 ? 'night' : hour < 10 ? 'dawn' : hour < 16 ? 'day' : 'dusk';
    panel.dataset.tired = String(view?.energy < .45);
    panel.dataset.reading = String(!!view?.bookmark);
    const label = desk?.label || view?.phase;
    byId('room-phase').textContent = label || '汐音';
    byId('room-activity').textContent = label ? '汐音  ·  ' + label : '窗边的汐音';
    byId('room-season').textContent = seasons[season] || '';
    focus.title = [view?.phase, '安静陪伴'].filter(Boolean).join(' · ');
    updateSmallWindow();
  }
  function showMarks() {
    house?.display(walking ? view : null);
    window.XiyinWorkshop?.room(together ? null : view?.project);
    let count = 0;
    for (const key of marks) {
      const ref = together ? null : view?.[key];
      const target = byId('room-' + key);
      target.hidden = !ref;
      target.querySelector('b').textContent = ref?.title || '';
      target.querySelector('small').textContent = ref?.hint || '';
      if (key === 'project') window.XiyinWorkshop?.caption(target,ref);
      if (ref) {
        count++;
        target.title = [ref.title, target.querySelector('small').textContent].filter(Boolean).join(' · ');
        target.setAttribute('aria-label', ({project:'项目', bookmark:'书签', draft:'手稿'})[key] + '，' + target.title);
      } else {
        target.removeAttribute('title');
        target.removeAttribute('aria-label');
      }
    }
    panel.dataset.marks = String(count);
    byId('room-shelf').hidden = together || count !== 0;
  }
  function wipe(keepSky=false, keepAttention=false) {
    const sky = keepSky && view && {hour:view.hour, desk:{season:view.desk?.season, outfit:view.desk?.outfit}};
    view = null;
    if (!keepAttention) {
      clearTimeout(thinkingTimer);
      clearTimeout(lookTimer);
      thinkingTimer = lookTimer = null;
      panel.dataset.emotion = 'calm';
      panel.dataset.look = 'rest';
      pose();
    }
    decorate(sky);
    showMarks();
  }
  function invalidate() {
    openPage = openDraft = null;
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
    exitCompanion(false);
    exitDesk(false);
    house?.enable(false);
    silent();
    clearInterval(timer);
    clearTimeout(lookTimer);
    clearTimeout(thinkingTimer);
    listening = false;
    panel.hidden = open.hidden = companion.hidden = true;
    open.setAttribute('aria-pressed', 'false');
    shell.classList.remove('room-open');
    invalidate();
  }
  function update(allowed, latest) {
    recheck = false;
    if (!allowed) {
      if (enabled) reset();
      return;
    }
    enabled = true;
    house?.enable(true);
    open.hidden = companion.hidden = false;
    // Returning to a tab must not flash a withdrawn page before the next authenticated state.
    const check = !document.hidden && !writing && reader.hasAttribute('data-checking');
    if (typeof latest === 'string' && !writing && (revision !== latest || check)) {
      if (reader.open && !studioBox.hidden && (check || studioData) && studioData?.revision !== latest) {
        clearStudio();
        reader.close();
        byId('notice').textContent = '另一处更新了书房。重新打开即可查看。';
      }
      if (revision !== null && revision !== latest && !panel.hidden && view?.revision !== latest) refresh(true);
      revision = latest;
    }
    if (check) reader.removeAttribute('data-checking');
    if (!panel.hidden && !view && !inFlight && !previous) refresh();
  }
  async function refresh(force=false) {
    const valid = isPartner && enabled && !recheck && !panel.hidden && conversation && !document.hidden &&
      navigator.onLine && shell.dataset.offline !== 'true';
    // A desk refresh can revoke a project. Clear it immediately without cutting off
    // the separate, still valid response and its mouth movements mid-sentence.
    if (force) wipe(false,valid && (activeSpeech || lookTimer || thinkingTimer || listening));
    if (!valid) return;
    if (!force && (inFlight || Date.now()-previous < 12000)) return;
    const ticket = ++sequence;
    const token = sessionVersion;
    inFlight = true;
    const current = () => sequence === ticket && isPartner && token === sessionVersion && !panel.hidden &&
      !document.hidden && navigator.onLine && shell.dataset.offline !== 'true';
    try {
      const info = await request('/room', {signal:AbortSignal.timeout(15000)});
      if (!current()) return;
      view = info;
      previous = Date.now();
      decorate();
      showMarks();
      if (!activeSpeech && !lookTimer && !thinkingTimer) gaze();
      else pose();
    } catch (e) {
      if (!current()) return;
      previous = Date.now();
      wipe();
      if (e.status === 401 || e.status === 403) reset();
      else house?.unavailable();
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
      previous = 0;
      inFlight = false;
      wipe();
    } else {
      showPortrait();
      refresh(true);
      timer = setInterval(refresh, 15000);
    }
    if (wasNearEnd) requestAnimationFrame(() => { timeline.scrollTop = timeline.scrollHeight; });
  }
  function tickClock() {
    clearTimeout(clockTimer);
    if (!together || (document.hidden && (!floating || floating.closed))) return;
    const now = new Date();
    const local = [now.getHours(), now.getMinutes()].map(n => String(n).padStart(2, '0')).join(':');
    clock.textContent = clock.dateTime = local;
    byId('room-day').textContent = now.toLocaleDateString('zh-CN', {month:'long', day:'numeric'}) +
      '  ·  ' + now.toLocaleDateString('zh-CN', {weekday:'short'});
    updateSmallWindow();
    clockTimer = setTimeout(tickClock, 60000 - now.getTime() % 60000);
  }
  function expand(inside) {
    if (walking || together || !isPartner || !enabled || document.hidden ||
        document.querySelector('dialog[open]') || document.body.hasAttribute('data-rechecking')) return false;
    restore = {room:!panel.hidden, scroll:timeline.scrollTop, end:isNearLatest(),
      trigger:options.hidden ? document.activeElement : byId('more')};
    walking = inside;
    together = !inside;
    pendingReading = null;
    window.XiyinMic?.close();
    stopReading();
    showOptions(false);
    setDock(false);
    if (panel.hidden) toggle();
    showMarks();
    focus.hidden = true;
    return true;
  }
  function restoreChat(resume) {
    focus.hidden = false;
    const back = restore;
    restore = null;
    if (!resume || !isPartner || !enabled) return;
    if (!back.room && !panel.hidden) toggle();
    else showMarks();
    timeline.scrollTop = back.end ? timeline.scrollHeight : back.scroll;
    const target = back.trigger !== document.body && back.trigger?.getClientRects().length ?
      back.trigger : back.room ? focus : byId('more');
    target.focus({preventScroll:true});
  }
  function enterDesk() {
    if (!house || !expand(true)) return;
    shell.classList.add('desk-open');
    house.open(view);
    if (!view && !inFlight) refresh(true);
  }
  function exitDesk(resume=true) {
    if (!walking) return;
    walking = false;
    house.close();
    shell.classList.remove('desk-open');
    restoreChat(resume);
  }
  function enterCompanion() {
    if (!expand(false)) return;
    leave.hidden = byId('room-quiet').hidden = false;
    smallWindow.hidden = typeof window.documentPictureInPicture?.requestWindow !== 'function';
    shell.classList.add('companion-open');
    tickClock();
    leave.focus({preventScroll:true});
  }
  function exitCompanion(resume=true) {
    if (!together) return;
    together = false;
    portrait?.mirror(null);
    clearTimeout(clockTimer);
    if (floating && !floating.closed) floating.close();
    floating = null;
    smallWindow.setAttribute('aria-pressed', 'false');
    smallWindow.hidden = leave.hidden = byId('room-quiet').hidden = true;
    byId('room-status').textContent = '';
    shell.classList.remove('companion-open');
    restoreChat(resume);
  }
  // The picture-in-picture document contains only the artwork and a clock. No reader, login,
  // transcript, microphone, links to projects or copy of the app's scripts enters that document.
  function updateSmallWindow() {
    if (!floating || floating.closed) return;
    const scene = floating.document.querySelector('.floating-window');
    if (!scene) return;
    for (const key of ['outfit','light','dusk','weather','still','look','activity','object','tired']) {
      scene.dataset[key] = panel.dataset[key] || '';
    }
    scene.querySelector('time').textContent = clock.textContent;
    scene.querySelector('time').dateTime = clock.dateTime;
    scene.querySelector('span').textContent = byId('room-activity').textContent;
  }
  async function toggleSmallWindow() {
    if (!together || !isPartner || !enabled || smallWindow.disabled) return;
    if (floating && !floating.closed) { floating.close(); return; }
    const who = sessionVersion;
    smallWindow.disabled = true;
    byId('room-status').textContent = '';
    try {
      const child = await window.documentPictureInPicture.requestWindow({width:340, height:460});
      if (!together || !isPartner || who !== sessionVersion) { child.close(); return; }
      floating = child;
      const doc = child.document;
      doc.title = '汐音 · 窗边';
      doc.documentElement.lang = 'zh-CN';
      const css = doc.createElement('link');
      css.rel = 'stylesheet';
      css.href = new URL('/room.css', location.href).href;
      css.addEventListener('error', () => {
        if (child !== floating) return;
        child.close();
        byId('room-status').textContent = '小窗没能打开，等连接稳定后再试。';
      });
      doc.head.append(css);
      doc.body.className = 'floating-body';
      const scene = node('section', 'window-seat floating-window');
      const badge = node('div', 'floating-badge');
      badge.append(node('time'), node('span'));
      scene.append(byId('room-drawing').cloneNode(true), badge);
      scene.querySelector('#book-keepsake')?.remove();
      const art = scene.querySelector('#window-painting');
      art.addEventListener('load', () => { scene.dataset.painted = 'true'; });
      art.addEventListener('error', () => { scene.dataset.painted = 'false'; });
      art.setAttribute('href', art.dataset.src);
      doc.body.replaceChildren(scene);
      portrait?.mirror(scene.querySelector('#window-art'));
      tickClock();
      smallWindow.setAttribute('aria-pressed', 'true');
      child.addEventListener('pagehide', () => {
        if (child !== floating) return;
        portrait?.mirror(null);
        floating = null;
        smallWindow.setAttribute('aria-pressed', 'false');
      }, {once:true});
    } catch {
      if (together && who === sessionVersion) byId('room-status').textContent = '这里暂时不能打开小窗，可以留在这一页。';
    } finally {
      smallWindow.disabled = false;
    }
  }
  async function visit(key, index=0) {
    if (!enabled || !isPartner || together || reader.open || panel.hidden || document.hidden ||
        !navigator.onLine || document.body.hasAttribute('data-rechecking')) return;
    const list = key === 'shelf' || key === 'collection';
    const ref = list ? null : key === 'book' ? view?.shelf?.[index] : view?.[key];
    const seal = view?.version;
    if (!list && !ref) return;
    window.XiyinMic?.close();
    byId('reading-tabs').hidden = false;
    clearStudio();
    reader.showModal();
    let aim = ref?.id;
    if (['project','trail','keepsake'].includes(key)) {
      aim = {projectId:ref.id,number:ref.number,seal,
        duet:key === 'project' && !ref.pinned && ['joint','gift'].includes(ref.variant) ? ref.variant : null};
    }
    if (key === 'book') aim = {bookId:ref.id, page:ref.myPage || 1, seal};
    if (key === 'inquiry') aim = {inquiry:{id:ref.id,at:ref.at},seal};
    await loadStudio(null, aim);
    if (key === 'collection' && isPartner && studioData) house?.findCollection();
    if (!studioData || !reader.open || !ref || !isPartner) return;
    if (seal !== studioData.version || (key === 'inquiry' && !studioBox.querySelector('.inquiry-paper'))) {
      refresh(true);
      readerStatus.textContent = '书房有新进展，已打开当前版本。';
      return;
    }
    if (!['draft','bookmark'].includes(key)) {
      if (key === 'trail') house?.findTrail();
      if (key === 'keepsake') house?.findFrame();
      return;
    }
    const card = studioBox.querySelector('[data-step="' + Number(ref.step) + '"]');
    if (card) {
      const later = card.closest('.later-notes');
      if (later) {
        const title = later.querySelector('summary');
        title.focus({preventScroll:true});
        title.scrollIntoView({block:'center'});
        return;
      }
      card.classList.add('marked-card');
      if (key === 'bookmark') card.querySelector('.source-page')?.setAttribute('open', '');
      card.scrollIntoView({block: 'start'});
    }
  }
  function silent(ended=false) {
    portrait?.release();
    if (panel.hidden) return;
    if (ended && !listening && view && !document.hidden && !together) {
      const linger = {quiet:410,firm:580,bright:730,tender:1140,shy:860,thoughtful:920,curious:810};
      look(panel.dataset.look,linger[panel.dataset.emotion] || 670);
    } else gaze();
  }
  function thinking() {
    if (panel.hidden) return;
    panel.dataset.emotion = 'calm';
    look('listen');
    thinkingTimer = setTimeout(() => {
      thinkingTimer = null;
      if (!listening && !activeSpeech && !panel.hidden) look('aside', 4800);
    }, 720);
  }
  const expressionLook = feeling => feeling === 'shy' ? 'aside' : feeling === 'firm' ? 'steady' : 'listen';
  function respond(profile, longer) {
    if (panel.hidden) return;
    const feeling = profile?.expression;
    panel.dataset.emotion = Object.hasOwn(expressionNames, feeling) ? feeling : 'calm';
    const stay = {quiet:2280,firm:2690,bright:3060,tender:4000,shy:3380,thoughtful:3760,curious:3140};
    const sustained = typeof longer === 'boolean' && portrait?.answer?.(longer);
    look(expressionLook(feeling), sustained ? 6700 : stay[panel.dataset.emotion] || 3100);
    portrait?.gesture(profile?.gesture);
  }
  function sound(job) {
    if (panel.hidden || job !== activeSpeech || !job.audio || !job.clip) return;
    respond({expression:job.clip.feeling});
    portrait?.speak(job.audio, job.clip.blob);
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
      const names = {off:'暂停记录', shadow:'只观察', active:'用于聊天和改稿'};
      const hints = {
        off:'暂停记录新选择和相处习惯。保留聊天和旧依据，暂时隐藏依赖这些习惯的小项目。',
        shadow:'记下新选择和相处习惯，暂时不用在聊天或新稿里。依赖这些习惯的小项目也会隐藏。',
        active:'相处久了，汐音会记得一起用过的说法，也会把喜欢的写法带进自己的作品。'
      };
      const group = node('div', 'study-actions');
      group.setAttribute('role', 'group');
      const heading = '选稿和相处习惯';
      group.setAttribute('aria-label', heading);
      for (const mode of data.modes) {
        const option = button(names[mode], () => {
          if (mode !== data.reflection) loadStudio({action: 'reflection', mode});
        }, mode === data.reflection ? 'primary' : 'quiet');
        option.setAttribute('aria-pressed', String(mode === data.reflection));
        group.append(option);
      }
      block.append(node('h4', '', heading), group, node('p', 'study-hint', hints[data.reflection]));
      block.append(node('p', 'study-hint', '想停用一个暗号，可以直接跟汐音说「以后不要叫……了」，把省略号换成那个词。'));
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
    // A link on an early page can cite a later chapter of another book.
    const ahead = (book, page) => book?.reading?.canAuthor === false && page > book.reading.partner;
    const future = ahead(current,p.page) ||
      p.checks.some(c => ahead(studioData.items.find(it => it.id === c.id),c.page));
    target.append(studyPanel('页边的问题 · ' + (future ? '涉及未读页' : p.label), box, !future));
  }
  function shared(data) {
    if (data.projectsEnabled !== true || data.projectsPaused || !Array.isArray(data.projects)) return [];
    return data.projects.filter(item => window.XiyinWorkshop?.permitted(item, data) !== false);
  }
  function projects(target, data) {
    if (typeof data.projectsEnabled !== 'boolean') return; // Older studios have no project controls.
    const group = node('section', 'projects');
    const bar = node('div', 'study-bar');
    const title = node('h3', '', '汐音的小项目');
    const off = !data.projectsEnabled;
    const control = button(off ? '恢复探索' : '暂停探索', () => {
      if (studioData === data && group.isConnected) loadStudio({action:'projects', allow:off});
    }, 'quiet project-toggle');
    control.id = 'project-toggle';
    bar.append(title, control);
    group.append(bar);
    window.XiyinWorkshop?.controls(group, data);
    const rows = shared(data);
    if (house) house.suggestions(group,data,rows);
    else if (data.keepsakesEnabled === true) {
      // A failed decorative asset must never take away the ability to revoke.
      const plain = node('div','study-editor');
      const held = data.keepsake;
      const valid = () => studioData === data && plain.isConnected && !document.hidden &&
        !studioBox.inert && !reader.hasAttribute('data-checking') && navigator.onLine;
      plain.append(node('p','study-hint','房间暂时打不开。仍可在这里收起展示，原稿会保留。'));
      if (held) plain.append(button('收起《' + held.title + '》第 ' + held.number + ' 稿', () => {
        if (valid()) loadStudio({action:'keepsake',id:held.id,number:held.number,allow:false});
      },'quiet unframe'));
      plain.append(button('关闭纪念角', () => {
        if (valid()) loadStudio({action:'keepsakes',allow:false});
      }));
      group.append(studyPanel('纪念角',plain));
    }
    if (!rows.length) {
      const hint = off ? '小项目已暂停。已有进展仍会保留，恢复后可以继续看。' : data.projectsPaused ?
        '小项目暂时歇会儿。可以在聊天里恢复暂停的项目、日常或阅读。' :
        '她偶尔会从读过的书页里摘句、出谜，或试着写一段故事。等她愿意分享时，就能在这里看到。';
      group.append(node('p', 'study-hint', hint));
    } else {
      const more = node('div', 'project-more');
      const kinds = new Set();
      rows.forEach((item, index) => {
        const link = button('', () => renderStudio({projectId:item.id}), 'project-link');
        const label = node('span', 'project-label', item.status);
        const detail = node('span', 'project-summary');
        detail.append(node('strong', '', item.title), node('small', '',
          (item.steps.at(-1)?.label || item.kindLabel) + ' · ' + item.updated.slice(0,10)));
        link.append(label, detail);
        const firstSample = window.XiyinWorkshop?.card(link, item) && !kinds.has(item.kind);
        (index < 3 || item.pinned || firstSample ? group : more).append(link);
        if (firstSample) kinds.add(item.kind);
      });
      if (more.childElementCount) group.append(studyPanel('再翻 ' + more.childElementCount + ' 个项目', more));
    }
    target.append(group);
    if (data.items.length) target.append(node('h3', 'project-materials', '共读书目'));
  }
  function projectStep(step, data, puzzle) {
    const row = node('li', 'project-step');
    const label = node('div', 'project-event');
    label.append(node('strong', '', step.label), node('time', '', step.at.slice(0,10).replaceAll('-', '.')));
    row.append(label);
    const origin = step.sourceId && data.items.find(item => item.id === step.sourceId);
    const page = origin?.readPages?.[step.page-1];
    const later = origin?.reading?.canAuthor === false && step.page > origin.reading.partner;
    const excerpt = later ? node('div') : row;
    if (step.quote && page && !puzzle) excerpt.append(node('blockquote', 'study-quote', step.quote));
    if (step.note) row.append(node('p', 'study-line', step.note));
    if (step.text) excerpt.append(node('p', 'project-text', step.text));
    if (later && excerpt.childElementCount) row.append(studyPanel('涉及书签之后的文字',excerpt));
    if (step.answer) {
      const answer = studyPanel('看谜底', node('p', 'study-text', step.answer));
      answer.classList.add('project-answer');
      row.append(answer);
    }
    if (page) {
      const source = studyPanel('翻到《' + origin.title + '》第 ' + step.page + ' 页', node('p', 'study-text', page));
      source.classList.add('source-page');
      row.append(source);
    }
    return row;
  }
  function relay(act) {
    const form = node('form', 'project-relay');
    form.autocomplete = 'off';
    const input = node('textarea');
    input.id = 'project-line';
    input.rows = 2;
    input.required = true;
    input.maxLength = 160; // The server counts Unicode characters, not UTF-16 code units.
    const label = node('label', '', '接一句');
    label.htmlFor = input.id;
    const meter = node('span', 'study-hint', '0 / 80');
    const head = node('div', 'study-bar');
    head.append(label, meter);
    input.placeholder = '写下你想接的那一句…';
    const allow = node('input');
    allow.type = 'checkbox';
    allow.id = 'project-consent';
    allow.required = true;
    const consent = node('label', 'studio-consent');
    consent.append(allow, node('span', '', '只留在这个项目里，允许汐音接着写。'));
    const submit = node('button', 'primary', '留下这句');
    submit.type = 'submit';
    function count() {
      const line = input.value.trim();
      const length = Array.from(line).length;
      const invalid = /[\n\t\u0085\u2028\u2029\u200b-\u200f\ufeff]/u.test(line);
      meter.textContent = length + ' / 80';
      const error = invalid ? '只写一行，去掉换行和隐藏字符。' : length > 80 ? '请缩短到 80 字以内。' : '';
      input.setCustomValidity(error);
      warning.textContent = error;
      submit.disabled = !length || !!error || !allow.checked;
    }
    const warning = node('small', 'relay-warning');
    warning.setAttribute('role', 'status');
    count();
    input.addEventListener('input', count);
    allow.addEventListener('change', count);
    form.addEventListener('submit', event => {
      event.preventDefault();
      count();
      if (!submit.disabled && form.isConnected && form.checkValidity()) {
        act('project_join', {text:input.value.trim(), consent:true});
      }
    });
    form.append(head, input, warning, consent, submit);
    return form;
  }
  function project(top, data, id, number, duet) {
    const visible = shared(data);
    const item = visible.find(entry => entry.id === id);
    if (!item) return false;
    const ref = {projectId:id};
    const act = (action, args={}) => {
      if (studioData !== data || !top.isConnected || !isPartner || !reader.open) return;
      const next = action === 'keepsake' ? {...ref, number:args.number} :
        action === 'project_revisit' ? {...ref, number} :
        action === 'project_pin' ? {...ref, number:args.number || item.pinned} :
        action === 'project_duet' ? {...ref, number:args.number, duet:true} :
        action === 'project_withdraw' ? {...ref, number:item.duet?.branch?.version} : ref;
      loadStudio({id, action, ...args}, action === 'project_remove' ? null : next);
    };
    top.append(button('‹ 回到书房', () => renderStudio()), button('刷新进度', () => loadStudio(null, ref)));
    const lead = node('section', 'project-intro');
    lead.append(node('span', 'study-kicker', item.status + '  /  ' + item.steps.length + ' 步'),
      node('h3', '', item.title));
    if (item.question && item.question !== item.title) lead.append(node('p', 'project-question', item.question));
    if (item.next) lead.append(node('p', 'study-hint', item.next));
    const tools = node('div', 'study-actions');
    if (item.canJoin && !item.joined) {
      tools.append(button('我也接一句', () => {
        const line = byId('project-line');
        line?.scrollIntoView({block:'center'});
        line?.focus({preventScroll:true});
      }, 'primary'));
    }
    const shelved = item.state === 'shelved';
    if (item.canPause) tools.append(button(shelved ? '先别自动拾起' : '暂停这个项目', () => act('project_pause')));
    if (item.canResume) tools.append(button(shelved ? '重新拾起' : '继续这个项目', () => act('project_resume')));
    if (typeof item.revisitEnabled === 'boolean') {
      const enabled = item.revisitEnabled;
      const control = button(enabled ? '不再自动重做' : '允许以后重做', () => {
        if (!document.hidden && !studioBox.inert && !reader.hasAttribute('data-checking') && navigator.onLine)
          act('project_revisit',{allow:!enabled});
      },'quiet revisit-control');
      lead.append(node('p','study-hint',enabled ?
        '她以后或许会翻出这份作品，另试一稿。停下后已有各稿和纪念都会保留。' :
        '这份作品已经收好。只有你重新允许，她才有可能再做一稿。'));
      tools.append(control);
    }
    if (tools.childElementCount) lead.append(tools);
    const steps = node('ol', 'project-steps');
    const puzzle = item.steps.some(step => !!step.answer);
    for (const step of item.steps) steps.append(projectStep(step, data, puzzle));
    studioBox.append(lead);
    window.XiyinWorkshop?.detail(item, visible, act, lead, steps, number, duet);
    house?.notes(item, visible, data, act);
    studioBox.append(steps);
    if (item.canJoin && !item.joined) studioBox.append(relay(act));
    if (item.joined && !item.duet?.branch) {
      const undo = node('div', 'study-editor');
      undo.append(node('p', 'study-hint', '也会删掉由这句引出的后续进展。之前的进度会保留。'),
        button('确认撤回接句', () => act('project_withdraw'), 'quiet danger'));
      studioBox.append(studyPanel('撤回我的接句', undo));
    }
    const remove = node('div', 'study-editor');
    remove.append(node('p', 'study-hint', '项目、接句、一起试的稿子和纪念都会永久移除，依赖它的练习也会失效。汐音不会自动补回。原材料和原手稿保留。'),
      button('确认移除项目', () => act('project_remove'), 'quiet danger'));
    studioBox.append(studyPanel('移除这个项目', remove));
    return true;
  }
  open.addEventListener('click', toggle);
  focus.addEventListener('click', enterCompanion);
  companion.addEventListener('click', enterCompanion);
  leave.addEventListener('click', () => exitCompanion());
  smallWindow.addEventListener('click', toggleSmallWindow);
  document.addEventListener('keydown', event => {
    if (event.key !== 'Escape' || document.querySelector('dialog[open]')) return;
    if (together) exitCompanion();
    if (walking) exitDesk();
  });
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
  window.addEventListener('pagehide', () => { recheck = true; silent(); invalidate(); if (floating && !floating.closed) floating.close(); });
  document.addEventListener('visibilitychange', () => {
    syncMotion();
    if (together) tickClock();
    if (document.hidden) {
      recheck = true;
      if (reader.open && !studioBox.hidden) reader.setAttribute('data-checking', '');
      wipe(together);
      sequence++;
      previous = 0;
      inFlight = false;
    }
    // A fresh authenticated /state calls update() before any old place can reappear.
  });
  // Send no work, user id, action or version. Another window clears any earlier
  // artwork before requesting its own, separately authorised view of the room.
  const pulse = 'xiyin-studio-change';
  let channel;
  function elsewhere() {
    if (!isPartner || !enabled) return;
    window.XiyinWorkshop?.revokeDraft?.();
    recheck = true;
    invalidate();
    if (!document.hidden && navigator.onLine) poll();
  }
  try {
    channel = new BroadcastChannel(pulse);
    channel.onmessage = event => { if (event.data === 'changed') elsewhere(); };
  } catch {}
  window.addEventListener('storage', event => {
    if (event.key === pulse && event.newValue === 'changed') elsewhere();
  });
  function changed() {
    window.XiyinWorkshop?.revokeDraft?.();
    try {
      if (channel) { channel.postMessage('changed'); return; }
    } catch {}
    try { localStorage.setItem(pulse,'changed'); localStorage.removeItem(pulse); } catch {}
  }
  window.XiyinRoom = {update, reset, invalidate, refresh, changed, choices, path, original, projects, project,
    silent, sound, respond, syncMotion, thinking, isCompanion: () => together || walking, exitDesk,
    breath(pause) { portrait?.breath(pause); },
    listen(value) {
      listening = value;
      if (activeSpeech?.clip && !activeSpeech.held) respond({expression:activeSpeech.clip.feeling});
      else gaze();
    }};
})();
