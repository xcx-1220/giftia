'use strict';

const byId = id => document.getElementById(id);
const api = '/api/web';
const shell = document.querySelector('.shell');
const speakerName = shell.querySelector('h1').textContent;
const timeline = byId('timeline');
const composer = byId('composer');
const message = byId('message');
const source = byId('source');
const historyDialog = byId('history-dialog');
const passwordDialog = byId('password-dialog');
const passwordForm = byId('password-form');
const reader = byId('reader');
const options = byId('options');
const schemes = ['系统', '浅色', '深色'];
const night = matchMedia('(prefers-color-scheme: dark)');
let scheme = 0;
try {
  scheme = Math.max(0, schemes.indexOf(localStorage.getItem('isla-scheme')));
} catch { /* 可以仅在当前页面使用。 */ }
function applyTheme() {
  const dark = scheme === 2 || (scheme === 0 && night.matches);
  document.documentElement.dataset.theme = dark ? 'night' : 'day';
  document.querySelector('meta[name=theme-color]').content = dark ? '#152431' : '#f5f9fb';
  byId('theme-label').textContent = schemes[scheme];
  byId('theme').title = '切换到' + schemes[(scheme + 1) % schemes.length];
}
night.addEventListener('change', applyTheme);
applyTheme();
const statuses = {
  queued: '等待处理', running: '处理中', committing: '正在保存',
  ready: '已就绪', failed: '失败', cancelled: '已取消',
};
const toolLabels = {
  isla_calculate: { running: '我算一下…', ready: '算好了', failed: '这一步没算出来' },
  isla_convert_units: { running: '我换算一下…', ready: '换算好了', failed: '这一步没换算出来' },
  sample_reference: { running: '我找一下参考资料…', ready: '参考资料找到了', failed: '这次没查到参考资料' },
  todo_write: { running: '我理一下步骤…', ready: '步骤已更新', failed: '这次没能更新步骤' },
  other: { running: '我在处理这一步…', ready: '这一步做好了', failed: '这一步没完成' },
};
const motionKey = 'ella-tool-feedback-motion';
try {
  if (localStorage.getItem(motionKey) === 'off') shell.dataset.feedbackMotion = 'off';
} catch {
  // The setting can still be used for the current page when storage is unavailable.
}
let conversation = null;
let selection = null;
let items = [];
let pending = null;
let openAttachment = null;
let sending = false;
let upload = null;
let retryFile = null;
let lastSnapshot = null;
let refreshVersion = 0;
let sessionVersion = 0;
let historyVersion = 0;
let historyBefore = null;
let historyRevision = null;
let followupSnapshot = '';
let legacyView = null;
let legacyHistoryVersion = 0;
let sourceVersion = 0;
let openMemorySource = false;
let isPartner = false;
let changingPassword = false;

// 语音和动作只在当前页面播放。偏好不包含消息内容，自动朗读只在本次登录有效。
const presenceDialog = byId('presence-dialog');
const speechToggle = byId('speech-enabled');
const speechKey = 'ella-speech';
const voiceEngine = window.speechSynthesis;
const islandVoice = 'xiyin-zh';
const driftVoice = 'xiyin-zh-r4';
const whisperVoice = 'xiyin-zh-r5';
const rippleVoice = 'xiyin-zh-r6';
const siteVoices = new Map([[islandVoice, '1'], [driftVoice, 'r4'], [whisperVoice, 'r5'], [rippleVoice, 'r6']]);
const siteVoice = () => siteVoices.get(byId('voice-choice').value);
let hostVoiceEnabled = false;
let trialVoiceEnabled = false;
let fifthVoiceEnabled = false;
let sixthVoiceEnabled = false;
let speechEnabled = true;
const presentationModes = ['text', 'gentle', 'motion'];
const expressionNames = {
  calm: '平静', bright: '高兴', tender: '温柔', shy: '害羞',
  curious: '好奇', quiet: '安静', firm: '认真', thoughtful: '若有所思',
};
const gestureNames = ['lift', 'aside', 'nod', 'settle', 'tilt', 'blink'];
let activeSpeech = null;
// Device-only playback progress. It cannot tell us whether a person actually heard anything.
const playback = new Map();
let pendingReading = null;
let nextMotion = null;
let voiceList = [];
let speechGeneration = 0;
let selectedVoice = '';
let speed = 1;
try {
  speechEnabled = localStorage.getItem(speechKey) !== 'off';
  const saved = JSON.parse(localStorage.getItem('ella-presentation-v1') || '{}');
  if (presentationModes.includes(saved.mode)) shell.dataset.presence = saved.mode;
  if (typeof saved.voice === 'string') selectedVoice = saved.voice === 'isla-melo-zh' ? islandVoice : saved.voice;
  if (Number.isFinite(saved.speed) && saved.speed >= .7 && saved.speed <= 1.3) speed = saved.speed;
} catch { /* Device storage is optional. */ }
if (!shell.dataset.presence) shell.dataset.presence = 'gentle';

function savePresentation() {
  try {
    localStorage.setItem('ella-presentation-v1', JSON.stringify({
      mode: shell.dataset.presence, voice: selectedVoice, speed,
    }));
  } catch { /* 当前页面仍保留设置。 */ }
}

function face(expression, gesture = 'still') {
  const label = expressionNames[expression] || expressionNames.calm;
  const mark = node('span', 'presence-face');
  mark.dataset.expression = expression;
  if (gestureNames.includes(gesture)) mark.dataset.gesture = gesture;
  mark.setAttribute('role', 'img');
  mark.setAttribute('aria-label', label);
  mark.title = label;
  mark.append(node('i', 'eye left-eye'), node('i', 'eye right-eye'), node('i', 'mouth'));
  return mark;
}

function speechControls() {
  for (const control of timeline.querySelectorAll('.read-reply')) {
    const key = control.dataset.read;
    const playing = activeSpeech?.id === key;
    const progress = control.closest('.reply-line')?.nextElementSibling;
    if (progress?.classList.contains('playback-result')) {
      const value = playing ? '' : playback.get(key) || '';
      progress.hidden = !voiceList.length || !value;
      if (progress.textContent !== value) progress.textContent = value;
    }
    control.setAttribute('aria-pressed', String(playing));
    control.setAttribute('aria-label', playing ? '停止朗读' : '朗读这条回复');
    control.title = playing ? (activeSpeech.loading ? '正在合成，点此停止' : '停止朗读') : '朗读这条回复';
    control.setAttribute('aria-busy', String(playing && !!activeSpeech.loading));
    control.hidden = !voiceList.length;
  }
  const inChat = activeSpeech && activeSpeech.id !== 'preview';
  byId('speech-dock').hidden = !inChat;
  if (inChat) {
    const dock = byId('speech-dock');
    const expression = items.find(row => row.id === activeSpeech.id)?.presence?.expression || 'calm';
    const badge = byId('speaking-face');
    if (badge.firstChild?.dataset.expression !== expression) badge.replaceChildren(face(expression));
    dock.dataset.playing = String(!activeSpeech.loading && !activeSpeech.pausing && !activeSpeech.held);
    const label = activeSpeech.held ? '朗读已暂停，后面还没读完' :
      activeSpeech.loading ? '正在准备声音…' : speakerName + '正在朗读';
    if (byId('speech-progress').textContent !== label) byId('speech-progress').textContent = label;
  } else {
    byId('speaking-face').replaceChildren();
    byId('speech-progress').textContent = '';
  }
  byId('voice-preview').textContent = activeSpeech ? '停止' : '试听';
}

function stopReading(completed = false) {
  speechGeneration++;
  if (!activeSpeech) return;
  const old = activeSpeech;
  activeSpeech = null;
  window.XiyinRoom?.silent();
  if (old.id !== 'preview' && items.some(item => item.id === old.id)) {
    const count = old.played || 0;
    const report = completed === true && count ? '已播放完' :
      count ? '已播放 ' + count + ' 段，后面没播完' : old.started ? '播放中断，第一段没播完' : '尚未播放';
    playback.delete(old.id);
    playback.set(old.id,report);
    if (playback.size > 36) playback.delete(playback.keys().next().value);
  }
  window.XiyinMic?.stopped(old);
  old.continuePlayback?.();
  old.continuePlayback = null;
  clearTimeout(old.timer);
  if (old.audio) {
    old.controller.abort();
    old.audio.onended = old.audio.onerror = old.audio.onplaying = null;
    old.clip = null;
    old.audio.pause();
    old.audio.removeAttribute('src');
    old.audio.load();
    if (old.url) URL.revokeObjectURL(old.url);
    // Never cancel another rendition of the same message, even on a rapid stop/replay.
    if (old.playback && completed !== true) {
      fetch(api + '/voice', {
        method: 'POST', credentials: 'same-origin', cache: 'no-store', keepalive: true,
        headers: {'Content-Type': 'application/json', 'X-Conversation': old.view},
        body: JSON.stringify({voice: 'r6', stop: old.playback}),
      }).catch(() => {});
    }
  } else {
    voiceEngine?.cancel();
  }
  speechControls();
}

function localVoiceList() {
  if (!voiceEngine || typeof window.SpeechSynthesisUtterance !== 'function') return [];
  try {
    return voiceEngine.getVoices().filter(voice => voice.localService === true && /^(zh|cmn|yue)([-_]|$)/i.test(voice.lang));
  } catch { return []; }
}

