'use strict';

// The three places are projections of one authorised /room response. The only
// writes are the explicit, versioned studio actions at the bottom of this file.
(() => {
  const names = ['想法', '初稿', '第二稿', '第三稿'];
  const kinds = {weave:'织纹', melody:'小曲', nonogram:'数织'};
  const date = value => typeof value === 'string' ? value.slice(0,10).replaceAll('-','.') : '';
  const edition = ref => names[ref.number] || '';
  const title = item => {
    const end = ' · ' + kinds[item.kind];
    return item.title.endsWith(end) ? item.title.slice(0,-end.length) : item.title;
  };
  const label = item => [kinds[item.kind],edition(item)].filter(Boolean).join(' · ');
  function icon(name) {
    const ns = 'http://www.w3.org/2000/svg';
    const svg = document.createElementNS(ns,'svg');
    svg.setAttribute('class','glyph');
    svg.setAttribute('aria-hidden','true');
    const use = document.createElementNS(ns,'use');
    use.setAttribute('href','#i-' + name);
    svg.append(use);
    return svg;
  }
  function sample(item) {
    const drawing = window.XiyinWorkshop?.miniature?.(item);
    if (!drawing) return;
    const stamp = node('span','desk-stamp');
    stamp.append(drawing);
    return stamp;
  }
  function nextLine(caption) {
    const link = node('span','desk-next',caption);
    link.append(icon('next'));
    return link;
  }

  function create(enter,exit,visit,retry) {
    const room = byId('room-interior');
    if (!room || !getComputedStyle(room).getPropertyValue('--desk-ready')) return;
    const back = byId('desk-back');
    const activity = byId('desk-activity');
    const hint = byId('desk-hint');
    const open = byId('room-visit');
    const more = byId('visit-desk');
    const tabs = Array.from(room.querySelectorAll('[role=tab]'));
    const pages = tabs.map(tab => byId(tab.getAttribute('aria-controls')));
    let view = null, place = 0, failed = false, picked = null;
    const go = (key, index) => event => {
      if (event.currentTarget.isConnected && !room.hidden) visit(key,index);
    };

    // Paper and the clip only indicate which work is in view. A pinned draft
    // is independent of the work she chose, the duet and the separate memento.
    function desk(panel) {
      const project = view.project;
      const ref = project || view.draft || view.bookmark;
      const paper = button('', go(project ? 'project' : view.draft ? 'draft' :
        view.bookmark ? 'bookmark' : 'shelf'), 'folio');
      const copy = node('span','folio-copy');
      const mark = project && sample(project);
      const source = !ref ? '汐音的书房' : !project ? view.draft ? '手稿' : '书签' :
        project.pinned ? '你放在桌上的' : project.variant === 'gift' ? '留给你的心意' :
          project.variant === 'joint' ? '一起试的合稿' : '桌上的小项目';
      const detail = !ref ? '去书房看看' : !project || !mark ? ref.hint :
        ['gift','joint'].includes(project.variant) ? '从' + edition(project) + '开始' : label(project);
      copy.append(node('small','',source),node('strong','',project ? title(project) : ref?.title || '桌上空着呢'),
        nextLine(detail || '翻开看看'));
      paper.append(copy,mark || icon('coast'));
      panel.append(paper);
      // Only a short, server-approved question belongs on the desk. Its
      // sources and any work live in the freshly checked studio, never here.
      const question = view.inquiry;
      let slips = panel;
      if (question?.id && question.at && question.question) {
        slips = node('div','desk-notes');
        const slip = button('',go('inquiry'),'inquiry-slip');
        const ink = node('span');
        ink.append(node('small','',question.stage || '汐音的便笺'),node('strong','',question.question));
        slip.append(icon('book'),ink,icon('next'));
        slip.setAttribute('aria-label','打开汐音的便笺，' + question.question);
        slips.append(slip);
        panel.append(slips);
      }
      const trail = view.trail;
      if (trail) {
        const slip = button('',go('trail'),'trail-slip');
        const ink = node('span');
        ink.append(node('strong','',[trail.title,trail.stage].filter(Boolean).join(' · ')));
        if (trail.note) ink.append(node('span','',trail.note));
        slip.append(icon('project'),ink,icon('next'));
        slips.append(slip);
      }
    }

    function shelf(panel) {
      const books = Array.isArray(view.shelf) ? view.shelf.slice(0,4) : [];
      const held = view.keepsakesEnabled && view.keepsake?.artifact ? view.keepsake : null;
      const plank = node('div','book-ledge');
      plank.setAttribute('role','group');
      plank.setAttribute('aria-label',held ? '最近的共读书目与纪念册' : '最近的共读书目');
      const volume = node('div','volumes');
      const select = node('div','book-place-here');
      select.setAttribute('aria-live','polite');
      function choose(index) {
        const item = books[index];
        for (const [n,spine] of Array.from(volume.children).entries()) {
          spine.setAttribute('aria-pressed',String(n === index));
        }
        if (!item && held) {
          picked = {work:held.id,number:held.number};
          const link = button('',go('keepsake'),'shelf-resume');
          link.append(node('strong','',title(held)),node('span','',label(held)),
            nextLine('打开纪念角的这一稿'));
          select.replaceChildren(link);
          return;
        }
        picked = {book:item.id};
        const position = item.myPage ? '我读到 ' + item.myPage : '我还没放书签';
        const other = item.read ? '汐音读到 ' + item.read : '汐音还没读';
        const link = button('',go('book',index),'shelf-resume');
        link.append(node('strong','',item.title),node('span','',position + ' · ' + other),
          nextLine(item.myPage ? '回到第 ' + item.myPage + ' 页' : '翻开第一页'));
        select.replaceChildren(link);
      }
      for (const [index,book] of books.entries()) {
        const spine = button('',() => choose(index),'volume');
        const name = node('span','',book.title);
        spine.append(name);
        spine.setAttribute('aria-label',book.title + '，共 ' + book.pages + ' 页');
        if (book.myPage) spine.classList.add('marked-volume');
        volume.append(spine);
      }
      if (held) {
        const cover = button('',() => choose(books.length),'volume shelf-folio');
        cover.setAttribute('aria-label','纪念册，' + held.title + '，' + edition(held));
        cover.append(node('span','','纪念册'));
        volume.append(cover);
      }
      const vase = node('span','twig-vase');
      vase.setAttribute('aria-hidden','true');
      vase.append(icon('leaves'));
      plank.append(volume,vase);
      if (held && picked?.work === held.id && picked.number === held.number) choose(books.length);
      else if (volume.childElementCount) choose(Math.max(0,books.findIndex(book=>book.id === picked?.book)));
      else select.append(node('span','empty-place','这里暂时没有共读的书。'));
      panel.append(plank,select);
    }

    function frame(panel) {
      const item = view.keepsakesEnabled === false ? null : view.keepsake;
      const mark = item && sample(item);
      const display = button('',go(mark ? 'keepsake' : 'collection'),'desk-frame');
      if (mark) {
        const plate = node('span','brass-plate');
        plate.append(node('strong','',title(item)),node('span','',label(item)));
        display.append(mark,plate);
        display.setAttribute('aria-label','打开纪念角的' + item.title + '，' + edition(item));
      } else {
        display.append(icon('coast'));
        display.setAttribute('aria-label','在书房看看纪念角');
        display.classList.add('blank-frame');
      }
      const actions = node('div','frame-caption');
      const off = view.keepsakesEnabled === false;
      const caption = mark ? [date(item.at),item.hint || '一起留下的'].filter(Boolean).join(' · ') :
        off ? '纪念角已关闭。' : '等有了两个人都想留下的作品，再摆在这里。';
      actions.append(node('span','',caption));
      const link = button('',go(mark ? 'keepsake' : 'collection'),'frame-link');
      link.append(nextLine(mark ? '查看或收起' : off ? '去书房设置' : '看看她的选择'));
      actions.append(link);
      panel.append(display,actions);
    }

    function paint() {
      pages.forEach((pane,i) => {
        pane.hidden = place !== i;
        pane.replaceChildren();
        if (!pane.hidden && view) [desk,shelf,frame][i](pane);
      });
      activity.textContent = view ? ['汐音',view.desk?.label || view.phase].filter(Boolean).join('  ·  ') : '';
      hint.textContent = room.hidden || view ? '' : failed ? '暂时没能打开房间。' : '正在核对书房…';
      if (!room.hidden && !view && failed) hint.append(button('重试',retry,'retry-room'));
    }
    function select(index) {
      if (index !== place) picked = null;
      place = index;
      tabs.forEach((tab,i) => {
        tab.tabIndex = index === i ? 0 : -1;
        tab.setAttribute('aria-selected',String(index === i));
      });
      paint();
    }
    function display(next) {
      if (room.hidden || !next) {
        picked = null;
        if (view || failed) { view = null; failed = false; paint(); }
        return;
      }
      // Polling the same content must not take keyboard focus or replace the
      // selected volume. Versions are opaque and never placed in the DOM.
      if (view && next.version && next.version === view.version && next.revision === view.revision &&
          JSON.stringify(next) === JSON.stringify(view)) return;
      const focused = pages[place].contains(document.activeElement);
      failed = false;
      view = next;
      paint();
      if (focused) tabs[place].focus({preventScroll:true});
    }
    open.addEventListener('click',enter);
    more.addEventListener('click',enter);
    back.addEventListener('click',() => exit());
    byId('desk-library').addEventListener('click',go('shelf'));
    tabs.forEach((tab,i) => {
      tab.addEventListener('click',() => { if (place !== i) select(i); });
      tab.addEventListener('keydown',event => {
        const last = tabs.length - 1;
        const index = {ArrowRight:(i+1)%tabs.length, ArrowLeft:(i+last)%tabs.length, Home:0, End:last}[event.key];
        if (!Number.isInteger(index)) return;
        event.preventDefault();
        tabs[index].focus({preventScroll:true});
        select(index);
      });
    });
    return {
      enable(allowed) { more.hidden = open.hidden = !allowed; },
      open(next) {
        room.hidden = back.hidden = false;
        failed = false;
        view = next;
        select(0);
        back.focus({preventScroll:true});
      },
      close() {
        room.hidden = back.hidden = true;
        view = null;
        failed = false;
        select(0);
      },
      unavailable() {
        if (room.hidden || view) return;
        failed = true;
        paint();
      },
      display, notes, suggestions,
      findTrail:() => focusNote('.interest-note'),
      findFrame:() => focusNote('.frame-offer'),
      findCollection:() => focusNote('.frame-choices'),
    };
  }

  function focusNote(selector) {
    const panel = studioBox.querySelector(selector);
    if (!panel || !reader.open || document.hidden || reader.hasAttribute('data-checking')) return;
    if (panel.tagName === 'DETAILS') panel.open = true;
    const start = panel.querySelector('summary,h4');
    (start || panel).tabIndex = -1;
    (start || panel).focus({preventScroll:true});
    panel.scrollIntoView({block:'center'});
  }
  function canUse(box,data) {
    return box.isConnected && studioData === data && reader.open && isPartner && !document.hidden &&
      !studioBox.inert && !reader.hasAttribute('data-checking') && navigator.onLine;
  }
  function getEdition(item,number) {
    return item && item.state !== 'paused' && Number.isInteger(number) && number > 0 &&
      item.steps?.find(s => s.version === number && s.artifact?.type === item.kind);
  }

  // The memento is never inferred from a desktop pin or a past collaboration.
  // Only an explicit offer from the current server revision can be accepted.
  function suggestions(group,data,rows) {
    if (typeof data.keepsakesEnabled !== 'boolean') return;
    const on = data.keepsakesEnabled;
    const box = node('div','collection-body');
    const held = on && data.keepsake;
    const panel = studyPanel(!on ? '纪念角已关闭' : held ? '纪念角 · ' + title(held) : '纪念角 · 两个人都想留下的作品',box);
    panel.classList.add('frame-choices');
    if (on) {
      const offered = rows.filter(row => getEdition(row,row.keepsakeOffer?.number));
      box.append(node('p','study-hint', offered.length ?
        '可以从她想留下的稿子中挑一件，摆在房间里。随时能收起。' : '还没有能摆出来的作品。'));
      for (const row of offered) {
        const number = row.keepsakeOffer.number;
        const shown = row.id === held?.id && number === held.number;
        const link = button('',() => {
          if (!canUse(box,data)) return;
          renderStudio({projectId:row.id,number});
          focusNote('.frame-offer');
        },'collection-link');
        link.append(node('span','',row.title),node('small','',(shown ? '已摆上 · ' : '') + names[number]),icon('next'));
        box.append(link);
      }
    }
    const toggle = button(on ? '关闭纪念角' : '开启纪念角',() => {
      if (canUse(box,data)) loadStudio({action:'keepsakes',allow:!on});
    });
    box.append(node('p','study-hint',on ?
      '关闭后会收起摆出的作品，原稿还在。再次开启时需要重新挑选。' :
      '开启后，你可以挑一件汐音也想留的作品摆在房间里。'),toggle);
    group.append(panel);
  }
  function notes(item,visible,data,act) {
    if (item.state === 'paused') return;
    const offer = data.keepsakesEnabled && item.keepsakeOffer;
    const candidate = getEdition(item,offer?.number);
    if (candidate) {
      const mark = sample({number:offer.number,kind:item.kind,artifact:candidate.artifact});
      if (mark) {
        const held = data.keepsake;
        const here = held?.id === item.id && held.number === offer.number;
        const section = node('section','frame-offer');
        const block = node('div');
        block.append(node('h4','',(here ? '纪念角里有' : '汐音想留的是') + names[offer.number]));
        if (offer.note) block.append(node('p','study-line',offer.note));
        const action = here ? '从纪念角收起' : held ? '换到纪念角' : '摆到纪念角';
        const control = button(action,() => {
          if (canUse(section,data)) act('keepsake',{number:offer.number, allow:!here});
        },'quiet frame-control');
        if (held && !here) block.append(node('small','study-hint','会替换《' + held.title + '》的' + edition(held) + '，原稿保留。'));
        const peek = button('',() => {
          if (!canUse(section,data)) return;
          renderStudio({projectId:item.id,number:offer.number});
          const gallery = studioBox.querySelector('.work-gallery');
          if (!gallery) return;
          gallery.tabIndex = -1;
          gallery.focus({preventScroll:true});
          gallery.scrollIntoView({block:'start'});
        },'frame-peek');
        peek.setAttribute('aria-label','查看' + names[offer.number]);
        peek.append(mark,node('small','','看这一稿'));
        block.append(control);
        section.append(peek,block);
        studioBox.append(section);
      }
    }
    const trail = item.trail;
    if (!trail || !Array.isArray(trail.steps) || !trail.steps.length) return;
    const story = node('section','interest-note');
    story.append(node('h4','',trail.title));
    if (trail.note && !trail.steps.some(step => step.note === trail.note)) story.append(node('p','study-line',trail.note));
    const list = node('ol','interest-lines');
    for (const step of trail.steps) {
      const source = visible.find(row => row.id === step.id && row.state !== 'paused');
      if (!source || (step.number && !getEdition(source,step.number))) continue;
      const row = node('li');
      row.append(node('strong','',step.label),node('time','',date(step.at)));
      if (step.note) row.append(node('p','study-line',step.note));
      if (step.number) row.append(button(source.title + ' · ' + names[step.number] + ' ↗',() => {
        if (!canUse(story,data)) return;
        renderStudio({projectId:step.id,number:step.number});
      }));
      list.append(row);
    }
    if (!list.childElementCount) return;
    story.append(list);
    const panel = studyPanel('兴趣的来路 · ' + trail.stage,story);
    panel.classList.add('interest-note');
    studioBox.append(panel);
  }
  window.XiyinDesk = {create};
})();
