'use strict';

// The only outward actions here are explicit studio controls. Patterns, notes and puzzle
// attempts live in the current authenticated view. A melody never starts from a room update.
(() => {
  const kinds = {melody: '小曲', weave: '织纹', nonogram: '数织'};
  const draftName = n => ['想法', '初稿', '第二稿', '第三稿'][n];
  const hasType = item => Object.hasOwn(kinds, item.kind);
  const permitted = (item, data) => !hasType(item) || (data.hobbiesEnabled === true && !data.hobbiesPaused);
  const ns = 'http://www.w3.org/2000/svg';
  const art = (tag, attrs, parent) => {
    const shape = document.createElementNS(ns, tag);
    for (const [name, value] of Object.entries(attrs)) shape.setAttribute(name, String(value));
    parent?.append(shape);
    return shape;
  };
  function drawing(w, h, name, label) {
    const image = art('svg', {class:name, viewBox:'0 0 ' + w + ' ' + h, focusable:false});
    if (label) {
      image.setAttribute('role', 'img');
      image.setAttribute('aria-label', label);
    } else image.setAttribute('aria-hidden', 'true');
    return image;
  }
  function cluesFor(piece, size) {
    return Number.isInteger(size) && size >= 5 && size <= 8 &&
      [piece.across, piece.down].every(lines => Array.isArray(lines) && lines.length === size &&
        lines.every(line => Array.isArray(line) && line.length <= 4 &&
          line.every(n => Number.isInteger(n) && n > 0 && n <= size) &&
          line.reduce((cells,n) => cells + n + 1,-1) <= size));
  }
  function valid(piece) {
    if (piece?.type === 'melody') {
      const {bpm, notes} = piece;
      return Number.isFinite(bpm) && bpm >= 60 && bpm <= 140 && Array.isArray(notes) &&
        notes.length > 0 && notes.length <= 128 &&
        notes.every(note => Array.isArray(note) && note.length === 3 && note.every(Number.isInteger) &&
          (note[0] === 0 || note[0] >= 21 && note[0] <= 108) && note[1] > 0 && note[1] <= 16 &&
          note[2] >= 0 && note[2] <= 100) &&
        notes.reduce((ticks, note) => ticks + note[1], 0) === 128;
    }
    const size = piece?.rows?.length;
    if (!Array.isArray(piece?.rows) || size < 5 || size > 18 ||
        !piece.rows.every(row => typeof row === 'string' && row.length === size)) return false;
    if (piece.type === 'weave') return size >= 12 && piece.rows.every(row => /^[0-3]+$/.test(row)) &&
      Array.isArray(piece.colors) && piece.colors.length === 4 &&
      piece.colors.every(c => typeof c === 'string' && /^#[\da-f]{6}$/i.test(c));
    if (piece.type !== 'nonogram' || size > 8 || !piece.rows.every(row => /^[01]+$/.test(row))) return false;
    return cluesFor(piece,size);
  }
  function versions(item) {
    return item.steps.filter(row => row.artifact?.type === item.kind && Number.isInteger(row.version) &&
      row.version > 0 && row.version <= 3 && valid(row.artifact));
  }
  function cloth(piece, small = false) {
    const n = piece.rows.length;
    const side = 10*n;
    const swatch = drawing(side, side, 'woven-cloth', n + ' 行 ' + n + ' 列的四色织纹');
    const patches = ['', '', '', ''];
    let strands = '', ends = '';
    for (let y = 0; y < n; y++) {
      for (let x = 0; x < n; x++) {
        const anchor = 'M' + (x*10) + ' ' + (y*10);
        patches[Number(piece.rows[y][x])] += anchor + 'h10v10h-10Z';
        if ((x + y) % 2) {
          strands += anchor + 'm2 1v8m3-8v8m3-8v8';
          ends += anchor + 'h10';
        } else {
          strands += anchor + 'm1 2h8m-8 3h8m-8 3h8';
          ends += anchor + 'v10';
        }
      }
    }
    art('rect', {width:side,height:side,fill:piece.colors[0]}, swatch);
    patches.forEach((d, i) => art('path', {d, fill:piece.colors[i],stroke:piece.colors[i],'stroke-width':.3}, swatch));
    if (!small) {
      art('path', {d:ends,fill:'none',stroke:'#341a28',opacity:.16,'stroke-width':1.4}, swatch);
      art('path', {d:strands,fill:'none',stroke:'#372439',opacity:.13,'stroke-width':1.6,'stroke-linecap':'round'}, swatch);
      art('path', {d:strands,fill:'none',stroke:'#fffcec',transform:'translate(-.7 -.7)',opacity:.34,
        'stroke-width':.86,'stroke-linecap':'round'}, swatch);
    }
    return swatch;
  }
  function textile(box, piece) {
    const fabric = node('div', 'fabric-sample');
    const thread = node('div', 'thread-palette');
    thread.setAttribute('aria-label', '使用的四种线色');
    for (const color of piece.colors) {
      const spool = node('span');
      spool.style.backgroundColor = color;
      spool.title = color;
      thread.append(spool);
    }
    fabric.append(cloth(piece), thread);
    box.append(fabric);
  }
  function lines(piece, answer) {
    const n = piece.rows.length;
    const grid = drawing(n*10, n*10, answer ? 'puzzle-answer' : 'puzzle-icon',
      answer ? '数织的原图' : '数织的空格');
    art('rect', {width:n*10,height:n*10,fill:'#fff7e2'}, grid);
    // A room, list or comparison thumbnail never contains the answer, even as hidden SVG.
    if (answer) piece.rows.forEach((row, y) => Array.from(row).forEach((cell, x) => {
      if (cell === '1') art('rect', {x:x*10,y:y*10,width:10,height:10,fill:'#1a666c'}, grid);
    }));
    for (let i = 0; i <= n; i++) {
      art('path', {d:'M0 ' + i*10 + 'h' + n*10 + 'M' + i*10 + ' 0v' + n*10,stroke:'#487677',opacity:.48}, grid);
    }
    if (!answer) {
      grid.setAttribute('viewBox', '-15 -15 ' + (10*n+15) + ' ' + (10*n+15));
      for (const [axis, clues] of [piece.across, piece.down].entries()) {
        clues.forEach((line,i) => (line.length ? line : [0]).forEach((value,j)=>{
          const point = i*10+4.8, offset = -2-j*3.1;
          art('path', {d:axis ? 'M'+point+' '+offset+'h'+Math.max(.9,value*.63) :
            'M'+offset+' '+point+'v'+Math.max(.9,value*.63),stroke:'#355d6a','stroke-width':1.7,'stroke-linecap':'round'}, grid);
        }));
      }
    }
    return grid;
  }
  function score(piece, small = false, scaleNotes = piece.notes) {
    const pitches = scaleNotes.map(note => note[0]).filter(Boolean);
    const high = Math.max(...pitches), range = Math.max(10, high - Math.min(...pitches));
    const n = small ? 32 : 128;
    const width = n === 32 ? 128 : 512;
    const sheet = drawing(width, 96, 'melody-roll', '旋律图，从左向右看，音越高，位置越靠上。');
    const color = small ? '#28525b' : 'currentColor';
    for (let i = 1; i < 6; i++) {
      art('path', {d:'M0 ' + i*16 + 'h' + width,stroke:color,opacity:small ? .42 : .17,'stroke-width':small?2:1}, sheet);
    }
    let at = 0;
    const marks = [];
    for (const [pitch, duration, loud] of piece.notes) {
      if (at >= n) break;
      if (at % 16 === 0) {
        art('path', {d:'M'+at*4+' 6v84',stroke:color,opacity:.24}, sheet);
      }
      const y = pitch ? 13 + (high-pitch)*70/range : 84;
      marks.push(art('rect', {x:at*4,y:y-3,width:Math.max(3,duration*4-1),height:pitch?(small ? 8 : 6) : 1.5,
        rx:2.7,fill:pitch?color:'#ae765d',opacity:.46+loud*.0054}, sheet));
      at += duration;
    }
    return {sheet,marks};
  }
  function thumbnail(piece) {
    if (piece.type === 'melody') return score(piece, true).sheet;
    return piece.type === 'weave' ? cloth(piece, true) : lines(piece, false);
  }
  function caption(target, item) {
    const kind = item && hasType(item) ? item.kind : 'project';
    target.querySelector('use').setAttribute('href', '#i-' + kind);
    if (kind === 'project') return;
    const name = kinds[kind];
    const suffix = ' · ' + name;
    if (item.title.endsWith(suffix)) {
      target.querySelector('b').replaceChildren(document.createTextNode(item.title.slice(0,-suffix.length)),
        node('span','caption-type',suffix));
    }
    const hint = target.querySelector('small');
    if (item.number && !['joint','gift'].includes(item.variant)) {
      hint.textContent = (item.pinned ? '桌上' : item.hint) + ' · ' + draftName(item.number);
    }
  }
  function room(item) {
    const holder = byId('book-keepsake');
    if (!holder) return;
    holder.replaceChildren();
    holder.removeAttribute('data-piece');
    holder.removeAttribute('data-variant');
    if (!item?.number || item.artifact?.type !== item.kind || !valid(item.artifact)) return;
    const stamp = thumbnail(item.artifact);
    for (const [key,val] of Object.entries({x:9,y:14,width:85,height:85})) stamp.setAttribute(key, val);
    // A small printed sample tucked into the book. Its coordinates deliberately clear both hands.
    art('path', {d:'M0 0h106v114l-6 4H0Z',fill:'#101c26',opacity:.36,transform:'translate(4 7)'}, holder);
    art('path', {d:'M0 0h106v116H0Z',fill:'#f4e5cd',stroke:'#dec29f','stroke-width':1.2}, holder);
    holder.append(stamp);
    art('path', {d:'M3 105h100',stroke:'#c6925c','stroke-width':1.5}, holder);
    art('path', {d:'M12 19V-3q0-6 6-6h2q6 0 6 6v22q0 5-4 5t-4-5V4',
      stroke:'#935b33',fill:'none','stroke-width':3,'stroke-linecap':'round'}, holder);
    if (item.pinned) art('path', {d:'M80 1h15v25l-7-5-8 5Z',fill:'#c46d59'}, holder);
    else if (item.variant === 'joint' || item.variant === 'gift') {
      holder.dataset.variant = item.variant;
      art('path', {d:'M66 1H99V20L83 29 66 20Z',fill:'#b95658'},holder);
      const symbol = item.variant === 'gift' ? 'M82 6C73-2 66 11 82 19C98 11 91-2 82 6' :
        'M75 12H89M82 5V19';
      art('path',{d:symbol,fill:item.variant === 'gift' ? '#fff4dd' : 'none',
        stroke:'#fff4dd','stroke-width':2.3,'stroke-linecap':'round'},holder);
    }
    holder.dataset.piece = item.kind;
  }

  let performanceJob, audition, suggestion;
  // Only an independent, explicitly played edition can supply this local
  // draft. Resolve it again on the next normal authenticated poll. Finishing
  // the music never requests anything and never identifies a listener.
  function clearAudition() {
    audition?.link.remove();
    audition = null;
  }
  function revokeDraft() {
    if (!suggestion) return;
    if (message.value === suggestion.after) message.value = suggestion.before;
    suggestion = null;
  }
  // Once the partner edits, the entire draft is their own.
  message.addEventListener('input',() => { suggestion = null; });
  composer.addEventListener('submit',() => { if (sending) suggestion = null; });
  function verified(revision) {
    if (suggestion && suggestion.revision !== revision) revokeDraft();
    if (!audition || refreshVersion <= audition.poll) return;
    if (audition.revision !== revision || !audition.current()) { clearAudition(); return; }
    if (!audition.link.isConnected) audition.bar.after(audition.link);
  }
  function offerSong(bar,source,half) {
    const {item,entry,data,session} = source;
    const current = () => bar.isConnected && studioData === data && session === sessionVersion &&
      isPartner && !document.hidden && navigator.onLine && !studioBox.inert && reader.open &&
      !reader.hasAttribute('data-checking') && !document.body.hasAttribute('data-rechecking') &&
      !!data?.revision && data.projectsEnabled && !data.projectsPaused && permitted(item,data) &&
      ['active','finished'].includes(item.state) && data.projects?.includes(item) &&
      item.steps.includes(entry) && versions(item).includes(entry) && item.title &&
      !/[《》\r\n]/u.test(item.title) && data.projects.filter(p=>p.kind==='melody' && p.title===item.title).length===1;
    if (!current()) return;
    const title = '《' + item.title + '》' + (entry.version === 1 ? '第一稿' : draftName(entry.version));
    const quote = half ? '我刚听过' + title + '的前四小节。' : '我刚听完了' + title + '整首。';
    const link = node('div','melody-offer');
    const add = button('聊聊这段',event => {
      if (!event.isTrusted || audition?.link !== link || !current()) return;
      if (selection || sending || pending || suggestion) {
        studioNotice('先处理聊天里还没发出的内容，再带回这段小曲吧。');
        return;
      }
      const before = message.value;
      if (addQuote(quote,false)) suggestion = {before,after:message.value,revision:data.revision};
    });
    add.setAttribute('aria-description',quote + ' 只放入草稿。');
    link.append(node('small','',half ? '前四小节 · 只放入草稿' : '整首 · 只放入草稿'), add);
    audition = {bar,link,current,revision:data.revision,poll:refreshVersion};
  }
  window.addEventListener('blur',() => {
    if (performanceJob) performanceJob.interrupted = true;
    clearAudition();
  });
  function stop() {
    clearAudition();
    const job = performanceJob;
    if (!job) return;
    performanceJob = null;
    cancelAnimationFrame(job.frame);
    clearTimeout(job.timer);
    job.ctx.onstatechange = null;
    job.reset();
    // Cut both the audible note and the already scheduled ones. The new player can
    // start immediately; never let a late resume() start a detached performance.
    job.out.disconnect();
    job.ctx.close().catch(() => {});
  }
  function noteName(value) {
    const pitch = ['C','C♯','D','D♯','E','F','F♯','G','G♯','A','A♯','B'];
    return value ? pitch[value % 12] + (Math.floor(value / 12) - 1) : '休';
  }
  function melody(box, piece, title, scaleNotes, individual) {
    const {bpm, notes} = piece;
    const {sheet,marks} = score(piece, false, scaleNotes);
    const beat = 60 / bpm / 4;
    const seconds = Math.ceil(beat*128);
    const bar = node('div', 'melody-actions');
    const status = node('small', 'melody-info', bpm + ' 拍 / 分 · ' + seconds + ' 秒');
    const label = '试听' + title;
    const control = button(label, play, 'primary melody-play');
    const excerpt = button('试听这节', play, 'quiet melody-excerpt');
    const firstHalf = button('听前四小节', play, 'quiet melody-first');
    firstHalf.setAttribute('aria-pressed','false');
    let selected = 0;
    excerpt.hidden = true;
    control.setAttribute('aria-pressed', 'false');
    excerpt.setAttribute('aria-pressed', 'false');
    const progress = node('progress', 'melody-progress');
    progress.setAttribute('aria-label', '试听进度');
    progress.max = 128;
    progress.value = 0;
    const Audio = window.AudioContext || window.webkitAudioContext;
    if (!Audio) {
      control.disabled = true;
      status.textContent = '这里无法试听，可以看音符。';
    }
    bar.append(control, excerpt);
    if (individual && Audio) bar.append(firstHalf);
    bar.append(status);
    box.append(sheet, progress, bar);
    const list = node('div', 'melody-notation');
    let ticks = 0;
    let measure;
    notes.forEach(([midi, length]) => {
      if (ticks % 16 === 0 || !measure) {
        measure = node('p');
        measure.append(node('b', '', Math.floor(ticks / 16) + 1));
        list.append(measure);
      }
      measure.append(node('span', '', noteName(midi) + '·' + length));
      ticks += length;
    });
    list.append(node('small', 'study-hint', '音名后是时长，4 代表一拍。休表示停顿。'));
    box.append(studyPanel('看音符', list));
    // The selected measure is available for a separate, explicit audition. Merely
    // choosing a spot or opening a comparison must never start the player.
    return measure => {
      if (audition?.bar === bar) clearAudition();
      if (performanceJob?.control === excerpt || performanceJob?.control === firstHalf) stop();
      selected = measure;
      excerpt.hidden = !Audio || !measure;
      firstHalf.hidden = !!measure;
      if (measure) excerpt.title = title + ' · 第 ' + measure + ' 小节';
    };
    function reset() {
      control.textContent = label;
      control.setAttribute('aria-pressed', 'false');
      excerpt.textContent = '试听这节';
      excerpt.setAttribute('aria-pressed', 'false');
      firstHalf.textContent = '听前四小节';
      firstHalf.setAttribute('aria-pressed','false');
      progress.value = 0;
      marks.forEach(note => note.classList.remove('sounding'));
    }
    async function play(event) {
      const trigger = event.currentTarget;
      const same = performanceJob?.control === trigger;
      stop();
      if (same || document.hidden || !control.isConnected || !reader.open || !isPartner || !navigator.onLine ||
          shell.dataset.offline === 'true' || reader.hasAttribute('data-checking') || studioBox.inert) return;
      if (window.XiyinMic?.busy() || byId('mic-dock').dataset.live === 'true') {
        studioNotice('请先结束语音输入，再试听小曲。');
        return;
      }
      if (activeSpeech) stopReading();
      let job;
      try {
        const ctx = new Audio();
        const out = ctx.createGain();
        const section = trigger === excerpt;
        const first = section ? (selected-1)*16 : 0;
        const lastTick = section ? first+16 : trigger === firstHalf ? 64 : 128;
        job = performanceJob = {ctx, out, control:trigger, reset};
        trigger.setAttribute('aria-pressed','true');
        trigger.textContent = '停止';
        readerStatus.textContent = '';
        if (ctx.state !== 'running') await ctx.resume();
        if (job !== performanceJob) return;
        if (ctx.state !== 'running' || document.hidden || !control.isConnected || !isPartner || !reader.open) { stop(); return; }
        ctx.onstatechange = () => { if (job === performanceJob && ctx.state !== 'running') stop(); };
        out.gain.value = .16;
        out.connect(ctx.destination);
        // A short attack and progressively softer overtones give a plucked, rounded tone.
        const timbre = ctx.createPeriodicWave(new Float32Array(6), new Float32Array([0,1,.34,.12,.05,.013]));
        let tick = 0, sounding = 0, ended = 0;
        const start = ctx.currentTime + .04;
        const changes = [];
        for (const [midi, length, level] of notes) {
          const from = tick;
          tick += length;
          changes.push(tick);
          if (from >= lastTick || tick <= first || !midi || !level) continue;
          const when = start + (Math.max(from,first)-first)*beat;
          const oscillator = ctx.createOscillator();
          oscillator.setPeriodicWave(timbre);
          oscillator.frequency.value = 440 * 2 ** ((midi-69)/12);
          const envelope = ctx.createGain();
          const release = start + (Math.min(tick,lastTick)-first)*beat;
          const volume = (level/100)**1.5;
          envelope.gain.setValueAtTime(0, when);
          envelope.gain.linearRampToValueAtTime(volume, when+.014);
          envelope.gain.exponentialRampToValueAtTime(volume*.45, release-.024);
          envelope.gain.exponentialRampToValueAtTime(.00001, release+.12);
          oscillator.connect(envelope);
          envelope.connect(out);
          sounding++;
          oscillator.onended = () => { ended++; };
          oscillator.start(when);
          oscillator.stop(release+.13);
        }
        let last = -1;
        function advance() {
          if (job !== performanceJob) return;
          if (!control.isConnected || document.hidden || !reader.open || !isPartner) { stop(); return; }
          const position = Math.max(first, first+(ctx.currentTime - start) / beat);
          const index = position >= lastTick ? -1 : changes.findIndex(end => end > position);
          if (index !== last) {
            marks[last]?.classList.remove('sounding');
            last = index;
            marks[index]?.classList.add('sounding');
          }
          progress.value = Math.min(lastTick, position);
          if (index !== -1) job.frame = requestAnimationFrame(advance);
        }
        if (!matchMedia('(prefers-reduced-motion: reduce)').matches && byId('room-still').getAttribute('aria-pressed') !== 'true') advance();
        const end = start+(lastTick-first)*beat+.13;
        job.timer = setTimeout(() => {
          if (job !== performanceJob) return;
          // A wall timer alone is never evidence that a suspended audio
          // graph ran all the way to its final note (or closing rest).
          const played = individual && event.isTrusted && !section && !job.interrupted && sounding &&
            ended === sounding && ctx.state === 'running' && ctx.currentTime >= end;
          stop();
          if (played) offerSong(bar,individual,trigger === firstHalf);
        }, ((lastTick-first)*beat + .34)*1000);
      } catch {
        if (job && performanceJob !== job) return;
        stop();
        studioNotice('这次没能播放，可以点开看音符。');
      }
    }
  }

  // Original, trial and keepsake use the very same instrument and puzzle code.
  // Highlight one row (or one measure), leaving the answer out of the DOM.
  function renderPiece(box,piece,title='',scaleNotes,individual=false) {
    if (!valid(piece)) return;
    if (piece.type === 'weave') textile(box,piece);
    if (piece.type === 'nonogram') nonogram(box,piece);
    const audition = piece.type === 'melody' ? melody(box,piece,title,scaleNotes,individual) : null;
    return spot => {
      box.querySelector('.spot-marker')?.remove();
      box.querySelectorAll('.spot-row').forEach(el => el.classList.remove('spot-row'));
      const count = audition ? 8 : piece.rows.length;
      if (!Number.isInteger(spot) || spot < 1 || spot > count) spot = 0;
      audition?.(spot);
      if (!spot) return;
      if (piece.type === 'nonogram') {
        const row = box.querySelectorAll('.puzzle-clue.across')[spot-1];
        let cell = row;
        for (let i=0; i<=count; i++) {
          cell.classList.add('spot-row');
          cell = cell.nextElementSibling;
        }
        return;
      }
      const graphic = box.querySelector('.woven-cloth,.melody-roll');
      const rect = audition ? {x:64*(spot-1), y:0, width:64, height:96} :
        {x:0, y:10*(spot-1), width:count*10, height:10};
      art('rect', {class:'spot-marker', ...rect}, graphic);
    };
  }
  function nonogram(box, piece) {
    const n = piece.across.length;
    const board = node('div', 'number-weave');
    const controls = node('div', 'puzzle-tools');
    controls.setAttribute('role', 'group');
    controls.setAttribute('aria-label', '数织工具');
    const note = node('p', 'puzzle-notice', '点格子填色，再点一次擦掉。试填只留在当前页面。');
    note.setAttribute('role', 'status');
    board.style.setProperty('--cells', n);
    board.style.setProperty('--clues', Math.max(...piece.across.map(h => h.length), 1));
    const ink = new Uint8Array(n*n);
    const cells = [];
    const all = [...piece.across, ...piece.down];
    const clues = [];
    const history = [];
    let tool = 1;
    const tools = ['涂格', '标 ×'];
    tools.forEach((title, i) => {
      const pick = button(title, () => {
        tool = i+1;
        for (const control of controls.querySelectorAll('[aria-pressed]')) {
          control.setAttribute('aria-pressed', String(control === pick));
        }
      });
      pick.setAttribute('aria-pressed', String(tool === i+1));
      controls.append(pick);
    });
    const undo = button('撤销', () => {
      const state = history.pop();
      if (!state) return;
      ink.set(state);
      redraw();
    });
    controls.append(undo);
    function clue(line, idx, column) {
      const tag = node('span', 'puzzle-clue ' + (column ? 'down' : 'across'), line.join(column ? '\n' : ' ') || '0');
      tag.setAttribute('aria-label', '第 ' + (idx+1) + (column ? ' 列 ' : ' 行 ') + (line.join('、') || '空白'));
      clues[idx + (column ? n : 0)] = tag;
      board.append(tag);
    }
    board.append(node('small', 'puzzle-size', n + ' × ' + n));
    piece.down.forEach((line, i) => clue(line, i, true));
    function choose(index) {
      history.push(ink.slice());
      if (history.length > 160) history.shift();
      ink[index] = ink[index] === tool ? 0 : tool;
      redraw();
    }
    function redraw() {
      undo.disabled = !history.length;
      cells.forEach((cell, i) => {
        cell.dataset.fill = String(ink[i]);
        cell.textContent = ink[i] === 2 ? '×' : '';
        cell.setAttribute('aria-label', '第 ' + (Math.floor(i/n)+1) + ' 行第 ' + (i%n+1) + ' 列，' +
          ['空白', '已涂', '已标记'][ink[i]]);
      });
      const match = all.map((hints, i) => {
        let line = '';
        for (let j = 0; j < n; j++) line += ink[i<n ? i*n+j : j*n+i-n] === 1 ? '1' : '.';
        const ok = (line.match(/1+/g) || []).map(block => block.length).join() === hints.join();
        clues[i].classList.toggle('matches', ok);
        return ok;
      });
      const solved = match.filter(Boolean).length;
      const text = solved === 2*n ? '拼好了！每一行、每一列都对上了。' :
        history.length ? '已对上 ' + solved + ' / ' + 2*n + ' 行和列。' : '点格子填色，再点一次擦掉。试填只留在当前页面。';
      if (note.textContent !== text) note.textContent = text;
    }
    piece.across.forEach((line, y) => {
      clue(line, y, false);
      for (let x = 0; x < n; x++) {
        const index = y*n+x;
        const cell = button('', () => choose(index), 'puzzle-cell');
        cell.tabIndex = index === 0 ? 0 : -1;
        cell.addEventListener('focus', () => { cells.forEach(c => { c.tabIndex = c === cell ? 0 : -1; }); });
        cell.addEventListener('keydown', event => {
          const move = {ArrowUp:-n, ArrowDown:n, ArrowLeft:x?-1:0, ArrowRight:x+1<n?1:0};
          if (!Object.hasOwn(move, event.key)) return;
          event.preventDefault();
          cells[index+move[event.key]]?.focus();
        });
        cells.push(cell);
        board.append(cell);
      }
    });
    redraw();
    const actions = node('div','puzzle-actions');
    const reveal = button('对照原图', () => {
      const shown = reveal.getAttribute('aria-expanded') === 'true';
      reveal.setAttribute('aria-expanded', String(!shown));
      reveal.textContent = shown ? '对照原图' : '收起原图';
      if (shown) actions.querySelector('.puzzle-answer')?.remove();
      else actions.append(lines(piece, true));
    });
    reveal.setAttribute('aria-expanded', 'false');
    if (piece.rows) actions.append(reveal);
    actions.append(button('重新填', () => {
      if (!ink.some(Boolean)) return;
      history.push(ink.slice());
      ink.fill(0);
      redraw();
    }));
    const rule = node('p', 'study-hint', '数字是连续涂色的格数。比如 2 1 表示先涂两格，至少空一格，再涂一格。用 × 标记确定留白的格子。');
    box.append(controls, board, note, actions, studyPanel('怎么玩', rule));
  }

  // Notes can contain a tune, a swatch or clues alone. They have no numbered
  // edition and cannot offer a performance claim, pin or combination with a draft.
  function notebook(piece) {
    const box = node('section','work-draft inquiry-sample');
    const names = {melody:'小曲',weave:'织纹',nonogram:'数织'};
    if (!Object.hasOwn(names,piece?.type)) return;
    box.append(node('h4','',names[piece.type]));
    if (piece.type === 'nonogram') {
      if (!cluesFor(piece,piece.across?.length)) return;
      nonogram(box,{across:piece.across,down:piece.down});
    } else {
      if (!valid(piece)) return;
      renderPiece(box,piece,names[piece.type]);
    }
    return box;
  }

  function controls(group, data) {
    if (typeof data.hobbiesEnabled !== 'boolean') return;
    const section = node('div', 'hobby-switch');
    const enabled = data.hobbiesEnabled;
    const control = button(enabled ? '暂停练习' : '恢复练习', () => {
      if (studioData === data && group.isConnected) loadStudio({action:'project_hobbies',allow:!enabled});
    });
    control.id = 'hobbies-toggle';
    control.setAttribute('aria-label', control.textContent + '，包括小曲、织纹和数织');
    const note = !enabled ? '练习已暂停，旧稿会保留。' :
      data.hobbiesPaused && data.reflection !== 'active' ? '练习需要参考先前的尝试。可以在下方的「汐音的取舍与读书习惯」里选「用于聊天和改稿」。' :
      data.hobbiesPaused ? '练习歇一歇，可以在聊天里恢复学习和日常。' : '本站制作，点试听才会响。';
    section.append(node('strong', '', '小曲、织纹和数织'), control, node('small', '', note));
    group.append(section);
  }
  function card(link, item) {
    if (!hasType(item)) return;
    const entries = versions(item);
    const sample = entries.find(step => step.version === item.pinned) || entries.at(-1);
    if (!sample) return;
    const label = link.querySelector('.project-label');
    const status = label.textContent;
    const miniature = node('span', 'project-sample');
    const stamp = thumbnail(sample.artifact);
    stamp.setAttribute('aria-hidden','true');
    miniature.append(stamp);
    label.replaceWith(miniature);
    const text = link.querySelector('.project-summary small');
    const shown = item.pinned && item.state !== 'paused';
    text.textContent = [status, shown ? '桌上有' + draftName(item.pinned) : draftName(sample.version),
      item.updated.slice(0,10)].join(' · ');
    if (item.duet?.branch && item.state !== 'paused') {
      const branch = item.duet.branch;
      text.append(node('span','duet-caption',branch.keepsake ? '留了一份心意' : branch.status));
    }
    return true;
  }
  function linkOrigin(place, visible, id, origin) {
    const source = origin && visible.find(p => p.id === origin.id && p.id !== id);
    if (!source || !Number.isInteger(origin.step)) return;
    const step = source.steps[origin.step-1];
    if (!step) return;
    place.append(button('来自《' + source.title + '》第 ' + origin.step + ' 步 ↗', () => {
      if (!place.isConnected || !isPartner || !reader.open) return;
      renderStudio({projectId:source.id, number:step.version});
      const row = studioBox.querySelectorAll('.project-step')[origin.step-1];
      if (!row) return;
      row.classList.add('marked-card');
      row.scrollIntoView({block:'center'});
      row.tabIndex = -1;
      row.focus({preventScroll:true});
    }, 'quiet hobby-origin'));
  }
  function detail(item, visible, act, lead, steps, number, viewDuet) {
    if (!hasType(item)) return;
    lead.classList.add('hobby-intro');
    linkOrigin(lead, visible, item.id, item.origin);
    item.steps.forEach((step, index) => {
      if (step.origin && (step.origin.id !== item.origin?.id || step.origin.step !== item.origin?.step)) {
        linkOrigin(steps.children[index], visible, item.id, step.origin);
      }
    });
    const entries = versions(item);
    if (!entries.length) return;
    const gallery = node('section', 'work-gallery');
    gallery.setAttribute('aria-label', kinds[item.kind] + '的各版作品');
    const tabs = node('div', 'work-tabs');
    tabs.setAttribute('role','group');
    tabs.setAttribute('aria-label','查看哪一稿');
    const pieces = node('div', 'drafts');
    const changes = node('div','version-changes');
    const sharedRange = item.kind === 'melody' ? entries.flatMap(s => s.artifact.notes) : undefined;
    const versionsByNumber = new Map();
    const preferred = number || (item.state === 'paused' && item.pinned);
    let active = entries.find(step => step.version === preferred) || entries.at(-1);
    let comparing = false, reference = null;
    // A return to an old work can start with only an intention. Offer this
    // shortcut solely on the actual saved revision with a present original.
    const original = step => step.kind === 'revise' && step.reprise &&
      Number.isInteger(step.reprise.spot) && step.reprise.spot > 0 &&
      step.reprise.spot <= (item.kind === 'melody' ? 8 : step.artifact.rows.length) &&
      entries.find(s => s.version === step.reprise.number && s.version < step.version);
    const compare = button('并排看', () => {
      comparing = !comparing;
      reference = null;
      show(active);
      if (comparing) gallery.scrollIntoView({block:'start'});
    });
    const show = step => {
      stop();
      active = step;
      const other = (reference !== step && reference) || original(step) ||
        (entries[0] === step ? entries.at(-1) : entries[0]);
      if (changes.childElementCount) {
        for (const panel of versionsByNumber.values()) panel.highlight?.(0);
        pieces.querySelectorAll('.changed-thread').forEach(pin => pin.remove());
        pieces.querySelectorAll('.changed-clue').forEach(clue => clue.classList.remove('changed-clue'));
        changes.replaceChildren();
      }
      compare.textContent = comparing ? '只看一稿' : '和' + draftName(other.version) + '比';
      compare.setAttribute('aria-pressed', String(comparing));
      for (const [version, panel] of versionsByNumber) {
        panel.control.setAttribute('aria-pressed', String(version === step.version));
        // Moving to a different piece or comparison must not keep a consent
        // checkmark which belongs to a particular spot on the previous draft.
        if (comparing || version !== step.version) panel.resetChoice?.();
      }
      pieces.dataset.compare = String(comparing);
      pieces.dataset.kind = item.kind;
      pieces.replaceChildren();
      for (const entry of entries) {
        if (entry !== active && (!comparing || entry !== other)) continue;
        const panel = versionsByNumber.get(entry.version);
        if (!panel.content) {
          const draft = node('article', 'work-draft');
          const title = draftName(entry.version);
          draft.dataset.number = entry.version;
          const header = node('div', 'draft-title');
          header.append(node('h4', '', title), node('time','',entry.at.slice(0,10).replaceAll('-','.')));
          if (item.kept === entry.version) header.append(node('span', 'draft-kept', '汐音收藏'));
          draft.append(header);
          const highlight = renderPiece(draft, entry.artifact, entries.length > 1 ? title : '',sharedRange,
            {item,entry,data:studioData,session:sessionVersion});
          panel.highlight = highlight;
          if (entry.metric) draft.append(node('p', 'draft-metric', entry.metric));
          const earlier = original(entry);
          if (earlier && window.XiyinTogether?.comparePieces) {
            const part = '第 ' + entry.reprise.spot + (item.kind === 'melody' ? ' 小节' : ' 行');
            draft.append(button('对照' + draftName(earlier.version) + '的' + part,() => {
              if (!draft.isConnected || !isPartner || !reader.open) return;
              comparing = true;
              reference = earlier;
              show(entry);
              changes.querySelector('select,button')?.focus({preventScroll:true});
              gallery.scrollIntoView({block:'start'});
            },'quiet reprise-link'));
          }
          const pinned = entry.version === item.pinned;
          const occupied = visible.some(p => p.pinned && p.state !== 'paused');
          const actions = node('div','draft-actions');
          if (pinned || item.state !== 'paused') {
            const pin = button(pinned ? '从桌上收起' : occupied ? '换到桌上' : '留在桌上', () => {
              if (draft.isConnected) act('project_pin', {number:pinned ? 0 : entry.version});
            }, 'quiet pin-draft');
            pin.setAttribute('aria-label', title + '，' + pin.textContent);
            pin.setAttribute('aria-pressed', String(pinned));
            actions.append(pin);
          }
          draft.append(actions);
          panel.resetChoice = window.XiyinTogether?.offer(draft,actions,item,entry,act,highlight,() => {
            if (comparing) { comparing = false; show(entry); }
          });
          panel.content = draft;
        }
        pieces.append(panel.content);
      }
      if (!comparing || !window.XiyinTogether?.comparePieces) return;
      if (entries.length > 2) {
        const picker = node('label','duet-focus','和' + draftName(step.version) + '比');
        const select = node('select','pair-jump version-choice');
        for (const row of entries) if (row !== step) select.append(new Option(draftName(row.version),row.version));
        select.value = other.version;
        select.addEventListener('change',() => {
          reference = entries.find(row => row.version === Number(select.value));
          show(active);
          changes.querySelector('.version-choice')?.focus({preventScroll:true});
        });
        picker.append(select);
        changes.append(picker);
      }
      const [first,last] = entries.filter(row => row === step || row === other);
      const markers = [first,last].map(row => versionsByNumber.get(row.version).highlight);
      const spot = original(last) === first ? last.reprise.spot : 0;
      const change = window.XiyinTogether.comparePieces(pieces,first.artifact,last.artifact,spot,markers,true);
      if (spot && item.kind !== 'melody') {
        changes.append(node('small','study-hint','对照第 ' + spot + ' 行'));
        markers.forEach(mark => mark(spot));
      }
      if (change) changes.append(change);
    };
    for (const entry of entries) {
      const control = button(draftName(entry.version), () => show(entry));
      versionsByNumber.set(entry.version, {control});
      tabs.append(control);
      const history = steps.children[item.steps.indexOf(entry)];
      if (history) {
        const link = button('翻看' + draftName(entry.version) + ' ↑', () => {
          if (!steps.isConnected) return;
          comparing = false;
          show(entry);
          gallery.scrollIntoView({block:'start'});
          if (entries.length > 1) control.focus({preventScroll:true});
        }, 'quiet draft-link');
        history.append(link);
      }
    }
    if (entries.length > 1) {
      tabs.append(compare);
      gallery.append(tabs);
    }
    const hint = item.state === 'paused' ? '暂停中，桌上暂时不展示这件作品。' :
      '桌上只留一件，换稿不影响汐音自己的收藏。';
    gallery.append(changes,pieces, node('small', 'draft-hint', hint));
    show(active);
    studioBox.append(gallery);
    window.XiyinTogether?.duet(item,entries,lead,act,viewDuet,{valid,renderPiece,draftName,stop});
  }
  document.addEventListener('visibilitychange', () => { if (document.hidden) stop(); });
  window.addEventListener('offline', stop);
  window.addEventListener('pagehide', stop);
  window.XiyinWorkshop = {permitted, room, caption, controls, card, detail, notebook, stop, verified, revokeDraft,
    playing:() => !!performanceJob,
    // Keep the same validation and spoiler-free drawings on the book, desk and shelf.
    miniature(item) {
      if (!item?.number || item.artifact?.type !== item.kind || !valid(item.artifact)) return;
      const stamp = thumbnail(item.artifact);
      stamp.setAttribute('aria-hidden','true');
      return stamp;
    }};
})();
