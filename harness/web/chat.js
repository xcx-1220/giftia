'use strict';

const byId = id => document.getElementById(id);
const api = '/api/web';
const shell = document.querySelector('.shell');
const timeline = byId('timeline');
const composer = byId('composer');
const message = byId('message');
const source = byId('source');
const historyDialog = byId('history-dialog');
const passwordDialog = byId('password-dialog');
const passwordForm = byId('password-form');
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
  const image = node('img', className);
  image.src = '/icons/icon-192.png';
  image.alt = '';
  return image;
}

function setDock(open) {
  byId('attachment-dock').classList.toggle('is-open', open);
  byId('open-files').setAttribute('aria-expanded', String(open));
}

byId('open-files').addEventListener('click', () => setDock(byId('open-files').getAttribute('aria-expanded') !== 'true'));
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
  byId('login').hidden = connected;
  byId('chat').hidden = !connected;
  byId('logout').hidden = !connected;
  byId('open-history').hidden = !connected;
  byId('open-files').hidden = !connected;
  byId('identity').hidden = !connected;
  if (connected) return;
  byId('push').hidden = true;
  byId('open-password').hidden = true;
  if (upload) upload.abort();
  byId('identity').textContent = '';
  isPartner = false;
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
      row.append(node('div', 'caption', item.role === 'me' ? '你' : '艾拉'), node('p', '', item.text));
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
      row.append(node('div', 'caption', `${item.role === 'user' ? '你' : '艾拉'} · ${item.ts}`),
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
  selection = id;
  if (conversation) sessionStorage.setItem('isla-pdf-' + conversation, id ?? '');
  render();
}

function chooseInitialAttachment() {
  const stored = sessionStorage.getItem('isla-pdf-' + conversation);
  if (stored !== null) return stored || null;
  const previous = items.findLast(item => item.kind === 'turn' && item.attachmentId);
  return previous?.attachmentId ?? null;
}

function setConnection(interrupted) {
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

async function refresh() {
  if (changingPassword) return;
  const version = ++refreshVersion;
  try {
    const state = await request('/state');
    if (version !== refreshVersion) return;
    const followLatest = conversation !== state.conversation || isNearLatest();
    if (conversation !== state.conversation) {
      if (conversation !== null) setSession(false);
      conversation = state.conversation;
      items = state.items;
      selection = chooseInitialAttachment();
    }
    isPartner = state.role === '搭档';
    if (historyRevision !== null && historyRevision !== state.historyRevision) {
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
    if (signature !== lastSnapshot) {
      items = state.items;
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
      row.append(node('div', 'caption', (entry.role === 'user' ? '你' : '艾拉') + ' · ' + entry.ts),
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
  const citations = new Map(item.citations.map(citation => [citation.page, citation]));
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
    content.append(formattedReply(item));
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
    const focusedTurn = control ? focused.closest('.turn')?.dataset.turnId : null;
    timeline.replaceChildren(...turns.map(item => turnCard(item, documents, openDetails.has(item.id))));
    if (focusedTurn) {
      const turn = [...timeline.children].find(row => row.dataset.turnId === focusedTurn);
      turn?.querySelector(`[data-control="${control}"]`)?.focus({ preventScroll: true });
    }
  } else {
    const empty = node('div', 'empty');
    const starters = node('div', 'starters');
    starters.append(button('读一份 PDF', () => byId('pdf').click(), 'starter'));
    if (isPartner) starters.append(button('做个小计算', () => {
      if (!message.value) message.value = '帮我算一下 ';
      message.focus();
    }, 'starter'));
    empty.append(avatar('welcome-avatar'), node('h2', '', '和艾拉聊聊'),
      node('p', '', '今天想聊些什么？'), starters);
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
  byId('notice').textContent = '';
  render();
  try {
    await request('/turns', { method: 'POST', json: pending });
    if (version !== sessionVersion) return;
    if (message.value.trim() === text) message.value = '';
    pending = null;
    await refresh();
    timeline.scrollTop = timeline.scrollHeight;
  } catch (error) {
    if (version === sessionVersion) byId('notice').textContent = error.status ? error.message : '未确认发送，再次发送可重试。';
  } finally {
    sending = false;
    render();
  }
});

byId('login').addEventListener('submit', async event => {
  event.preventDefault();
  try {
    const token = byId('token').value.trim();
    await request('/login', { method: 'POST', json: { token } });
    byId('token').value = '';
    byId('login-error').textContent = '';
    await refresh();
  } catch (error) {
    byId('login-error').textContent = error.message;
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

window.addEventListener('online', refresh);
window.addEventListener('offline', () => setConnection(true));
document.addEventListener('visibilitychange', () => { if (!document.hidden) refresh(); });
async function poll() {
  await refresh();
  setTimeout(poll, document.hidden ? 2500 : 750);
}
poll();

if ('serviceWorker' in navigator) {
  navigator.serviceWorker.register('/sw.js', { updateViaCache: 'none' }).catch(() => {});
}