function voiceHint() {
  const hint = byId('voice-hint');
  if (shell.dataset.presence === 'text') hint.textContent = '纯文字模式已关闭朗读。';
  else if (!speechEnabled) hint.textContent = '已关闭朗读，保留表情和动作设置。';
  else if (!voiceList.length) hint.textContent = '当前未找到本地中文声音。聊天与表情仍可用。';
  else if (!siteVoice()) hint.textContent = '使用设备本地的中文声音，可以随时停止。';
  else {
    const detail = {
      '1': '潮声是默认音色。',
      r4: '涟漪试用连续语气。',
      r5: '汐语试着读出短句的轻重和长句间的停顿。',
      r6: '轻澜试着放轻短句，缩短句间停顿。点停止会中止后续合成。',
    };
    hint.textContent = detail[siteVoice()] + '本站合成，读音存疑时会停下。不保存朗读音频。';
  }
}

function updateVoices() {
  const textOnly = shell.dataset.presence === 'text';
  const enabled = speechEnabled && !textOnly;
  speechToggle.disabled = textOnly;
  speechToggle.checked = enabled;
  voiceList = enabled ? localVoiceList() : [];
  if (enabled && sixthVoiceEnabled) voiceList.unshift({name: speakerName + ' · 轻澜（第六版试用）', voiceURI: rippleVoice});
  if (enabled && fifthVoiceEnabled) voiceList.unshift({name: speakerName + ' · 汐语（第五版试用）', voiceURI: whisperVoice});
  if (enabled && trialVoiceEnabled) voiceList.unshift({name: speakerName + ' · 涟漪（第四版试用）', voiceURI: driftVoice});
  if (enabled && hostVoiceEnabled) voiceList.unshift({name: speakerName + ' · 潮声', voiceURI: islandVoice});
  const menu = byId('voice-choice');
  const previous = menu.value;
  menu.replaceChildren(...voiceList.map(voice => new Option(voice.name, voice.voiceURI)));
  if (voiceList.some(v => v.voiceURI === selectedVoice)) menu.value = selectedVoice;
  byId('voice-controls').hidden = !voiceList.length;
  voiceHint();
  // A voice withdrawn mid-session must not finish playing, or switch to a different voice on its own.
  if (!voiceList.length || (previous && menu.value !== previous)) {
    stopReading();
    byId('auto-speak').checked = false;
    byId('voice-status').textContent = '';
  }
  speechControls();
}

function hostSpeech(id, profile, generation, unavailable) {
  const audio = new Audio();
  const version = siteVoice();
  // Apply the audition gain to the player once, never the system volume.
  if (['r5', 'r6'].includes(version) && Number.isFinite(audio.volume)) {
    try { audio.volume *= .84; } catch { /* Mobile devices can reserve volume control. */ }
  }
  const controller = new AbortController();
  // 声音本身保留原调。只在浏览器微调语速，避免多次升调或变速。
  const pace = Math.max(.9, Math.min(1.06, 1 + ((profile.rate || 1) - 1) * .63));
  const job = {id, audio, controller, pace, view: conversation, loading: true};
  if (version === 'r6' && id !== 'preview') {
    job.playback = crypto.randomUUID?.().replaceAll('-', '') ??
      Array.from(crypto.getRandomValues(new Uint8Array(16)), n => n.toString(16).padStart(2, '0')).join('');
  }
  activeSpeech = job;
  speechControls();
  const current = () => generation === speechGeneration && job.view === conversation && !controller.signal.aborted && !document.hidden;
  // 留出最多一个分句的预取空间。退出、撤回、切换页面或新输入都会让旧任务失效。
  async function fetchPart(part) {
    const value = id === 'preview' ? {preview: true} : {id, part};
    if (version !== '1') value.voice = version;
    if (job.playback) value.playback = job.playback;
    const wait = version === 'r6' ? [100, 250, 500, 900] : [500, 1000, 1500];
    for (let attempt = 0; attempt <= wait.length && current(); attempt++) {
      const response = await fetch(api + '/voice', {
        method: 'POST', credentials: 'same-origin', cache: 'no-store',
        headers: {'Content-Type': 'application/json', 'X-Conversation': job.view},
        body: JSON.stringify(value), signal: AbortSignal.any([controller.signal, AbortSignal.timeout(28000)]),
      });
      if (response.status === 429 && attempt < wait.length) {
        await new Promise(resolve => setTimeout(resolve, wait[attempt]));
        continue;
      }
      if (response.status === 422) return {unclear: true};
      if (!response.ok || response.headers.get('Content-Type') !== 'audio/wav') return null;
      const delay = response.headers.get('X-Voice-Pause-Ms');
      const pause = delay === null ? (profile.pauseMs || 180) : Number(delay);
      return {blob: await response.blob(), more: response.headers.get('X-Voice-More') === '1',
              pause: Number.isFinite(pause) ? Math.min(450, Math.max(0, pause)) : 150};
    }
    return null;
  }
  async function play(part, pendingPart) {
    if (!current()) return;
    job.loading = true;
    speechControls();
    const result = await pendingPart;
    if (!current()) return;
    if (!result || result.unclear) { unavailable(result); return; }
    job.url = URL.createObjectURL(result.blob);
    job.part = part;
    job.held = Boolean(job.waitForResume);
    audio.src = job.url;
    audio.preservesPitch = true;
    audio.playbackRate = speed * pace;
    audio.onerror = unavailable;
    let next;
    audio.onended = () => {
      if (!current()) return;
      job.clip = null;
      if (result.more) window.XiyinRoom?.breath();
      job.played = part + 1;
      URL.revokeObjectURL(job.url);
      job.url = null;
      if (!result.more) { stopReading(true); return; }
      job.pausing = true;
      speechControls();
      job.timer = setTimeout(() => play(part + 1, next).catch(unavailable), result.pause / speed);
    };
    audio.onplaying = () => {
      if (!current() || job.waitForResume) { audio.pause(); return; }
      if (!job.started && id !== 'preview') window.XiyinMic?.firstSound();
      if (job.clip) window.XiyinRoom?.respond({expression:profile.expression});
      job.started = true;
    };
    while (current()) {
      if (job.waitForResume) await new Promise(resolve => { job.continuePlayback = resolve; });
      if (!current()) return;
      try { await audio.play(); break; }
      catch (error) {
        if (error.name !== 'AbortError' || !job.waitForResume) throw error;
      }
    }
    if (!current()) return;
    // Keep just the current audio element's in-memory blob so reopening the window
    // mid-sentence can pick up at the live playback position without another request.
    job.clip = {blob:result.blob, feeling:profile.expression};
    window.XiyinRoom?.sound(job);
    job.loading = false;
    job.pausing = Boolean(job.waitForResume);
    if (job.pausing) audio.pause();
    speechControls();
    if (result.more) next = fetchPart(part + 1).catch(() => null);
  }
  play(0, fetchPart(0)).catch(unavailable);
}

