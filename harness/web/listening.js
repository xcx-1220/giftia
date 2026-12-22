'use strict';

(() => {
  const dock = byId('mic-dock');
  const opener = byId('open-mic');
  const hold = byId('mic-hold');
  const tools = byId('mic-tools');
  const consent = byId('mic-consent');
  const preview = byId('mic-review');
  const box = byId('mic-text');
  const resume = byId('mic-resume');
  const quick = byId('mic-quick');
  const supported = Boolean(window.isSecureContext && navigator.mediaDevices?.getUserMedia &&
    window.AudioContext && window.AudioWorkletNode && typeof AbortSignal?.any === 'function');
  let enabled = false;
  let mode = '';
  let current = null;
  let review = null;
  let interrupted = null;
  let controller = null;
  let serial = 0;
  let pointer = null;
  let retry = null;
  let waiting = false;
  let nextPress = false;
  function prepare() {
    // Only an empty, single-use recognizer. No samples are sent and the microphone isn't opened.
    const warm = current && !activeSpeech && speechEnabled && hostVoiceEnabled && siteVoice() &&
      shell.dataset.presence !== 'text' && byId('auto-speak').checked;
    request('/mic-ready', {method: 'POST', json: {prepare: 'once'},
      headers: warm ? {'X-Voice-Prepare': siteVoice()} : {}}).catch(() => {});
  }
  const hint = line => { byId('mic-hint').textContent = line; };
  const valid = code => code === serial && isPartner && conversation && !document.hidden && navigator.onLine && !dock.hidden;
  const playing = () => Boolean(activeSpeech && !activeSpeech.loading && !activeSpeech.pausing && !activeSpeech.held);

  function update(allowed) {
    enabled = Boolean(allowed && isPartner);
    opener.hidden = !enabled;
    if (!enabled && !dock.hidden) close();
  }
  function release(item) {
    if (!item) return;
    item.input?.disconnect();
    item.stream?.getTracks().forEach(track => { track.onended = null; track.stop(); });
    if (item.node) {
      item.node.port.onmessage = null;
      item.node.port.close();
      item.node.disconnect();
    }
    if (item.ctx && item.ctx.state !== 'closed') item.ctx.close().catch(() => {});
    item.samples = [];
    item.pre = [];
    clearTimeout(item.watchdog);
    if (item !== current) return;
    current = null;
    dock.dataset.live = 'false';
    window.XiyinRoom?.listen(false);
  }
  function cancelCapture() {
    serial++;
    clearTimeout(retry);
    waiting = false;
    controller?.abort();
    controller = null;
    pointer = null;
    release(current);
    hold.classList.remove('recording');
    hold.textContent = '按住说话';
    hold.disabled = false;
  }
  function close() {
    const wasOpen = !dock.hidden;
    cancelCapture();
    mode = '';
    nextPress = false;
    review = interrupted = null;
    box.value = '';
    dock.hidden = resume.hidden = preview.hidden = tools.hidden = true;
    consent.hidden = false;
    opener.setAttribute('aria-expanded', 'false');
    quick.checked = false;
    if (wasOpen) {
      pendingReading = null;
      stopReading();
    }
  }
  function reset() {
    close();
    update(false);
  }
  function fail(line) {
    close();
    byId('notice').textContent = line;
  }
  function interrupt() {
    const job = activeSpeech;
    if (!job || job.held) return;
    interrupted = job;
    job.waitForResume = job.held = true;
    if (job.audio) job.audio.pause();
    else voiceEngine?.pause();
    resume.hidden = false;
    job.pausing = true;
    speechControls();
    hint('我先停一下，你说。');
  }
  function resumeVoice() {
    const job = interrupted;
    interrupted = null;
    resume.hidden = true;
    if (!job || job !== activeSpeech || document.hidden || !navigator.onLine || !speechEnabled) return;
    job.held = job.waitForResume = job.pausing = false;
    if (job.continuePlayback) {
      const go = job.continuePlayback;
      job.continuePlayback = null;
      if (!job.audio) voiceEngine?.resume();
      go();
    } else if (job.audio) {
      if (job.audio.src && !job.audio.ended && !job.loading) job.audio.play().catch(() => {
        // A second interruption or a different reply may have won the race.
        if (job !== activeSpeech || job.waitForResume) return;
        stopReading();
        hint('请点消息旁的朗读键重新开始。');
      });
    } else {
      voiceEngine?.resume();
    }
    speechControls();
  }
  function arm() {
    review = null;
    box.value = '';
    preview.hidden = true;
    tools.hidden = false;
    hold.hidden = mode === 'turn';
    hold.disabled = false;
    byId('mic-cancel').hidden = mode !== 'turn';
    if (!valid(serial)) return;
    if (mode === 'turn') {
      hint('轮流说 · 正在准备麦克风');
      const code = serial;
      clearTimeout(retry);
      retry = setTimeout(() => { if (valid(code)) start(); }, 260);
    } else {
      hint('按住说话，松开核对 · 上滑取消');
    }
  }
  function discard() {
    cancelCapture();
    arm();
  }
  function pcm16(blocks, rate) {
    const n = blocks.reduce((a, b) => a + b.length, 0);
    const all = new Float32Array(n);
    let i = 0;
    for (const part of blocks) {
      all.set(part, i);
      i += part.length;
      part.fill(0);
    }
    // Average across source samples instead of dropping every second or third value.
    const out = new DataView(new ArrayBuffer(2*Math.min(240000, Math.floor(n * 16000/rate))));
    for (i = 0; i < out.byteLength/2; i++) {
      const start = Math.floor(i*rate/16000);
      const end = Math.min(n, Math.max(start+1, Math.floor((i+1)*rate/16000)));
      let total = 0;
      for (let j = start; j < end; j++) total += all[j];
      out.setInt16(2*i, Math.round(32767 * Math.max(-1, Math.min(1, total/(end-start)))), true);
    }
    all.fill(0);
    return new Uint8Array(out.buffer);
  }
  async function start() {
    if (!supported || !valid(serial) || current || controller || review || !enabled) return;
    if (selection || sending) { fail('请先完成当前发送或退出资料对话。'); return; }
    window.XiyinWorkshop?.stop();
    const code = ++serial;
    const item = current = {code, pre: [], samples: [], voiced: 0, sinceVoice: 0, above: 0, elapsed: 0,
      started: mode === 'press', low: .006, fromSpeaker: false, echo: ''};
    hint('准备麦克风…');
    try {
      item.ctx = new AudioContext({latencyHint: 'interactive'});
      await item.ctx.resume();
      if (!valid(code)) { release(item); return; }
      const stream = await navigator.mediaDevices.getUserMedia({audio: {
        channelCount: 1, echoCancellation: true, noiseSuppression: true, autoGainControl: true,
      }, video: false});
      item.stream = stream;
      if (!valid(code)) { release(item); return; }
      stream.getTracks().forEach(track => { track.onended = () => {
        if (valid(code)) fail('麦克风已断开，录音已丢弃。');
      }; });
      await item.ctx.audioWorklet.addModule('/mic-worklet.js');
      if (!valid(code)) { release(item); return; }
      item.input = item.ctx.createMediaStreamSource(stream);
      item.node = new AudioWorkletNode(item.ctx, 'xiyin-private-utterance', {numberOfInputs: 1, numberOfOutputs: 0});
      item.node.port.onmessage = event => sample(item, event.data);
      item.input.connect(item.node);
      nextPress = false;
      prepare();
      item.watchdog = setTimeout(() => {
        if (!valid(code)) return;
        if (mode === 'press') finish(item);
        else fail('一段时间没有说话，麦克风已关闭。');
      }, mode === 'turn' ? 120000 : 15000);
      dock.dataset.live = 'true';
      window.XiyinRoom?.listen(true);
      if (mode === 'press') {
        hold.classList.add('recording');
        byId('mic-cancel').hidden = false;
        hint('松开核对 · 向上滑动可取消');
      } else {
        hint('轮流说 · 正在听，可随时关闭');
      }
    } catch (error) {
      if (!valid(code)) { release(item); return; }
      fail(error.name === 'NotAllowedError' ? '没有打开麦克风权限，仍可打字。' : '麦克风暂时不可用，仍可打字。');
    }
  }

  function sample(item, data) {
    if (!valid(item.code) || current !== item) return;
    let square = 0;
    for (const v of data) square += v*v;
    const rms = Math.sqrt(square/data.length);
    const ms = 1000*data.length/item.ctx.sampleRate;
    const fromSpeaker = playing();
    const enough = rms > Math.max(fromSpeaker ? .036 : .012, item.low * (fromSpeaker ? 4.5 : 2.5));
    if (!enough) item.low = Math.max(.001, Math.min(.018, item.low*.97 + rms*.03));
    if (enough) {
      item.above += ms;
      item.sinceVoice = 0;
      item.voiced += ms;
    } else {
      item.above = 0;
      item.sinceVoice += ms;
    }
    if (!item.started) {
      item.pre.push(data);
      if (item.pre.length > 12) item.pre.shift();
      if (item.above < (fromSpeaker ? 110 : 72)) return;
      item.started = true;
      item.samples = item.pre;
      item.pre = [];
      item.elapsed = item.samples.length * ms;
      if (activeSpeech) {
        // A delayed reply must not begin to play on top of the first words of an interruption.
        item.fromSpeaker = fromSpeaker;
        item.echo = items.find(row => row.id === activeSpeech?.id)?.reply || '';
        interrupt();
      }
      hint('在听 · 停顿一下就会转写');
    } else {
      item.samples.push(data);
      item.elapsed += ms;
    }
    if (mode === 'press') hold.textContent = '松开核对 · ' + Math.ceil(item.elapsed/1000) + 's';
    if (item.elapsed >= 14960 || (mode === 'turn' && item.voiced && item.sinceVoice >= 760)) finish(item);
  }
  async function finish(item) {
    if (!item || current !== item || !valid(item.code)) return;
    const code = item.code;
    pointer = null;
    const tooShort = item.voiced < 125 || item.elapsed < 250;
    const bytes = tooShort ? null : pcm16(item.samples, item.ctx.sampleRate);
    release(item);
    hold.classList.remove('recording');
    hold.textContent = '按住说话';
    if (tooShort) {
      cancelCapture();
      arm();
      if (mode === 'press') hint('这次没听清，请按住再说。');
      return;
    }
    hold.disabled = true;
    hint('本站转写中，录音不会保存…');
    const abort = controller = new AbortController();
    try {
      const res = await fetch(api + '/listen', {method: 'POST', cache: 'no-store', credentials: 'same-origin',
        signal: AbortSignal.any([abort.signal, AbortSignal.timeout(17000)]),
        headers: {'Content-Type': 'application/octet-stream', 'X-Conversation': conversation, 'X-Mic-Consent': 'transcribe-once'},
        body: bytes});
      if (!valid(code)) return;
      if (res.status === 401) { discardSession(); return; }
      if (!res.ok) { fail(res.status === 409 ? '会话发生变化，录音已丢弃。' : '没能完成听写，录音已丢弃。'); return; }
      const result = await res.json();
      if (!valid(code)) return;
      controller = null;
      const text = String(result.text || '').trim().slice(0, 180);
      // Only treat a whole utterance as a playback control. Keep longer corrections for review.
      const cue = text.replace(/[，。！？、,.!?…\s]/gu, '');
      const echo = item.fromSpeaker && item.echo.replace(/[^\u3400-\u9fff]/gu, '').includes(cue);
      const assent = result.uncertain === false && item.fromSpeaker && /^[嗯唔喔哦]{1,3}$/.test(cue);
      const go = result.uncertain === false && /^(?:你|请)?(?:继续|接着)(?:读|说|讲|往下读)?(?:吧|呀)?$/.test(cue);
      if (interrupted && !echo && (assent || go)) {
        resumeVoice();
        arm();
        return;
      }
      if (!cue || echo || /^[嗯呃呜啊喔哦哎呀唔哈咳哼唉额欸]{1,6}$/.test(cue)) {
        arm();
        if (!resume.hidden) hint('没听清，点一下可以继续听。');
        else if (mode === 'press') hint('没有听到完整的话，这次没发出去。');
        return;
      }
      const stop = /^(?:(?:先)?(?:等一下|等下|停一下|停下|停一停|别说了?|别读了?|别讲了?)|我来说|我来讲|让我说|先停|停$){1,3}/.exec(cue);
      if (interrupted && stop) {
        stopReading();
        interrupted = null;
        resume.hidden = true;
        if (stop[0] === cue) { arm(); return; }
      }
      review = {code, text};
      box.value = text;
      // Only a tiny set of complete, unambiguous salutations can be sent on release.
      if (mode === 'press' && quick.checked && !interrupted && !item.fromSpeaker && result.uncertain === false && !message.value.trim() && !pendingReading &&
          /^(?:早上好|晚上好|中午好|下午好|我回来了|你好呀|我回来啦|晚安啦)$/.test(text)) {
        submit(true);
        return;
      }
      preview.hidden = false;
      tools.hidden = true;
      hint(result.uncertain ? '有些字没听准，核对后再发。' : '请核对姓名、时间和数字，再发送。');
    } catch {
      if (valid(code)) fail('转写中断，录音已丢弃。');
    } finally {
      bytes.fill(0);
      if (controller === abort) controller = null;
    }
  }
  function submit(send) {
    if (!review || !valid(review.code)) return;
    const text = box.value.trim();
    if (!text) return;
    if (selection || sending || (send && (byId('send').disabled || message.value.trim()))) {
      hint('输入框已有内容，可以先放入草稿。');
      return;
    }
    const next = [message.value.trim(), text].filter(Boolean).join('\n');
    if (next.length > 4000) { hint('输入框放不下了，先整理一下草稿。'); return; }
    stopReading();
    interrupted = null;
    resume.hidden = true;
    message.value = next;
    message.dispatchEvent(new Event('input', {bubbles: true}));
    cancelCapture();
    review = null;
    box.value = '';
    if (send) {
      nextPress = mode === 'press' && byId('auto-speak').checked;
      composer.requestSubmit();
    }
    if (!send) {
      close();
      message.focus();
    } else {
      waiting = true;
      const code = serial;
      function nextTurn() {
        if (!valid(code)) return;
        if (sending) { retry = setTimeout(nextTurn, 250); return; }
        waiting = false;
        arm();
      }
      nextTurn();
    }
  }
  function down() {
    if (mode !== 'press' || current || review || controller || waiting) return;
    if (activeSpeech) interrupt();
    start();
  }
  opener.addEventListener('click', () => {
    if (!dock.hidden) { close(); return; }
    if (!enabled || !supported) { byId('notice').textContent = '这台设备暂不支持语音输入，可以继续打字。'; return; }
    if (selection) { byId('notice').textContent = '请先退出资料对话。'; return; }
    dock.hidden = false;
    opener.setAttribute('aria-expanded', 'true');
    hint('语音输入 · 麦克风尚未开启');
  });
  byId('mic-press-opt').addEventListener('click', () => {
    mode = 'press'; consent.hidden = true; arm();
  });
  byId('mic-turn-opt').addEventListener('click', () => {
    mode = 'turn'; consent.hidden = true; arm();
  });
  hold.addEventListener('pointerdown', e => {
    if (e.button !== 0 || !e.isPrimary) return;
    e.preventDefault();
    pointer = {id: e.pointerId, top: e.clientY};
    hold.setPointerCapture?.(e.pointerId);
    down();
  });
  hold.addEventListener('pointermove', e => {
    if (pointer?.id === e.pointerId && pointer.top - e.clientY > 65) discard();
  });
  hold.addEventListener('pointerup', e => { if (pointer?.id === e.pointerId) finish(current); });
  for (const name of ['pointercancel', 'lostpointercapture']) hold.addEventListener(name, e => {
    if (pointer?.id === e.pointerId) discard();
  });
  hold.addEventListener('contextmenu', e => e.preventDefault());
  hold.addEventListener('keydown', e => {
    if ([' ', 'Enter'].includes(e.key)) { e.preventDefault(); if (!e.repeat) down(); }
  });
  hold.addEventListener('keyup', e => { if ([' ', 'Enter'].includes(e.key)) finish(current); });
  byId('mic-end').addEventListener('click', close);
  byId('mic-cancel').addEventListener('click', discard);
  byId('mic-discard').addEventListener('click', discard);
  byId('mic-submit').addEventListener('click', () => submit(true));
  byId('mic-keep').addEventListener('click', () => submit(false));
  byId('mic-resume').addEventListener('click', resumeVoice);
  window.addEventListener('offline', close);
  window.addEventListener('pagehide', close);
  document.addEventListener('visibilitychange', () => { if (document.hidden) close(); });
  document.addEventListener('keydown', e => { if (e.key === 'Escape' && !dock.hidden) close(); });
  for (const id of ['logout', 'open-books', 'open-history', 'open-presence', 'open-files', 'attach', 'open-password']) {
    byId(id).addEventListener('click', () => { if (!dock.hidden) close(); });
  }
  window.XiyinMic = {reset, close, update,
    busy: () => Boolean(current?.started || current?.above || controller || review),
    firstSound() {
    // Overlap preparation with actual playback, after a consented turn. Never hold open a stream.
    if (nextPress && mode === 'press' && valid(serial) && !current && !review && !controller) {
      nextPress = false;
      prepare();
    }
  }, stopped(job) {
    if (interrupted === job) { interrupted = null; resume.hidden = true; }
  }};
})();
