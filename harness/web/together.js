'use strict';

// All page selections, preview highlights and confirmation panels belong to this one
// studio view. Only an explicit action can send a bookmark, a topic or a draft choice.
(() => {
  const date = at => at?.slice(0,10).replaceAll('-', '.') || '';
  const label = page => '第 ' + page + ' 页';
  function focusAfterRender(target, block='start') {
    requestAnimationFrame(() => {
      if (!target.isConnected || !reader.open || reader.hasAttribute('data-checking')) return;
      target.tabIndex = -1;
      target.focus({preventScroll:true});
      target.scrollIntoView({block});
    });
  }
  function confirmPanel(title, warning, submit, action) {
    const box = node('div', 'study-editor');
    const panel = studyPanel(title, box);
    panel.classList.add('undo-panel');
    const cancel = () => {
      panel.open = false;
      panel.querySelector('summary').focus({preventScroll:true});
    };
    box.append(node('p','study-hint',warning), button(submit,action,'quiet danger'), button('返回',cancel));
    return panel;
  }
  function readable(item) {
    const pages = item.reading?.pages;
    return Array.isArray(pages) && pages.length && pages.length === item.pages;
  }
  function caption(item) {
    if (!readable(item)) return '';
    const {partner,enabled,together,canTalk} = item.reading;
    return [item.pages + ' 页', partner ? '我读到 ' + partner : '',
      item.read ? '汐音读到 ' + item.read : '',
      !enabled ? '共读暂停' : canTalk && together ? '聊到 ' + together : ''].filter(Boolean).join(' · ');
  }
  // Looking ahead is a per-book choice. The three positions above it are
  // always supplied by the server and never derived from this separate log.
  function browsing(item, act, expand) {
    const r = item.reading;
    const ahead = r.browse === true;
    const paused = r.browsePaused === true || !r.enabled || !r.canMark;
    const toggle = r.canBrowse === true && (ahead || !paused);
    const captions = {peek:'提前看了一眼',check:'回头查了一处',stay:'停在原页'};
    const visits = !paused && Array.isArray(r.visits) ? r.visits.filter(row =>
      row && Object.hasOwn(captions,row.kind) && (ahead || row.kind !== 'peek') &&
      Number.isInteger(row.from) && row.from >= 1 && row.from <= item.read &&
      Number.isInteger(row.page) && row.page >= 1 && row.page <= item.pages &&
      (row.kind === 'peek' || row.page <= item.read)) : [];
    if (!toggle && !visits.length) return;
    const body = node('div','browse-body');
    const status = paused ? '翻看已暂停' : ahead ? '允许提前翻看' : '按顺序读';
    const panel = studyPanel('汐音自己读时 · ' + status,body,Boolean(expand));
    panel.classList.add('browse-choice');
    body.append(node('p','study-hint',paused ? '这篇保留了提前翻看的许可。暂停时也可以撤回。' : ahead ?
      '她可以自己决定要不要先看后面几页。顺读进度、你的书签和上次聊到的地方都不变。' :
      '只对这篇生效。允许后，她偶尔可以往后翻一翻。跳看的页不计入顺读或共读，也不会移动你的书签。'));
    if (visits.length) {
      const log = node('ol','browse-visits');
      for (const visit of visits) {
        const line = node('li');
        const path = visit.from === visit.page ? label(visit.page) :
          '从' + label(visit.from) + '到' + label(visit.page);
        line.append(node('span','study-kicker',captions[visit.kind]),node('small','',date(visit.at)),
          node('strong','',path));
        if (visit.note) line.append(node('span','',visit.note));
        log.append(line);
      }
      body.append(log);
    }
    if (toggle) {
      const set = () => act('reading_browse',{allow:!ahead});
      body.append(ahead ? confirmPanel('停止提前翻看',
        '会一并清除这篇的翻看记录。已有的连续阅读进度、书签和共读交流保留。',
        '确认关闭并清除记录',set) : button('允许她提前翻看',set,'quiet allow-browse'));
    }
    if (expand) focusAfterRender(body,'center');
    return panel;
  }

  // A note is only as current as all of its sources. Re-resolve every page
  // against the same /studio payload. Never show a stale /room excerpt or
  // follow text provided in a title, question, note or miniature as markup.
  function questionsFor(data) {
    if (data.canRead === false || !Array.isArray(data.inquiries)) return [];
    const active = id => data.items.find(book => book.id === id && readable(book) &&
      book.reading.enabled && book.reading.canMark && !['pause','abandon','shelved'].includes(book.state));
    return data.inquiries.filter(note => note?.id && note.at && note.question && active(note.id) &&
      Array.isArray(note.refs) && note.refs.length && note.refs.every(ref =>
        Number.isInteger(ref?.page) && ref.page >= 1 && ref.page <= active(ref.id)?.read));
  }
  function questions(target, data, id) {
    const list = questionsFor(data).filter(note => !id || note.id === id);
    if (!list.length) return;
    const notes = node('div','inquiry-list');
    for (const note of list) {
      const link = button('', () => {
        if (canOpen(notes,data)) renderStudio({inquiry:{id:note.id,at:note.at}});
      },'question-link');
      link.append(node('small','study-kicker',note.stage),node('strong','',note.question));
      notes.append(link);
    }
    const title = '汐音的便笺' + (list.length > 1 ? ' · ' + list.length + ' 张' : '');
    const panel = studyPanel(title,notes,Boolean(id) || list.length === 1);
    panel.classList.add('inquiry-index');
    target.append(panel);
  }
  function canOpen(box, data) {
    return box.isConnected && studioData === data && reader.open && !studioBox.inert && isPartner &&
      !document.hidden && navigator.onLine && !reader.hasAttribute('data-checking');
  }
  function inquiry(top, data, focus) {
    const note = questionsFor(data).find(row => row.id === focus.id && row.at === focus.at);
    if (!note) return false;
    const go = destination => { if (canOpen(top,data)) renderStudio(destination); };
    top.append(button('‹ 回到书房', () => go()),button('回到这篇', () => go(note.id)));
    const card = node('article','inquiry-paper');
    const title = node('h3','',note.question);
    card.append(node('span','study-kicker',['汐音的便笺',note.stage,date(note.at)].filter(Boolean).join(' · ')),title);
    if (note.note) card.append(node('p','inquiry-note',note.note));
    const sample = note.artifact && window.XiyinWorkshop?.notebook?.(note.artifact);
    if (sample) {
      if (note.work) sample.append(studyPanel('看文字稿',node('p','inquiry-notation',note.work)));
      card.append(sample);
    } else if (note.work) card.append(node('p','inquiry-work',note.work));
    const refs = node('div','inquiry-sources');
    refs.append(node('h4','','翻过的几页'),node('p','study-hint','点书名查看原文，书签会留在原处。'));
    for (const ref of note.refs) {
      const source = data.items.find(book => book.id === ref.id);
      const link = button('',() => go({bookId:source.id,page:ref.page,inquiry:focus}),'quiet inquiry-ref');
      const unread = !source.reading.partner ? ' · 未放书签' :
        ref.page > source.reading.partner ? ' · 在书签之后' : '';
      link.append(node('strong','','《' + source.title + '》'),node('span','',label(ref.page) + unread + ' ›'));
      refs.append(link);
    }
    card.append(refs);
    studioBox.append(card);
    focusAfterRender(title,'nearest');
    return true;
  }

  function summary(item, act, expand) {
    if (!readable(item)) return;
    const r = item.reading;
    const panel = node('section','reading-pair');
    const bar = node('div','study-bar');
    bar.append(node('h4','','共读 · ' + item.pages + ' 页'),node('span','study-hint','汐音 · ' + item.status));
    panel.append(bar);
    const open = (page, note=false) => renderStudio({bookId:item.id,page,note});
    const ledger = node('div','pair-ledger');
    const rows = [
      ['我读到',r.partner,'还没放书签'],
      ['汐音读到',item.read,'还没开始'],
      ['上次聊到',r.enabled && r.canTalk ? r.together : 0,r.enabled && r.canMark ? '还没聊过' : '暂时收起'],
    ];
    rows.forEach(([title,page,empty],i) => {
      const row = node('div','pair-progress');
      const track = node('span','pair-track');
      track.setAttribute('aria-hidden','true');
      const ink = node('i');
      ink.style.width = Math.min(100,page/item.pages*100) + '%';
      track.append(ink);
      const jump = page ? button(label(page), () => open(page, i === 2)) : node('small','',empty);
      if (page) jump.setAttribute('aria-label',title + label(page));
      row.append(node('span','',title),track,jump);
      ledger.append(row);
    });
    const next = Math.min(item.pages,r.partner + 1);
    const title = r.partner ? r.partner === item.pages ? '再翻一翻' : '继续读' + label(next) : '翻开原文';
    const actions = node('div','study-actions');
    actions.append(button(title, () => open(next), 'primary open-reading'));
    if (r.canToggle) actions.append(button(r.enabled ? '暂停共读' : '恢复共读', () => {
      act('reading_toggle', {allow:!r.enabled});
    }, 'quiet reading-toggle'));
    const hint = !r.enabled ? '交流暂时收起，恢复共读后可以回看或撤回。' :
      !r.canMark ? '可以翻原文。等这篇恢复阅读，再放书签或聊一聊。' :
      '翻页不会移动书签。两个人都读过的页，可以挑个角度聊聊。';
    panel.append(ledger,actions,node('p','study-hint',hint));
    const choice = browsing(item,act,expand);
    if (choice) panel.append(choice);
    if (r.enabled && r.canMark && r.partner) panel.append(confirmPanel('清空我的书签',
      '同时撤回这篇的全部共读交流和相关后续。汐音自己的阅读进度会保留。',
      '确认清空书签', () => act('reading_mark',{page:0})));
    return panel;
  }

  function page(top, item, focus) {
    const r = item.reading;
    const n = focus.page;
    if (!readable(item) || !Number.isInteger(n) || n < 1 || n > item.pages) return false;
    const here = {bookId:item.id, page:n, inquiry:focus.inquiry};
    const live = () => top.isConnected && reader.open && isPartner && !studioBox.inert &&
      !document.hidden && !reader.hasAttribute('data-checking');
    const go = page => {
      if (live()) renderStudio({...here,page});
    };
    const act = (action,args={}) => {
      if (live()) loadStudio({id:item.id, action, page:n, ...args}, {...here,note:true});
    };
    top.classList.add('pair-nav');
    top.append(focus.inquiry ? button('‹ 回到便笺', () => {
      if (live()) renderStudio({inquiry:focus.inquiry});
    }) : button('‹ 回到这篇', () => renderStudio(item.id)));
    const jump = node('select','pair-jump');
    jump.setAttribute('aria-label','跳到指定页');
    const discussed = new Map();
    if (r.enabled && r.canTalk) {
      for (const talk of r.talks || []) {
        if (talk.page > 0 && talk.page <= Math.min(r.partner,item.read)) discussed.set(talk.page,talk);
      }
    }
    for (let i=1; i<=item.pages; i++) {
      const marks = [i === r.partner && '我', i === item.read && '汐音', discussed.has(i) && '聊过'].filter(Boolean);
      jump.append(new Option([label(i),...marks].join(' · '), i));
    }
    jump.value = n;
    jump.addEventListener('change', () => go(Number(jump.value)));
    top.append(jump);
    const sheet = node('article','reading-sheet');
    if (n === r.partner) sheet.classList.add('my-bookmark');
    const title = node('h3','',item.title);
    sheet.append(node('span','study-kicker',label(n) + '   /   共 ' + item.pages + ' 页'),title,
      node('p','sheet-body',r.pages[n-1]));
    const controls = node('div','page-controls');
    const prev = button('‹ 上一页', () => go(n-1));
    const next = button('下一页 ›', () => go(n+1));
    prev.disabled = n === 1;
    next.disabled = n === item.pages;
    controls.append(prev);
    const exchange = node('section','exchange');
    let rollback;
    if (r.canMark && r.enabled && n !== r.partner) {
      if (n > r.partner) controls.append(button('我读到这里', () => act('reading_mark'),'primary mark-reading'));
      else {
        rollback = confirmPanel('把书签退回' + label(n),
          '书签原来在' + label(r.partner) + '。回退会撤销' + label(n) + '之后的共读交流和相关后续。',
          '确认回退书签', () => act('reading_mark'));
        rollback.hidden = true;
        const goBack = button('回退书签', () => {
          rollback.hidden = false;
          rollback.open = true;
          rollback.querySelector('summary').focus();
          rollback.scrollIntoView({block:'center'});
        });
        rollback.addEventListener('toggle',() => {
          if (rollback.open) return;
          rollback.hidden = true;
          goBack.focus({preventScroll:true});
        });
        controls.append(goBack);
      }
    } else controls.append(node('span','',n === r.partner ? '我的书签' : '只读'));
    controls.append(next);
    studioBox.append(sheet,controls);
    if (rollback) studioBox.append(rollback);
    studioBox.append(exchange);
    const intro = node('div','exchange-head');
    const pages = [r.partner ? '我读到 ' + r.partner : '我还没放书签',
      item.read ? '汐音读到 ' + item.read : '汐音还没读'];
    intro.append(node('h4','','这一页'),node('small','',pages.join(' · ')));
    exchange.append(intro);
    const talk = discussed.get(n);
    if (talk) {
      const card = node('article','exchange-note');
      card.append(node('div','study-kicker',talk.label + '   /   ' + date(talk.at) + (talk.via === 'chat' ? '   ·   在聊天里' : '')));
      if (talk.quote) card.append(node('blockquote','study-quote',talk.quote));
      card.append(node('p','',talk.note));
      exchange.append(card);
      if (r.canTalk) exchange.append(confirmPanel('撤回这页交流',
        '撤回这页的交流和相关后续，保留原文、书签和其他页的交流。' +
          (talk.via === 'chat' ? '已经发送的聊天消息不会跟着删除。' : '之后可以换个角度再聊。'),
        '确认撤回交流', () => act('reading_forget')));
    } else if (r.enabled && r.canTalk && n <= item.read && n <= r.partner && r.topics?.length) {
      const topics = node('div','exchange-topics');
      for (const topic of r.topics) {
        const control = button(topic.label, () => act('reading_talk',{topic:topic.key}));
        control.dataset.topic = topic.key;
        topics.append(control);
      }
      exchange.append(node('p','study-hint','想听汐音聊哪一点？选一项，交流会留在这页。'),topics);
    } else {
      const hint = !r.enabled ? '共读暂停了。恢复后可以再翻看这一页的交流。' :
        !r.canMark ? '这篇暂时只能翻看原文。' :
        n > r.partner ? '读完可以把书签放在这里。双方都读过，再一起聊这一页。' :
        n > item.read ? '汐音还没读到这里。' : '这一页暂时不能交流。';
      exchange.append(node('p','study-hint',hint));
    }
    const returns = r.enabled && r.canTalk && n <= item.read && n <= r.partner &&
      r.returns?.filter(row => row.page === n);
    if (returns?.length) {
      const notes = node('div','exchange-note');
      for (const row of returns) {
        notes.append(node('small','study-kicker',date(row.at)));
        if (row.quote) notes.append(node('blockquote','study-quote',row.quote));
        notes.append(node('p','',row.note));
      }
      exchange.append(studyPanel('后来汐音又翻到这里',notes));
    }
    if (focus.note) focusAfterRender(exchange,'center');
    else {
      title.tabIndex = -1;
      title.focus({preventScroll:true});
    }
    return true;
  }

  function offer(draft, actions, item, entry, act, highlight, isolate) {
    const duet = item.duet;
    if (!duet?.canStart || duet.branch || !['active','finished'].includes(item.state) || !highlight) return;
    const row = duet.choices?.find(c => c.version === entry.version);
    const count = item.kind === 'melody' ? 8 : entry.artifact.rows.length;
    const spots = row?.spots?.filter(s => Number.isInteger(s.index) && s.index > 0 && s.index <= count);
    if (!spots?.length) return;

    const form = node('form','duet-invite');
    form.hidden = true;
    form.autocomplete = 'off';
    const reset = () => {
      if (form.hidden) return;
      choice.value = '';
      setSpot();
      form.hidden = true;
      open.textContent = '一起试试';
      open.setAttribute('aria-expanded','false');
    };
    const open = button('一起试试', () => {
      if (form.hidden) {
        isolate();
        form.hidden = false;
        open.textContent = '先不选了';
        open.setAttribute('aria-expanded','true');
        choice.focus({preventScroll:true});
      } else reset();
      (form.hidden ? open : form).scrollIntoView({block:'nearest'});
    },'quiet duet-start');
    open.setAttribute('aria-expanded','false');
    actions.append(open);
    const choice = node('select','duet-choice');
    const field = node('label','duet-field','这一稿里，你想保留哪一处？');
    choice.required = true;
    const measure = item.kind === 'melody';
    choice.append(new Option(measure ? '选一个小节' : '选一行', ''));
    for (const spot of spots) choice.append(new Option(spot.label, spot.index));
    field.append(choice);
    const consent = node('label','studio-consent');
    const agree = node('input');
    agree.type = 'checkbox';
    agree.required = true;
    consent.append(agree,node('span','','把这个选择留给汐音，试着一起改这一稿。'));
    const submit = node('button','primary','留下选择');
    submit.type = 'submit';
    const selected = () => spots.find(s => s.index === Number(choice.value));
    const setSpot = () => {
      const spot = selected();
      highlight(spot?.index);
      choice.title = spot?.label || '';
      agree.checked = false;
      submit.disabled = true;
    };
    setSpot();
    choice.addEventListener('change',setSpot);
    agree.addEventListener('change', () => { submit.disabled = !(selected() && agree.checked); });
    form.addEventListener('submit', event => {
      event.preventDefault();
      const spot = selected();
      if (!spot || !agree.checked || submit.disabled || form.hidden || !form.isConnected) return;
      act('project_duet',{number:entry.version,spot:spot.index,consent:true});
    });
    form.append(field,node('p','study-hint',
      '她会在有空时考虑，最多等 30 天。她可能更喜欢另一稿，也可能没做完。随时可以撤回。'),
      consent,submit);
    draft.append(form);
    return reset;
  }

  // Compare the two saved pieces directly. The same bar can be heard in each
  // performance. A puzzle comparison may only refer to its visible clues.
  function comparePieces(samples, a, b, spot, markers, independent=false) {
    if (a.type === 'melody') {
      const bars = notes => {
        const result = Array(8).fill('');
        let tick = 0;
        for (const [pitch,length,loud] of notes) {
          const first = Math.floor(tick/16), last = Math.floor((tick+length-1)/16);
          for (let n=first; n<=last; n++) {
            result[n] += [tick-16*n,pitch,length,loud].join(',') + '/';
          }
          tick += length;
        }
        return result;
      };
      const before = bars(a.notes);
      const changed = bars(b.notes).flatMap((part,i) => part === before[i] ? [] : [i+1]);
      if (!independent && !changed.some(n => n !== spot)) return;
      const picker = node('label','duet-focus','对照小节');
      const select = node('select','pair-jump');
      const choose = () => markers.forEach(mark => mark(Number(select.value)));
      if (independent) {
        for (let n=1;n<=8;n++) {
          const label = n===spot && !changed.includes(n) ? '保留的' : changed.includes(n) ? '改过的' : '';
          select.append(new Option(label + '第 ' + n + ' 小节',n));
        }
        select.value = spot || changed[0] || 1;
        choose();
      } else {
        select.append(new Option('你选的第 ' + spot + ' 小节',spot));
        for (const n of changed) if (n!==spot) select.append(new Option('改过的第 ' + n + ' 小节',n));
      }
      select.addEventListener('change',choose);
      picker.append(select);
      return picker;
    }
    if (a.rows.length !== b.rows.length) return;
    const toggles = [];
    const grid = a.type === 'nonogram';
    if (grid) {
      for (const dir of ['across','down']) {
        a[dir].forEach((clue,i) => {
          if (clue.join() === b[dir][i].join()) return;
          const pair = [...samples.children].map(panel => panel.querySelectorAll('.puzzle-clue.' + dir)[i]);
          toggles.push(show => pair.forEach(hint => hint.classList.toggle('changed-clue',show)));
        });
      }
    } else {
      const cloths = samples.querySelectorAll('.woven-cloth');
      a.rows.forEach((row,y) => [...row].forEach((index,x) => {
        if (a.colors[index].toLowerCase() === b.colors[b.rows[y][x]].toLowerCase()) return;
        const pins = [...cloths].map(cloth => {
          const pin = document.createElementNS(cloth.namespaceURI,'circle');
          pin.setAttribute('cx',x*10+5);
          pin.setAttribute('cy',y*10+5);
          pin.setAttribute('r',2.7);
          pin.classList.add('changed-thread');
          return [cloth,pin];
        });
        toggles.push(show => pins.forEach(([cloth,pin]) => show ? cloth.append(pin) : pin.remove()));
      }));
    }
    if (!toggles.length) return;
    const title = '标出改过的 ' + toggles.length + (grid ? ' 条提示' : ' 格线色');
    const control = button(title, () => {
      const show = control.getAttribute('aria-pressed') !== 'true';
      toggles.forEach(toggle => toggle(show));
      control.setAttribute('aria-pressed',String(show));
      control.textContent = show ? '收起改动标记' : title;
    },'quiet duet-changes');
    control.setAttribute('aria-pressed','false');
    return control;
  }

  function duet(item, entries, lead, act, viewDuet, tools) {
    const {valid,renderPiece,draftName,stop} = tools;
    const branch = item.duet?.branch;
    const story = [item.aim,item.taste].filter(line => line && line !== item.question && line !== item.next);
    if (story.length) {
      const thoughts = node('div');
      for (const line of new Set(story)) thoughts.append(node('p','study-line',line));
      lead.append(studyPanel('汐音想留住什么',thoughts));
    }
    const withdraw = () => confirmPanel('撤回这次共创',
      '清除你的选择、一起试的合稿、相关心意和后续记录。汐音独自完成的原稿会保留。',
      '确认撤回共创', () => act('project_withdraw'));
    if (!branch || item.state === 'paused') {
      if (item.duet?.canWithdraw) studioBox.append(withdraw());
      return;
    }
    const original = entries.find(row => row.version === branch.version);
    const panel = node('section','duet-story');
    const header = node('div','exchange-head');
    header.append(node('h4','',branch.state === 'waiting' ? '一起试试' : '一起试的那一稿'), node('small','',branch.status));
    panel.append(header);
    const intro = node('p','duet-line');
    if (original) {
      intro.append(node('span','study-kicker','我想保留的'),node('span','',draftName(original.version) + ' · ' + branch.label));
      panel.append(intro);
    }
    const note = node('p','study-hint',branch.next);
    if (branch.state === 'waiting' && branch.until) note.append(' 最迟到 ' + date(branch.until) + '。');
    if (note.textContent) panel.append(note);
    const displayable = row => original && row.artifact?.type === item.kind && valid(row.artifact);
    function example(parent, step, title, spot, scaleNotes) {
      const trial = node('article','work-draft');
      const line = node('div','draft-title');
      line.append(node('h4','',title),node('time','',date(step.at)));
      trial.append(line);
      const mark = renderPiece(trial,step.artifact,parent.classList.contains('keepsake') ? '这份心意' : title,scaleNotes);
      if (spot) mark?.(spot);
      if (step.metric) trial.append(node('p','draft-metric',step.metric));
      parent.append(trial);
      return mark;
    }
    const stages = node('ol','duet-steps');
    for (const row of branch.steps || []) {
      // The gift is a separate piece. It has its own date, title and note in the
      // folded letter below and must never be presented as a second joint draft.
      if (row.kind === 'give') continue;
      const event = node('li','duet-event');
      const info = node('div','project-event');
      info.append(node('strong','',row.label),node('time','',date(row.at)));
      event.append(info);
      if (row.note) event.append(node('p','study-line',row.note));
      if (row.kind === 'make' && displayable(row)) {
        const samples = node('div','drafts duet-samples');
        samples.dataset.compare = 'true';
        samples.dataset.kind = item.kind;
        const a = original.artifact, b = row.artifact;
        const scaleNotes = item.kind === 'melody' ? a.notes.concat(b.notes) : undefined;
        const marks = [example(samples,original,'原稿',branch.spot,scaleNotes),
          example(samples,row,'合稿',branch.spot,scaleNotes)];
        const control = comparePieces(samples,a,b,branch.spot,marks);
        if (control) event.append(control);
        event.append(samples);
      }
      stages.append(event);
    }
    panel.append(stages);
    const choice = branch.favorite;
    const pick = entries.find(row => row.version === branch.favoriteVersion);
    const name = choice === 'joint' ? '合稿' : choice === 'original' && original ?
      draftName(original.version) : choice === 'other' && pick ? draftName(pick.version) : '';
    if (name) panel.append(node('p','duet-pick','这一次，汐音更喜欢' + name + '。'));

    function showPiece(title,box,step,caption,spot) {
      const details = studyPanel(title,box);
      details.addEventListener('toggle',() => {
        if (!details.open) {
          if (box.querySelector('.melody-actions [aria-pressed="true"]')) stop();
          return;
        }
        if (!box.querySelector('.work-draft')) example(box,step,caption,spot);
        details.scrollIntoView({block:'nearest'});
      });
      panel.append(details);
      return details;
    }
    if (choice === 'other' && pick && pick !== original) {
      showPiece((item.kind === 'melody' ? '听听' : '看看') + '她选的' + name,
        node('div','duet-favorite'),pick,name,branch.spot);
    }

    const gift = branch.keepsake;
    if (gift && displayable(gift)) {
      const inside = node('div','keepsake');
      inside.append(node('p','',gift.note));
      const letter = showPiece('看看她留下的心意',inside,gift,gift.title);
      letter.classList.add('duet-letter');
    }
    if (item.duet.canWithdraw) panel.append(withdraw());
    const jump = button(gift ? '看这份心意 ↓' : '看共创进度 ↓', () => {
      const letter = panel.querySelector('.duet-letter');
      if (letter) letter.open = true;
      focusAfterRender(letter || panel);
    },'quiet duet-jump');
    lead.append(jump);
    studioBox.append(panel);
    if (viewDuet === 'gift' && panel.querySelector('.duet-letter')) jump.click();
    else if (viewDuet) focusAfterRender(panel);
  }

  window.XiyinTogether = {caption,summary,page,questions,inquiry,offer,duet,comparePieces};
})();