function readAloud(id, text, profile = {}) {
  const toggled = activeSpeech?.id === id;
  stopReading();
  if (toggled || document.hidden || !voiceList.length || window.XiyinRoom?.isCompanion?.()) return;
  // A late text reply may arrive while the partner is already speaking or checking a transcript.
  if (window.XiyinMic?.busy()) return;
  window.XiyinWorkshop?.stop();
  const generation = speechGeneration;
  byId('voice-status').textContent = '';
  const unavailable = error => {
    if (generation !== speechGeneration) return;
    stopReading();
    const info = error?.name === 'NotAllowedError' ? '浏览器阻止了自动播放，请点回复旁的喇叭朗读。' :
      error?.unclear ? '这一段没读准，已停止朗读。可以试试本机声音。' :
      '暂时无法朗读，可以稍后重试或换个声音。';
    byId(presenceDialog.open ? 'voice-status' : 'notice').textContent = info;
  };
  if (hostVoiceEnabled && siteVoice()) {
    hostSpeech(id, profile, generation, unavailable);
    return;
  }
  // 再次确认声音仍属于本机，绝不让浏览器随意回退到默认网络声音。
  const voice = localVoiceList().find(v => v.voiceURI === byId('voice-choice').value);
  if (!voice) { updateVoices(); return; }
  const spoken = String(text).replace(/```[\s\S]*?(?:```|$)/gu, '')
    .replace(/!?\[([^\]\n]*)\]\((?:https?:\/\/|\/)[^)\n]*\)/gu, '$1')
    .replace(/\[(?:p|m)\.\d+\]|https?:\/\/[^\s，。！？、；：）】」<>]+|[#*_`~]/gu, '');
  const pieces = spoken.match(/[^。！？!?\n]{1,140}[。！？!?]*/gu) || [];
  activeSpeech = { id, timer: null };
  speechControls();
  const speakPart = () => {
    if (generation !== speechGeneration) return;
    if (!pieces.length || document.hidden) { stopReading(); return; }
    if (activeSpeech.waitForResume) { activeSpeech.continuePlayback = speakPart; return; }
    if (!localVoiceList().some(v => v.voiceURI === voice.voiceURI)) { unavailable(); return; }
    const line = new SpeechSynthesisUtterance(pieces.shift());
    line.voice = voice;
    line.lang = voice.lang;
    line.rate = Math.max(.63, Math.min(1.42, (profile.rate || 1) * speed));
    line.pitch = Math.max(.9, Math.min(1.12, profile.pitch || 1));
    line.onstart = () => {
      if (generation === speechGeneration) activeSpeech.started = true;
    };
    line.onerror = unavailable;
    line.onend = () => {
      if (generation !== speechGeneration) return;
      activeSpeech.played = (activeSpeech.played || 0) + 1;
      if (!pieces.length) { stopReading(true); return; }
      // 设备引擎通常已在句末停顿，不再额外等一个完整的表情间隔。
      const gap = /[。！？!?]$/u.test(line.text || '') ? 0 : Math.min(140, (profile.pauseMs || 180) / 2);
      activeSpeech.timer = setTimeout(speakPart, pieces.length ? gap : 0);
    };
    // 保持对当前语句的引用，直到本句结束或被打断。
    activeSpeech.line = line;
    try { voiceEngine.speak(line); } catch { unavailable(); }
  };
  speakPart();
}

function readButton(item) {
  const control = button('', () => readAloud(item.id, item.reply, item.presence), 'read-reply');
  control.dataset.read = item.id;
  control.dataset.control = 'speech';
  const svg = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
  svg.setAttribute('viewBox', '0 0 24 24');
  svg.setAttribute('aria-hidden', 'true');
  const path = document.createElementNS(svg.namespaceURI, 'path');
  path.setAttribute('d', 'M3 9h4l5-4v14l-5-4H3z M16 9q3 3 0 6 M19 6q6 6 0 12');
  svg.append(path);
  control.append(svg);
  return control;
}

function configurePresentation() {
  window.XiyinRoom?.syncMotion();
  const mode = shell.dataset.presence;
  for (const radio of document.querySelectorAll('input[name="presence-mode"]')) radio.checked = radio.value === mode;
  byId('mode-hint').textContent = {
    text: '只看文字与消息内容，关闭表情、动作与朗读。',
    gentle: '回复旁显示静态的小表情，保留安静的阅读节奏。',
    motion: '新回复可以轻轻点头、眨眼或侧目，旧消息保持静止。',
  }[mode];
  byId('voice-speed').value = String(speed);
  byId('voice-speed-label').textContent = speed.toFixed(1) + ' ×';
  byId('tool-motion').checked = shell.dataset.feedbackMotion !== 'off';
  byId('tool-motion').disabled = mode === 'text';
  updateVoices();
}

function newReplies(incoming) {
  const requested = incoming.find(item => item.id === pendingReading);
  if (!requested) return;
  if (['cancelled', 'failed'].includes(requested.status)) pendingReading = null;
  if (requested.status !== 'ready') return;
  pendingReading = null;
  if (document.hidden || !isPartner || requested.attachmentId || window.XiyinRoom?.isCompanion?.()) return;
  nextMotion = requested.id;
  window.XiyinRoom?.respond(requested.presence);
  if (byId('auto-speak').checked && !activeSpeech && !presenceDialog.open && !window.XiyinMic?.busy() &&
      !window.XiyinWorkshop?.playing()) {
    readAloud(requested.id, requested.reply, requested.presence);
  }
}

for (const preview of document.querySelectorAll('.mode-preview[data-face]')) preview.append(face(preview.dataset.face));
for (const radio of document.querySelectorAll('input[name="presence-mode"]')) {
  radio.addEventListener('change', () => {
    shell.dataset.presence = radio.value;
    configurePresentation();
    savePresentation();
    render();
  });
}
byId('open-presence').addEventListener('click', () => {
  configurePresentation();
  presenceDialog.showModal();
});
presenceDialog.addEventListener('close', () => {
  if (activeSpeech?.id === 'preview') stopReading();
});
byId('tool-motion').addEventListener('change', event => setFeedbackMotion(event.target.checked));
speechToggle.addEventListener('change', () => {
  speechEnabled = speechToggle.checked;
  updateVoices();
  try {
    localStorage.setItem(speechKey, speechEnabled ? 'on' : 'off');
  } catch { /* 存储受限时仍能在当前页关闭声音。 */ }
});
window.addEventListener('storage', event => {
  if (event.key !== speechKey) return;
  speechEnabled = event.newValue !== 'off';
  updateVoices();
});
byId('voice-choice').addEventListener('change', event => {
  stopReading();
  selectedVoice = event.target.value;
  byId('voice-status').textContent = '';
  voiceHint();
  savePresentation();
});
byId('voice-speed').addEventListener('input', event => {
  speed = Number(event.target.value);
  if (activeSpeech?.audio) activeSpeech.audio.playbackRate = speed * activeSpeech.pace;
  byId('voice-speed-label').textContent = speed.toFixed(1) + ' ×';
  savePresentation();
});
byId('voice-preview').addEventListener('click', () => {
  if (activeSpeech) stopReading();
  else readAloud('preview', '你回来了呀。我有件小事，想说给你听。', {rate: 1, pitch: 1, pauseMs: 180});
});
byId('end-speech').addEventListener('click', stopReading);
byId('auto-speak').addEventListener('change', event => { if (!event.target.checked) stopReading(); });
voiceEngine?.addEventListener?.('voiceschanged', updateVoices);
window.addEventListener('pagehide', () => {
  pendingReading = nextMotion = null;
  byId('auto-speak').checked = false;
  stopReading();
});
document.addEventListener('visibilitychange', () => {
  if (document.hidden) {
    pendingReading = null;
    stopReading();
  }
});
configurePresentation();

function node(tag, className, text) {
  const element = document.createElement(tag);
  if (className) element.className = className;
  if (text !== undefined) element.textContent = text;
  return element;
}

function button(label, action, className = 'quiet') {
  const element = node('button', className, label);
  element.type = 'button';
  element.addEventListener('click', action);
  return element;
}

function avatar(className) {
  const image = node('span', className);
  image.setAttribute('aria-hidden', 'true');
  return image;
}

function showOptions(visible) {
  options.hidden = !visible;
  byId('more').setAttribute('aria-expanded', String(visible));
  if (visible) setDock(false);
}

byId('more').addEventListener('click', () => showOptions(options.hidden));
byId('theme').addEventListener('click', () => {
  scheme = (scheme + 1) % schemes.length;
  applyTheme();
  try { localStorage.setItem('isla-scheme', schemes[scheme]); } catch { /* 未开启设备存储。 */ }
});
byId('panel-presence').addEventListener('click', () => {
  showOptions(false);
  byId('open-presence').focus();
  byId('open-presence').click();
});
options.addEventListener('click', event => {
  if (!event.target.closest('#theme')) showOptions(false);
});
function closeOutside(event) {
  if (!event.target.closest('#options,#more')) showOptions(false);
  if (!event.target.closest('#attachment-dock,#open-files')) setDock(false);
}
document.addEventListener('pointerdown', closeOutside);
document.addEventListener('focusin', closeOutside);
document.addEventListener('keydown', event => {
  if (event.key !== 'Escape' || document.querySelector('dialog[open]')) return;
  if (!options.hidden) {
    showOptions(false);
    byId('more').focus();
  } else if (byId('open-files').getAttribute('aria-expanded') === 'true') {
    byId('close-files').click();
  }
});

function revealToken(visible) {
  byId('token').type = visible ? 'text' : 'password';
  byId('reveal').setAttribute('aria-pressed', String(visible));
  byId('reveal').setAttribute('aria-label', visible ? '隐藏口令' : '显示口令');
}
byId('reveal').addEventListener('click', () => revealToken(byId('token').type === 'password'));
document.addEventListener('visibilitychange', () => { if (document.hidden) revealToken(false); });

function setDock(open) {
  byId('attachment-dock').classList.toggle('is-open', open);
  byId('open-files').setAttribute('aria-expanded', String(open));
}

byId('open-files').addEventListener('click', () => {
  const open = byId('open-files').getAttribute('aria-expanded') !== 'true';
  setDock(open);
  if (open) byId('close-files').focus({preventScroll: true});
});
byId('close-files').addEventListener('click', () => {
  setDock(false);
  byId('open-files').focus();
});

async function request(path, options = {}) {
  const { json, ...init } = options;
  const headers = new Headers(init.headers);
  if (conversation) headers.set('X-Conversation', conversation);
  if (json) {
    headers.set('Content-Type', 'application/json');
    init.body = JSON.stringify(json);
  }
  const response = await fetch(api + path, {
    ...init, headers, cache: 'no-store', signal: init.signal ?? AbortSignal.timeout(8000),
  });
  const result = await response.json();
  if (!response.ok) {
    const error = new Error(result.error || '无法完成操作。');
    error.status = response.status;
    throw error;
  }
  return result;
}

function setSession(connected) {
  shell.classList.toggle('signed-in', connected);
  byId('open-presence').disabled = !connected || !isPartner;
  byId('panel-presence').hidden = !connected || !isPartner;
  byId('login').hidden = connected;
  byId('chat').hidden = !connected;
  byId('logout').hidden = !connected;
  byId('open-history').hidden = !connected;
  byId('open-files').hidden = !connected;
  byId('identity').hidden = !connected;
  if (connected) return;
  window.XiyinMic?.reset();
  window.XiyinRoom?.reset();
  showOptions(false);
  if (reader.open) reader.close();
  clearBooks();
  revealToken(false);
  pendingReading = nextMotion = null;
  byId('auto-speak').checked = false;
  stopReading();
  playback.clear();
  if (presenceDialog.open) presenceDialog.close();
  byId('push').hidden = true;
  byId('open-password').hidden = true;
  if (upload) upload.abort();
  byId('identity').textContent = '';
  isPartner = false;
  hostVoiceEnabled = false;
  trialVoiceEnabled = false;
  fifthVoiceEnabled = false;
  sixthVoiceEnabled = false;
  updateVoices();
  setDock(false);
  byId('notice').textContent = '';
  message.value = '';
  if (source.open) source.close();
  if (historyDialog.open) historyDialog.close();
  if (passwordDialog.open) passwordDialog.close();
  clearHistory();
  openAttachment = null;
  openMemorySource = false;
  historyRevision = null;
  updateFollowups([]);
  byId('memory-source-items').replaceChildren();
  byId('source-text').textContent = '';
  byId('source-title').textContent = '来源';
  sessionVersion++;
  conversation = selection = pending = retryFile = lastSnapshot = legacyView = null;
  items = [];
  render();
}

function clearHistory() {
  historyVersion++;
  legacyHistoryVersion++;
  historyBefore = null;
  byId('history-items').replaceChildren();
  byId('history-more').hidden = true;
  byId('history-more').disabled = false;
  byId('history-status').textContent = '';
  byId('legacy-history').hidden = true;
  byId('legacy-status').textContent = '';
  byId('legacy-items').replaceChildren();
}

function oldRecord(key) {
  try {
    return JSON.parse(localStorage.getItem(key));
  } catch {
    return null;
  }
}

async function loadLegacyHistory() {
  const view = legacyView;
  if (!view) return;
  const version = legacyHistoryVersion;
  const entries = byId('legacy-items');
  const status = byId('legacy-status');
  const history = oldRecord(`ella.history.${view}`);
  const oldPending = oldRecord(`ella.pending.${view}`);
  if (Array.isArray(history)) {
    for (const item of history.slice(-200).reverse()) {
      if (!item || !['me', 'her'].includes(item.role) || typeof item.text !== 'string') continue;
      const row = node('li', 'history-row');
      row.append(node('div', 'caption', item.role === 'me' ? '你' : speakerName), node('p', '', item.text));
      entries.append(row);
    }
  }
  const id = oldPending?.request_id;
  const pendingIsValid = typeof id === 'string' && /^[a-zA-Z0-9_-]{16,80}$/.test(id);
  byId('legacy-history').hidden = !entries.children.length && !pendingIsValid;
  if (!pendingIsValid) return;
  status.textContent = '正在核对旧请求…';
  try {
    const result = await request(`/legacy-result/${id}`);
    if (version !== legacyHistoryVersion || view !== legacyView || !historyDialog.open) return;
    status.textContent = '已找到旧请求的回复。';
    const row = node('li', 'history-row');
    row.append(node('div', 'caption', '旧请求回执'), node('p', '', result.text), node('p', '', result.reply));
    entries.prepend(row);
  } catch (error) {
    if (version === legacyHistoryVersion && view === legacyView && historyDialog.open) {
      status.textContent = error.status === 404 ? '这条旧请求尚未确认，已保留原记录。' : error.message;
    }
  }
}

async function loadHistory(at = null) {
  const version = ++historyVersion;
  const more = byId('history-more');
  const status = byId('history-status');
  more.disabled = true;
  status.textContent = '正在读取…';
  try {
    const query = at === null ? (historyBefore === null ? '' : '?before=' + historyBefore) : '?at=' + at;
    const page = await request('/history' + query);
    if (version !== historyVersion || !historyDialog.open) return;
    for (const item of page.messages) {
      const row = node('li', 'history-row');
      row.append(node('div', 'caption', `${item.role === 'user' ? '你' : speakerName} · ${item.ts}`),
        node('p', '', item.text));
      const links = memoryLinks(item.id, item.memorySources);
      if (links) row.append(links);
      if (item.id === at) {
        row.tabIndex = -1;
        row.setAttribute('aria-current', 'true');
      }
      byId('history-items').append(row);
    }
    historyBefore = page.before;
    more.hidden = historyBefore === null;
    status.textContent = byId('history-items').children.length ? '' : '暂无普通聊天。';
    byId('history-items').querySelector('[aria-current="true"]')?.focus();
  } catch (error) {
    if (version !== historyVersion) return;
    if (error.status === 401 || error.status === 409) clearHistory();
    status.textContent = error.message;
  } finally {
    if (version === historyVersion) more.disabled = false;
  }
}

function openHistory(at = null) {
  if (source.open) source.close();
  clearHistory();
  if (!historyDialog.open) historyDialog.showModal();
  loadHistory(at);
  if (at === null) loadLegacyHistory();
}

byId('open-history').addEventListener('click', () => openHistory());
byId('history-more').addEventListener('click', () => loadHistory());
historyDialog.addEventListener('close', clearHistory);

function updateSelection(id) {
  if (id) window.XiyinMic?.close();
  selection = id;
  try {
    if (conversation) sessionStorage.setItem('isla-pdf-' + conversation, id ?? '');
  } catch { /* 仍允许本轮选择。 */ }
  render();
}

function chooseInitialAttachment() {
  let stored = null;
  try { stored = sessionStorage.getItem('isla-pdf-' + conversation); } catch { /* 存储不可用。 */ }
  if (stored !== null) return stored || null;
  const previous = items.findLast(item => item.kind === 'turn' && item.attachmentId);
  return previous?.attachmentId ?? null;
}

// 当前标签页内的书签只属于这次登录，不向日常调度写入“已读”或“共同经历”。
let books = [];
let book = null;
let libraryVersion = 0;
const bookmarks = new Map();
const shelf = byId('reader-list');
const pageBox = byId('reader-page');
const readerStatus = byId('reader-status');

const studioBox = byId('studio');
const studioTab = byId('private-studio');
const shelfTab = byId('public-books');
let studioVersion = 0;
let studioData = null;
let writing = false;
let submission = null;

function clearStudio() {
  window.XiyinWorkshop?.stop();
  studioVersion++;
  studioData = submission = null;
  writing = false;
  studioBox.inert = false;
  reader.removeAttribute('data-checking');
  studioBox.removeAttribute('aria-busy');
  studioBox.replaceChildren();
  studioBox.hidden = true;
  studioTab.setAttribute('aria-pressed', 'false');
  shelfTab.setAttribute('aria-pressed', 'true');
}

function activateStudio(active) {
  readerStatus.textContent = '';
  shelf.hidden = pageBox.hidden = true;
  studioTab.setAttribute('aria-pressed', String(active));
  shelfTab.setAttribute('aria-pressed', String(!active));
  studioBox.hidden = !active;
  reader.scrollTop = 0;
}

function studioNotice(info) {
  readerStatus.textContent = info;
  if (info) readerStatus.scrollIntoView({block: 'nearest'});
}

async function loadStudio(change, focus) {
  if (!conversation || !isPartner || !reader.open || writing || (change && !studioData)) return;
  window.XiyinWorkshop?.stop();
  const ticket = ++studioVersion;
  const who = sessionVersion;
  const current = () => ticket === studioVersion && sessionVersion === who && isPartner && reader.open && !studioBox.hidden;
  libraryVersion++;
  activateStudio(true);
  if (!change) {
    studioData = null;
    studioBox.replaceChildren(node('p', 'study-hint', '正在翻开手稿…'));
  }
  writing = true;
  studioBox.inert = true;
  studioBox.setAttribute('aria-busy', 'true');
  try {
    const options = change ? {method: 'POST', json: {...change, version: studioData.version}} : {};
    const reply = await request('/studio', options);
    if (!current()) return;
    studioData = reply;
    if (change) window.XiyinRoom?.refresh(true);
    if (change?.action === 'add') {
      focus = reply.items.at(-1)?.id;
      submission = null;
    }
    renderStudio(focus);
  } catch (error) {
    if (!current()) return;
    // A revoked project or an inconclusive write cannot leave a clickable copy of the previous view.
    if (!change || !error.status || [401, 403, 404, 409].includes(error.status)) {
      clearStudio();
      activateStudio(true);
      window.XiyinRoom?.refresh(true);
      studioBox.append(button('重新打开书房', () => loadStudio()));
    }
    studioNotice(error.status ? error.message : '暂时没能连上书房，请重新打开确认。');
  } finally {
    if (ticket === studioVersion) {
      writing = false;
      studioBox.inert = false;
      studioBox.removeAttribute('aria-busy');
    }
  }
}

function bringText() {
  if (submission) return studioBox.replaceChildren(submission);
  const form = node('form', 'studio-new');
  form.autocomplete = 'off';
  const title = node('input');
  const story = node('textarea');
  const allow = node('input');
  title.type = 'text';
  title.placeholder = '这一篇叫什么？';
  title.maxLength = 44;
  title.required = story.required = allow.required = true;
  title.setAttribute('aria-label', '材料标题');
  story.setAttribute('aria-label', '材料正文');
  story.rows = 9;
  story.minLength = 30;
  story.maxLength = 3600;
  story.placeholder = '放入你有权分享的文字，30 至 3600 字。';
  const count = node('span', 'study-hint', '0 / 3600');
  story.addEventListener('input', () => { count.textContent = story.value.length + ' / 3600'; });
  allow.type = 'checkbox';
  const agreement = node('label', 'studio-consent');
  agreement.append(allow, node('span', '', '我有权分享这段文字，允许汐音在书房长期保存、阅读、摘句，并用于本站的小项目。'));
  const actions = node('div', 'study-actions');
  const submit = node('button', 'primary', '交给汐音');
  submit.type = 'submit';
  actions.append(submit, button('返回', () => renderStudio()));
  form.append(node('h3', '', '新的一页'), title, story, count, agreement,
    node('p', 'study-hint', '原文不会自动进入聊天或用于语音训练。只有单独允许后，写作模型才会收到这篇材料。'), actions);
  form.addEventListener('submit', event => {
    event.preventDefault();
    if (form.checkValidity()) loadStudio({action: 'add', title: title.value, text: story.value, consent: allow.checked});
  });
  submission = form;
  studioBox.replaceChildren(form);
  reader.scrollTop = 0;
  title.focus();
}

function studyPanel(name, body, open = false) {
  const box = node('details', 'study-panel');
  box.open = open;
  box.append(node('summary', '', name), body);
  return box;
}

function renderStudio(id) {
  if (!studioData || !isPartner || studioBox.hidden) return;
  window.XiyinWorkshop?.stop();
  reader.scrollTop = 0;
  readerStatus.textContent = '';
  const data = studioData;
  const current = data.items.find(item => item.id === id);
  const top = node('div', 'study-bar');
  studioBox.replaceChildren(top);
  if (id?.projectId && window.XiyinRoom?.project?.(top, data, id.projectId, id.number)) return;
  if (!current) {
    top.append(node('h3', '', '读过，想过，写下来'), button('刷新', () => loadStudio()));
    const intro = node('section', 'study-lead');
    intro.append(node('span', 'study-kicker', 'PRIVATE LIBRARY   /   ' + data.items.length + ' · ' + data.limit),
      node('p', '', data.outlook || '把喜欢的一小段文字放在这里。等汐音读过，就可以一起翻看她留下的句子和手稿了。'));
    if (data.outlook && data.references?.length) {
      const titles = data.references.map(ref => data.items.find(it => it.id === ref)?.title).filter(Boolean);
      intro.append(node('small', '', titles.map(name => '《' + name + '》').join('  ')));
    }
    if (data.items.length < data.limit) intro.append(button(submission ? '继续填写' : '＋ 放入新材料', bringText, 'primary'));
    studioBox.append(intro);
    if (!data.canRead || !data.canWrite) studioBox.append(node('p', 'study-hint', '日常里的阅读或写作已暂停，可以在对话中恢复。'));
    window.XiyinRoom?.projects?.(studioBox, data);
    for (const entry of [...data.items].reverse()) {
      const link = button('', () => renderStudio(entry.id), 'study-book');
      const draftCount = entry.steps.filter(step => ['poem', 'story'].includes(step.kind)).length;
      link.append(node('span', 'study-kind', entry.status), node('strong', '', entry.title),
        node('span', 'study-hint', '读到 ' + entry.read + ' / ' + entry.pages + ' 页 · ' + draftCount + ' 稿'));
      studioBox.append(link);
    }
    studioBox.append(node('p', 'study-hint', '搭档专属。每天有空时走一步，重启不会补写错过的日子。关闭面板后，未提交的材料会清空。'));
    window.XiyinRoom?.choices(studioBox, data);
    return;
  }
  const act = (action, args = {}) => loadStudio({id, action, ...args}, action === 'remove' ? null : id);
  top.append(button('‹ 回到书房', () => renderStudio()), button('刷新进度', () => loadStudio(null, id)));
  studioBox.append(node('h3', 'study-title', current.title),
    node('p', 'study-hint', current.status + ' · 第 ' + current.read + ' / ' + current.pages + ' 页'),
    studyPanel('翻看原文', node('p', 'study-text', current.text)));
  const controls = node('div', 'study-actions');
  const stopped = ['pause', 'abandon', 'shelved'].includes(current.state);
  if (stopped) controls.append(button('重新拾起', () => act('resume')));
  else {
    controls.append(button('再读一遍', () => act('reread')), button('暂时搁下', () => act('pause')));
    if (current.state !== 'complete') controls.append(button('放下这篇', () => act('abandon')));
  }
  studioBox.append(controls);
  window.XiyinRoom?.path(studioBox, current);
  const editor = node('div', 'study-editor');
  const approved = current.approved === true;
  const name = data.model || '暂未配置';
  editor.append(node('p', 'study-hint', '当前模型为 ' + name + '。允许后，仅将这篇材料、选句、前稿和写作方向发给模型。每周回看，至多三稿，每篇最多尝试五次。全书房每天最多一次，可能产生接口费用。'));
  if (current.author && !approved) editor.append(node('p', 'study-hint', '模型已变更，自动写作暂停。'));
  if (current.result) editor.append(node('p', '', current.result));
  if (current.author) editor.append(button('停止模型写作', () => act('author', {allow: false})));
  if (!approved && data.model && !stopped) {
    editor.append(button('允许用 ' + name + ' 写这篇', () => act('author', {allow: true, model: data.model, consent: true}), 'primary'));
  }
  studioBox.append(studyPanel(approved ? '原创短篇 · 已允许' : '原创短篇 · 默认关闭', editor));
  const drafts = [];
  for (let i = current.steps.length - 1; i >= 0; i--) {
    const step = current.steps[i];
    const draft = ['poem', 'story'].includes(step.kind);
    const kind = {read: '初读', again: '重读', poem: '剪贴诗', story: '原创短篇'}[step.kind];
    const title = kind + (draft ? ' · 第 ' + step.version + ' 稿' : ' · 第 ' + step.page + ' 页');
    const card = node('article', draft ? 'study-card manuscript' : 'study-card');
    card.dataset.step = String(i);
    const tag = String(i) === current.saved ? '  ·  已珍藏' : '';
    card.append(node('div', 'study-kicker', step.at.slice(0, 10).replaceAll('-', '.') + '    ' + title + tag),
      node(draft ? 'p' : 'blockquote', 'study-quote', draft ? step.text : step.quote),
      node('p', 'study-line', step.note));
    if (step.connection) card.append(node('small', '', step.connection));
    if (!draft && current.readPages?.[step.page - 1]) {
      const page = studyPanel('打开第 ' + step.page + ' 页原文', node('p', 'study-text', current.readPages[step.page - 1]));
      page.classList.add('source-page');
      card.append(page);
    }
    if (step.original) window.XiyinRoom?.original(card, step, data);
    const excerpt = draft ? step.text : step.quote;
    card.append(button('引用到聊天草稿', () => {
      if (!isPartner || !conversation || writing) return;
      addQuote('书房《' + current.title + '》的' + title + '里有一段：“' + excerpt + '”');
    }));
    if (step.feedback) card.append(node('small', '', '这次试了「' + step.feedback + '」'));
    if (draft) {
      drafts.push(step);
      const links = node('div', 'study-actions');
      if (!tag) links.append(button('珍藏这一版', () => act('save', {index: i})));
      const earlier = current.steps.slice(0, i).reverse().find(s => s.kind === step.kind);
      if (earlier) card.append(studyPanel('对照上一稿', node('p', 'study-text', earlier.text)));
      if (!stopped && drafts.length === 1) {
        for (const [action, label] of [['shorten', '再短些'], ['reverse', '倒过来'], ['extend', '多写一点']]) {
          links.append(button(label, () => act(action)));
        }
      }
      card.append(links);
    }
    studioBox.append(card);
  }
  if (current.feedback) studioBox.insertBefore(node('p', 'study-hint', '留给下次动笔的建议已收好。'), controls);
  if (!current.steps.length) studioBox.append(node('p', 'study-hint', '这篇已经收好。等她有精神再读，暂时没有笔记。'));
  const remove = node('div', 'study-editor');
  remove.append(node('p', 'study-hint', '删除这一篇的书房原文、笔记、各版手稿和依赖它的项目记录。已发出的聊天内容不会跟着删除。'),
    button('确认从书房删除', () => act('remove'), 'quiet danger'));
  studioBox.append(studyPanel('移除这篇材料', remove));
}

studioTab.addEventListener('click', () => loadStudio());
shelfTab.addEventListener('click', () => {
  clearStudio();
  if (books.length) showShelf();
  else byId('open-books').click();
});

function clearBooks() {
  clearStudio();
  byId('reading-tabs').hidden = true;
  libraryVersion++;
  books = [];
  book = null;
  bookmarks.clear();
  shelf.replaceChildren();
  shelf.hidden = false;
  pageBox.hidden = true;
  readerStatus.textContent = '';
  byId('book-title').textContent = byId('book-text').textContent = '';
}

function showShelf() {
  book = null;
  readerStatus.textContent = '';
  pageBox.hidden = true;
  shelf.hidden = false;
  shelf.replaceChildren(...books.map((entry, i) => {
    const card = button('', () => openPage(entry, bookmarks.get(entry) || 0), 'book-link');
    card.append(node('span', 'book-index', String(i + 1).padStart(2, '0')),
      node('span', 'book-name', entry.title),
      node('span', 'book-place', bookmarks.has(entry) ?
        '读到第 ' + (bookmarks.get(entry) + 1) + ' 段' : entry.pages.length + ' 段'));
    return card;
  }));
  reader.scrollTop = 0;
}

function openPage(entry, page) {
  if (!entry || !entry.pages[page]) return;
  book = entry;
  bookmarks.set(book, page);
  shelf.hidden = true;
  pageBox.hidden = false;
  readerStatus.textContent = '';
  byId('book-title').textContent = entry.title;
  byId('book-text').textContent = entry.pages[page];
  byId('page-number').textContent = (page + 1) + ' / ' + entry.pages.length;
  byId('back-page').disabled = page === 0;
  byId('next-page').disabled = page === entry.pages.length - 1;
  byId('discuss').textContent = selection ? '切回聊天并引用' : '聊聊这段';
  reader.scrollTop = 0;
}

byId('open-books').addEventListener('click', async () => {
  if (!conversation) return;
  byId('reading-tabs').hidden = !isPartner;
  clearStudio();
  if (!reader.open) reader.showModal();
  if (book) return openPage(book, bookmarks.get(book));
  if (books.length) return showShelf();
  const version = ++libraryVersion;
  readerStatus.textContent = '正在打开书架…';
  try {
    const data = await request('/books');
    if (version !== libraryVersion) return;
    books = data.books;
    showShelf();
  } catch (error) {
    if (version === libraryVersion) readerStatus.textContent = error.status ? error.message : '书架暂时打不开，请稍后再试。';
  }
});
reader.addEventListener('close', () => {
  if (reader.open) return;
  libraryVersion++;
  clearStudio();
  readerStatus.textContent = '';
});
byId('shelf').addEventListener('click', () => {
  const index = books.indexOf(book);
  showShelf();
  shelf.children[index]?.focus();
});
byId('back-page').addEventListener('click', () => openPage(book, bookmarks.get(book) - 1));
byId('next-page').addEventListener('click', () => openPage(book, bookmarks.get(book) + 1));
byId('discuss').addEventListener('click', () => {
  if (!book || !conversation) return;
  addQuote('《' + book.title + '》里有一段：“' + book.pages[bookmarks.get(book)] + '”');
});

function addQuote(quote) {
  const draft = message.value;
  if (selection && draft.trim()) {
    readerStatus.textContent = '有一条还没发出的 PDF 问题，请先处理草稿再切回普通聊天。';
    return;
  }
  const next = draft ? draft + '\n' + quote : quote + '\n你读到这里，会怎么想？';
  if (draft.includes(quote) || next.length > message.maxLength) {
    readerStatus.textContent = draft.includes(quote) ? '这段已经在草稿里了。' : '加上这段会超出字数，请先缩短草稿。';
    return;
  }
  if (selection) updateSelection(null);
  message.value = next;
  reader.close();
  message.focus();
  message.setSelectionRange(next.length, next.length);
}

function setConnection(interrupted) {
  if (interrupted && shell.dataset.offline !== 'true') window.XiyinRoom?.invalidate();
  shell.dataset.offline = String(interrupted);
  byId('connection').textContent = interrupted ? '连接中断，正在重连' : '';
}

async function openResult(turnId) {
  const version = sessionVersion;
  try {
    await request('/turns/' + encodeURIComponent(turnId) + '/opened', {method: 'POST'});
    if (version !== sessionVersion) return;
    await refresh();
    if (version !== sessionVersion) return;
    const turn = [...timeline.children].find(row => row.dataset.turnId === turnId);
    if (turn) {
      turn.tabIndex = -1;
      turn.focus();
    }
  } catch (error) {
    if (version === sessionVersion) byId('notice').textContent = error.message;
  }
}

function updateFollowups(followups) {
  const signature = JSON.stringify(followups);
  if (signature === followupSnapshot) return;
  followupSnapshot = signature;
  byId('followups').hidden = !followups.length;
  byId('followup-items').replaceChildren(...followups.map(item => {
    const row = node('li');
    row.append(node('span', '', item.text));
    if (item.kind === 'open') row.append(button('回到原话', () => openHistory(item.messageId)));
    else row.append(button('查看结果', () => openResult(item.turnId)));
    return row;
  }));
}

// 桌面快捷方式只在会话确认后打开面板。既不接收凭证、台词或网址，也不代替用户操作开关。
function openShortcut() {
  const panel = window.location.hash;
  if (!conversation || (panel !== '#voice' && panel !== '#books')) return;
  window.history.replaceState(window.history.state, '', window.location.pathname + window.location.search);
  if (document.querySelector('dialog[open]') || window.XiyinRoom?.isCompanion?.()) return;
  if (panel === '#voice' && !isPartner) {
    byId('notice').textContent = '声音与表情仅向搭档开放。';
    return;
  }
  showOptions(false);
  byId(panel === '#voice' ? 'open-presence' : 'open-books').click();
}

async function refresh({waitFor = ''} = {}) {
  if (changingPassword) return;
  const version = ++refreshVersion;
  try {
    const state = await request('/state', waitFor ? {headers: {'X-Wait-Reply': waitFor}} : {});
    if (version !== refreshVersion) return;
    const followLatest = conversation !== state.conversation || isNearLatest();
    if (conversation !== state.conversation || isPartner !== (state.role === '搭档')) {
      if (conversation !== null) setSession(false);
      conversation = state.conversation;
      items = state.items;
      selection = chooseInitialAttachment();
    }
    isPartner = state.role === '搭档';
    const available = isPartner && state.voiceEnabled === true && typeof Audio === 'function';
    const trial = available && state.voiceCandidate === true;
    const fifth = available && state.voiceFifth === true;
    const sixth = available && state.voiceSixth === true;
    if (hostVoiceEnabled !== available || trialVoiceEnabled !== trial ||
        fifthVoiceEnabled !== fifth || sixthVoiceEnabled !== sixth) {
      hostVoiceEnabled = available;
      trialVoiceEnabled = trial;
      fifthVoiceEnabled = fifth;
      sixthVoiceEnabled = sixth;
      if (!available && activeSpeech?.audio) stopReading();
      updateVoices();
    }
    if (historyRevision !== null && historyRevision !== state.historyRevision) {
      stopReading();
      playback.clear();
      window.XiyinMic?.close();
      window.XiyinRoom?.invalidate();
      if (openMemorySource) source.close();
      if (historyDialog.open) historyDialog.close();
    }
    historyRevision = state.historyRevision ?? null;
    updateFollowups(state.followups ?? []);
    const matchedView = /^[a-f0-9]{20}$/.test(state.legacyView || '') ? state.legacyView : null;
    if (legacyView !== matchedView) {
      if (historyDialog.open) historyDialog.close();
      legacyView = matchedView;
    }
    const signature = JSON.stringify(state);
    byId('identity').textContent = state.production ? state.role : state.role + ' · 隔离会话';
    byId('push').hidden = !(state.pushEnabled && 'PushManager' in window && 'serviceWorker' in navigator);
    byId('open-password').hidden = !state.canChangePassword;
    setConnection(false);
    // Give the timeline a layout box before its first scroll.
    setSession(true);
    window.XiyinMic?.update(isPartner && state.speechInput === true);
    window.XiyinRoom?.update(isPartner, state.studioRevision);
    if (signature !== lastSnapshot) {
      items = state.items;
      for (const id of playback.keys()) {
        if (!items.some(item => item.id === id && item.status === 'ready')) playback.delete(id);
      }
      if (activeSpeech && activeSpeech.id !== 'preview' && !items.some(item => item.id === activeSpeech.id)) stopReading();
      newReplies(items);
      lastSnapshot = signature;
      if (openAttachment && !items.some(item => item.kind === 'attachment' && item.id === openAttachment)) {
        source.close();
        byId('source-text').textContent = '';
        openAttachment = null;
      }
      if (pending && items.some(item => item.kind === 'turn' && item.id === pending.requestId)) {
        if (message.value.trim() === pending.text) message.value = '';
        pending = null;
      }
      render(followLatest);
    }
    openShortcut();
  } catch (error) {
    if (version !== refreshVersion) return;
    if (error.status === 401) {
      if (byId('login').hidden) setSession(false);
      setConnection(false);
    } else {
      setConnection(true);
      if (conversation === null) byId('login').hidden = false;
    }
  }
}

async function change(item, action) {
  const kind = item.kind === 'turn' ? 'turns' : 'attachments';
  try {
    await request(`/${kind}/${item.id}/${action}`, { method: 'POST' });
    if (action === 'delete' && selection === item.id) updateSelection(null);
    await refresh();
  } catch (error) {
    byId('notice').textContent = error.message;
  }
}

function fileCard(item) {
  const card = node('article', 'file');
  card.dataset.selected = item.id === selection;
  const heading = node('div', 'file-head');
  const fileIcon = node('span', 'file-icon', 'PDF');
  fileIcon.setAttribute('aria-hidden', 'true');
  const details = node('div');
  details.append(node('span', 'file-name', item.fileName),
    node('p', 'state', item.status === 'ready' ? `PDF · ${item.pageCount} 页` : statuses[item.status]));
  heading.append(fileIcon, details);
  card.append(heading);
  const actions = node('div', 'file-actions');
  if (item.status === 'ready' && item.id !== selection) {
    actions.append(button('引用这份 PDF', () => {
      updateSelection(item.id);
      setDock(false);
      message.focus();
    }));
  } else if (['queued', 'running'].includes(item.status)) {
    actions.append(button('取消提取', () => change(item, 'cancel')));
  } else if (item.status === 'failed') {
    card.append(node('p', 'error', item.error));
    actions.append(button('重试提取', () => change(item, 'retry')));
  }
  if (item.status === 'ready' || item.status === 'failed') {
    actions.append(button('删除 PDF', () => {
      if (window.confirm('删除这份 PDF 及其问答记录？')) change(item, 'delete');
    }));
  }
  if (actions.children.length) card.append(actions);
  return card;
}

async function readSource(citation) {
  const version = sessionVersion;
  const readVersion = ++sourceVersion;
  openAttachment = citation.attachmentId;
  openMemorySource = false;
  byId('memory-source-items').replaceChildren();
  byId('source-title').textContent = `${citation.fileName} · 第 ${citation.page} 页`;
  byId('source-text').textContent = '正在读取…';
  if (!source.open) source.showModal();
  try {
    const page = await request(`/attachments/${citation.attachmentId}/pages/${citation.page}`);
    if (version === sessionVersion && readVersion === sourceVersion && openAttachment === citation.attachmentId) {
      byId('source-text').textContent = page.text;
    }
  } catch (error) {
    if (version === sessionVersion && readVersion === sourceVersion && openAttachment === citation.attachmentId) {
      byId('source-text').textContent = error.message;
    }
  }
}

async function readMemorySource(messageId, slot) {
  const version = sessionVersion;
  const readVersion = ++sourceVersion;
  openAttachment = null;
  openMemorySource = true;
  byId('source-title').textContent = '记忆出处';
  byId('source-text').textContent = '正在读取…';
  byId('memory-source-items').replaceChildren();
  if (!source.open) source.showModal();
  const current = () => version === sessionVersion && readVersion === sourceVersion && source.open;
  try {
    const result = await request('/sources/' + messageId + '/' + slot);
    if (!current()) return;
    byId('source-title').textContent = '记忆出处 · ' + result.origin;
    byId('source-text').textContent = result.messages.length ? '' : '这条旧记忆暂时找不到原话。';
    for (const entry of result.messages) {
      const row = node('li', 'history-row');
      row.append(node('div', 'caption', (entry.role === 'user' ? '你' : speakerName) + ' · ' + entry.ts),
        node('p', '', entry.text + (entry.clipped ? '…' : '')),
        button('打开原对话', () => openHistory(entry.id)));
      byId('memory-source-items').append(row);
    }
  } catch (error) {
    if (current()) byId('source-text').textContent = error.message;
  }
}

source.addEventListener('close', () => {
  if (source.open) return;
  sourceVersion++;
  openAttachment = null;
  openMemorySource = false;
  byId('source-text').textContent = '';
  byId('memory-source-items').replaceChildren();
});

function memoryLinks(messageId, slots) {
  if (!slots?.length) return null;
  const links = node('div', 'memory-links');
  for (const slot of slots) {
    const cue = slots.length === 1 ? '记忆出处' : '记忆出处 ' + slot;
    links.append(button(cue, () => readMemorySource(messageId, slot), 'citation'));
  }
  return links;
}

function formattedReply(item) {
  const reply = node('p', 'reply');
  const citations = new Map((item.citations ?? []).map(citation => [citation.page, citation]));
  let cursor = 0;
  for (const match of item.reply.matchAll(/\[p\.([1-9][0-9]{0,3})\]/g)) {
    const citation = citations.get(Number(match[1]));
    if (!citation) continue;
    const end = match.index + match[0].length;
    const punctuation = item.reply.slice(end).match(/^[。！？、，；：,.!?;:]+/)?.[0] ?? '';
    const mark = node('span', 'citation-wrap');
    mark.append(button(`第 ${citation.page} 页`, () => readSource(citation), 'citation'), punctuation);
    reply.append(item.reply.slice(cursor, match.index), mark);
    cursor = end + punctuation.length;
  }
  reply.append(item.reply.slice(cursor));
  return reply;
}

function toolText(tool) {
  const labels = Object.hasOwn(toolLabels, tool.name) ? toolLabels[tool.name] : toolLabels.other;
  return labels[tool.status];
}

function turnFeedback(item, tools) {
  if (item.status === 'failed') return { text: item.error ?? '这轮没能完成，可以再试一次。', tone: 'failed' };
  if (item.status === 'cancelled') return { text: '我停下了。' };
  if (item.status === 'queued') return { text: '这条已收到，还在等处理。' };
  if (item.status === 'committing') return { text: '我正在保存这轮回复。' };
  const last = tools.at(-1);
  if (item.status === 'running') {
    const active = tools.findLast(tool => tool.status === 'running');
    if (active) return { text: toolText(active), tone: Object.hasOwn(toolLabels, active.name) ? 'working' : 'quiet' };
    if (last) return { text: `${toolText(last)}，我接着整理回复。`, tone: last.status };
    return { text: item.attachmentId ? '我先看看这份 PDF。' : '我在准备这轮回复。', tone: 'working' };
  }
  if (item.status !== 'ready') return null;
  if (item.citations?.length) return { text: '出处在回复里。' };
  if (last && last.status !== 'running') return { text: toolText(last), tone: last.status };
  return null;
}

function setFeedbackMotion(enabled) {
  shell.dataset.feedbackMotion = enabled ? 'on' : 'off';
  byId('tool-motion').checked = enabled;
  for (const input of timeline.querySelectorAll('.feedback-motion input')) input.checked = enabled;
  try { localStorage.setItem(motionKey, shell.dataset.feedbackMotion); } catch { /* Current page keeps the setting. */ }
}

function turnDetails(item, tools, open) {
  const details = node('details', 'feedback-details');
  details.open = open;
  const summary = node('summary', 'quiet', '处理详情');
  summary.dataset.control = 'details';
  details.append(summary);
  if (tools.length) {
    const list = node('ul', 'tools');
    list.setAttribute('aria-label', '工具状态');
    for (const tool of tools) {
      const interrupted = item.status !== 'running' && tool.status === 'running';
      const chip = node('li', '', interrupted ? '这一步未收到结果' : toolText(tool));
      chip.dataset.status = interrupted ? 'quiet' : tool.status;
      list.append(chip);
    }
    details.append(list);
  }
  if (item.todos?.length) {
    const progress = node('section', 'task-progress');
    progress.setAttribute('aria-label', '任务进度');
    const working = item.status === 'running';
    progress.append(node('h3', '', working ? '我在按这几步处理' : '这轮的步骤记录'));
    const steps = node('ol');
    const states = { pending: '待处理', in_progress: working ? '进行中' : '进行到这里', completed: '已完成' };
    for (const step of item.todos) {
      const row = node('li');
      row.dataset.status = step.status;
      row.append(node('span', '', step.content), node('span', 'step-state', states[step.status]));
      steps.append(row);
    }
    progress.append(steps);
    details.append(progress);
  }
  const motion = node('label', 'feedback-motion');
  const input = node('input');
  input.type = 'checkbox';
  input.dataset.control = 'motion';
  input.checked = shell.dataset.feedbackMotion !== 'off';
  input.addEventListener('change', () => setFeedbackMotion(input.checked));
  motion.append(input, '状态动效');
  details.append(motion);
  return details;
}

function turnCard(item, documents, detailsOpen) {
  const section = node('article', 'turn');
  section.dataset.turnId = item.id;
  const user = node('div', 'user');
  if (item.attachmentId) {
    const fileName = documents.get(item.attachmentId)?.fileName ?? item.citations?.[0]?.fileName ?? 'PDF';
    user.append(node('p', 'caption', fileName));
  }
  user.append(node('p', '', item.text));
  section.append(user);
  const latest = new Map();
  for (const tool of item.tools ?? []) {
    if (!['running', 'ready', 'failed'].includes(tool.status) || typeof tool.callId !== 'string') continue;
    latest.delete(tool.callId);
    latest.set(tool.callId, tool);
  }
  const tools = [...latest.values()];
  const status = turnFeedback(item, tools);
  const assistant = node('div', 'assistant');
  const icon = avatar('reply-avatar');
  const content = node('div', 'assistant-content');
  if (status) {
    const line = node('p', 'assistant-feedback', status.text);
    line.dataset.tone = status.tone ?? 'quiet';
    if (item.status === 'running') line.setAttribute('role', 'status');
    icon.dataset.tone = line.dataset.tone;
    content.append(line);
  }
  if (tools.length || item.todos?.length || status?.tone === 'working') content.append(turnDetails(item, tools, detailsOpen));
  if (item.status === 'ready') {
    const bubble = formattedReply(item);
    if (isPartner && !item.attachmentId && shell.dataset.presence !== 'text') {
      const line = node('div', 'reply-line');
      line.append(bubble, readButton(item));
      const progress = node('small', 'playback-result');
      progress.hidden = true;
      content.append(line, progress);
      if (item.presence) {
        const motion = nextMotion === item.id && shell.dataset.presence === 'motion';
        const signal = face(item.presence.expression, motion ? item.presence.gesture : 'still');
        signal.classList.add('reply-expression');
        assistant.append(signal);
      }
    } else {
      content.append(bubble);
    }
    const links = memoryLinks(item.messageId, item.memorySources);
    if (links) content.append(links);
  }
  if (['queued', 'running'].includes(item.status)) content.append(button('取消回复', () => change(item, 'cancel')));
  if (item.status === 'failed') content.append(button('重试回复', () => change(item, 'retry')));
  if (content.children.length) {
    assistant.append(icon, content);
    section.append(assistant);
  }
  return section;
}

function isNearLatest() {
  return timeline.scrollHeight - timeline.scrollTop - timeline.clientHeight < 140;
}

function render(followLatest = isNearLatest()) {
  const scrollTop = timeline.scrollTop;
  const documents = new Map(items.filter(item => item.kind === 'attachment').map(item => [item.id, item]));
  const files = byId('files');
  files.replaceChildren(...[...documents.values()].reverse().map(fileCard));
  files.hidden = documents.size === 0;
  byId('file-empty').hidden = documents.size > 0;
  const turns = items.filter(item => item.kind === 'turn');
  if (turns.length) {
    const openDetails = new Set([...timeline.querySelectorAll('.feedback-details[open]')]
      .map(details => details.closest('.turn').dataset.turnId));
    const focused = document.activeElement;
    const control = focused?.dataset.control;
    // “查看结果”的回执和定时刷新可能同时完成。替换节点时也要保留整条回复的焦点。
    const focusedTurn = (control || focused?.matches('.turn')) ? focused.closest('.turn')?.dataset.turnId : null;
    timeline.replaceChildren(...turns.map(item => turnCard(item, documents, openDetails.has(item.id))));
    nextMotion = null;
    speechControls();
    if (focusedTurn) {
      const turn = [...timeline.children].find(row => row.dataset.turnId === focusedTurn);
      if (turn && !control) turn.tabIndex = -1;
      const target = control ? turn?.querySelector(`[data-control="${control}"]`) : turn;
      target?.focus({ preventScroll: true });
    }
  } else {
    const empty = node('div', 'empty');
    const starters = node('div', 'starters');
    if (isPartner) {
      for (const [label, question] of [['聊聊今天', '你今天过得怎么样？'], ['听她聊书', '你最近在读什么？']]) {
        starters.append(button(label, () => {
          if (selection) {
            byId('notice').textContent = '先切回普通聊天，就可以和' + speakerName + '聊日常了。';
            return;
          }
          if (!message.value) message.value = question;
          message.focus();
        }, 'starter'));
      }
    }
    starters.append(button('翻翻书架', () => byId('open-books').click(), 'starter'));
    empty.append(avatar('welcome-avatar'), node('h2', '', '和' + speakerName + '聊聊'),
      node('p', '', '今天，想从哪里说起？'), starters);
    timeline.replaceChildren(empty);
  }
  const selected = documents.get(selection);
  const selectionBox = byId('selection');
  selectionBox.hidden = !selection;
  selectionBox.replaceChildren();
  if (selection) {
    const label = selected ? `${selected.fileName} · ${statuses[selected.status]}` : '附件暂不可用';
    const attachment = node('span', '', label);
    if (selected?.status === 'ready') attachment.append(node('span', 'caption', ` · PDF · ${selected.pageCount} 页`));
    selectionBox.append(attachment,
      button('切回普通聊天', () => updateSelection(null)));
  }
  byId('send').disabled = sending || Boolean(selection && selected?.status !== 'ready');
  const uploadControl = byId('upload-control');
  uploadControl.hidden = !upload && !retryFile;
  uploadControl.textContent = upload ? '取消上传' : '重试上传';
  byId('attach').disabled = Boolean(upload);
  if (turns.length) timeline.scrollTop = followLatest ? timeline.scrollHeight : scrollTop;
}

async function uploadPDF(file) {
  const version = sessionVersion;
  const controller = new AbortController();
  upload = controller;
  retryFile = null;
  byId('notice').textContent = '正在上传 PDF…';
  render();
  try {
    const result = await request('/attachments', {
      method: 'POST', body: file, signal: AbortSignal.any([controller.signal, AbortSignal.timeout(15000)]),
      headers: { 'Content-Type': 'application/pdf', 'X-File-Name': encodeURIComponent(file.name) },
    });
    if (version !== sessionVersion) return;
    byId('notice').textContent = '';
    updateSelection(result.id);
    await refresh();
  } catch (error) {
    if (version !== sessionVersion) return;
    if (controller.signal.aborted) {
      byId('notice').textContent = '已停止上传。';
    } else {
      retryFile = error.status === 413 || error.status === 415 ? null : file;
      byId('notice').textContent = error.status ? error.message : '上传中断，请重试。';
    }
  } finally {
    if (upload === controller) upload = null;
    render();
  }
}

byId('attach').addEventListener('click', () => byId('pdf').click());
byId('pdf').addEventListener('change', event => {
  const file = event.target.files[0];
  event.target.value = '';
  if (file) uploadPDF(file);
});
byId('upload-control').addEventListener('click', () => {
  if (upload) upload.abort();
  else if (retryFile) uploadPDF(retryFile);
});

message.addEventListener('keydown', event => {
  if (event.key === 'Enter' && !event.isComposing && (event.ctrlKey || event.metaKey)) {
    event.preventDefault();
    composer.requestSubmit();
  }
});
composer.addEventListener('submit', async event => {
  event.preventDefault();
  const text = message.value.trim();
  if (!text || sending || byId('send').disabled) return;
  const attachmentId = items.some(item => item.kind === 'attachment' && item.id === selection) ? selection : null;
  if (pending?.text !== text || pending.attachmentId !== attachmentId) {
    pending = { requestId: crypto.randomUUID(), attachmentId, text };
  }
  const version = sessionVersion;
  sending = true;
  stopReading();
  window.XiyinRoom?.thinking();
  pendingReading = isPartner && !attachmentId ? pending.requestId : null;
  byId('notice').textContent = '';
  render();
  try {
    const warmVoice = pendingReading && !document.hidden && speechEnabled && hostVoiceEnabled &&
      shell.dataset.presence !== 'text' && byId('auto-speak').checked && siteVoice();
    await request('/turns', {method: 'POST', json: pending, headers: warmVoice ? {'X-Voice-Prepare': warmVoice} : {}});
    if (version !== sessionVersion) return;
    if (message.value.trim() === text) message.value = '';
    pending = null;
    await refresh();
    if (warmVoice && pendingReading && version === sessionVersion && !document.hidden) {
      clearTimeout(pollTimer);
      ++polling;
      pollTimer = setTimeout(poll, 80);
    }
    timeline.scrollTop = timeline.scrollHeight;
  } catch (error) {
    if (version === sessionVersion) byId('notice').textContent = error.status ? error.message : '未确认发送，再次发送可重试。';
  } finally {
    sending = false;
    // 快速完成的回复可能在上一次刷新就已出现。只恢复发送按钮，保留正在播放的动作。
    byId('send').disabled = Boolean(selection && items.find(item => item.id === selection)?.status !== 'ready');
  }
});

byId('login').addEventListener('submit', async event => {
  event.preventDefault();
  if (byId('enter').disabled) return;
  byId('enter').disabled = true;
  revealToken(false);
  try {
    const token = byId('token').value.trim();
    await request('/login', { method: 'POST', json: { token } });
    byId('token').value = '';
    byId('login-error').textContent = '';
    await poll();
  } catch (error) {
    byId('login-error').textContent = error.status ? error.message : '暂时连不上服务器，请稍后再试。';
  } finally {
    byId('enter').disabled = false;
  }
});
byId('logout').addEventListener('click', async () => {
  try {
    await request('/logout', { method: 'POST' });
    refreshVersion++;
    setSession(false);
  } catch (error) {
    byId('notice').textContent = error.message;
  }
});

byId('open-password').addEventListener('click', () => passwordDialog.showModal());
passwordDialog.addEventListener('close', () => {
  passwordForm.reset();
  byId('password-error').textContent = '';
});
passwordForm.addEventListener('submit', async event => {
  event.preventDefault();
  if (changingPassword) return;
  const password = byId('new-password').value;
  const feedback = byId('password-error');
  if (password !== byId('repeat-password').value) {
    feedback.textContent = '两次输入的新口令不一致。';
    return;
  }
  feedback.textContent = '';
  changingPassword = true;
  refreshVersion++;
  byId('save-password').disabled = true;
  try {
    await request('/partner-password', {
      method: 'POST', json: { current: byId('current-password').value.trim(), password },
    });
    passwordDialog.close();
    byId('notice').textContent = '口令已更新。其他设备需要用新口令登录。';
  } catch (error) {
    feedback.textContent = error.status ? error.message : '无法确认修改。请重试或用新口令重新登录。';
  } finally {
    changingPassword = false;
    byId('save-password').disabled = false;
    await refresh();
  }
});

byId('push').addEventListener('click', async () => {
  try {
    const [{publicKey}, registration] = await Promise.all([request('/push/status'), navigator.serviceWorker.ready]);
    const encoded = publicKey.replace(/-/g, '+').replace(/_/g, '/');
    const key = Uint8Array.from(atob(encoded), char => char.charCodeAt(0));
    const subscription = await registration.pushManager.getSubscription() ||
      await registration.pushManager.subscribe({userVisibleOnly: true, applicationServerKey: key});
    await request('/push/subscribe', {method: 'POST', json: subscription.toJSON()});
    byId('notice').textContent = '此设备已订阅通知。';
  } catch (error) {
    byId('notice').textContent = error.message;
  }
});

let pollTimer = null;
let polling = 0;
window.addEventListener('online', poll);
window.addEventListener('hashchange', refresh);
window.addEventListener('offline', () => setConnection(true));
document.addEventListener('visibilitychange', () => { if (!document.hidden) poll(); });
async function poll() {
  clearTimeout(pollTimer);
  const ticket = ++polling;
  const started = performance.now();
  const waitFor = pendingReading && byId('auto-speak').checked && siteVoice() ? pendingReading : '';
  if (!document.hidden && navigator.onLine) await refresh({waitFor});
  else if (!navigator.onLine) {
    if (!conversation) byId('login').hidden = false;
    setConnection(true);
  }
  const interval = waitFor && pendingReading === waitFor ? Math.max(70, 750 - (performance.now() - started)) : 750;
  if (ticket === polling) pollTimer = setTimeout(poll, document.hidden || !conversation ? 15000 : interval);
}
poll();

if ('serviceWorker' in navigator) {
  navigator.serviceWorker.register('/sw.js', { updateViaCache: 'none' }).catch(() => {});
}
