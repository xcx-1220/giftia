async page => {
  const fixture = "__FIXTURE__";
  const base = 'http://127.0.0.1:18405';
  const errors = [], calls = [];
  let loggedIn = false, warmup = null, unclear = false;
  const item = {
    id: 'old', kind: 'turn', status: 'ready', citations: [], text: '你看到最后一页了吗？',
    reply: '嗯。我还是想知道最后那盏灯是谁留的。',
    presence: {expression: 'shy', gesture: 'aside', rate: .97, pitch: 1.03, pauseMs: 150},
  };
  const studio = {items: [], version: 'first', limit: 8, model: 'test-writer', canRead: true, canWrite: true};
  const state = {conversation: 'synthetic', items: [item], role: '搭档', voiceEnabled: true};
  const check = (valid, why) => { if (!valid) throw new Error(why); };
  const button = name => page.getByRole('button', {name, exact: true});
  const wait = query => page.waitForFunction(query, null, {timeout: 5000});
  page.on('pageerror', e => errors.push(e.message));
  await page.addInitScript(() => {
    window.played = window.stopped = 0;
    window.Audio = class {
      async play() { window.mockAudio = this; window.played++; }
      pause() { window.stopped++; }
      load() {}
      removeAttribute() {}
    };
    Object.defineProperty(window, 'speechSynthesis', {value: {
      getVoices: () => [
        {name: '远端', localService: false, voiceURI: 'network', lang: 'zh-CN'},
        {name: '本地', localService: true, voiceURI: 'offline', lang: 'zh-CN'},
      ],
      cancel: () => { window.localCancelled = true; }, speak: () => { window.saidLocally = true; },
    }});
    window.SpeechSynthesisUtterance = class {};
  });
  await page.route('**/*', route => {
    const req = route.request();
    if (!req.url().startsWith(base + '/')) return route.abort();
    const path = req.url().slice(base.length).split('?')[0];
    if (path === '/api/web/state') return loggedIn ? route.fulfill({json: state}) :
      route.fulfill({status: 401, json: {error: '未登录'}});
    if (path === '/api/web/login') {
      loggedIn = true;
      return route.fulfill({json: {}});
    }
    if (path === '/api/web/books') return route.fulfill({json: {books: [
      {title: '换灯的人', pages: ['每天末班车开走，站长就去换候车室里的灯泡。', '那盏灯还亮着。']},
      {title: '页边的海', pages: ['还书箱里躺着一本地图册。']},
    ]}});
    if (path === '/api/web/studio') {
      check(req.headers()['x-conversation'] === 'synthetic', 'Studio lost its binding');
      if (req.method() === 'POST') {
        const value = req.postDataJSON();
        check(value.version === studio.version, 'Stale update');
        if (value.action === 'add') {
          check(value.consent && !value.author, 'Consent');
          studio.items.push({id: 'a', title: value.title, text: value.text, read: 1, pages: 1, status: '在写',
            state: 'active', author: false, steps: [
              {kind: 'read', quote: '<b>月亮</b>', page: 1, at: '2026-12-20', note: '我喜欢这个开头。'},
              {kind: 'poem', version: 1, text: '海风', at: '2026-12-21', note: '先留下这个。'},
              {kind: 'poem', version: 2, text: '月亮', at: '2026-12-25', note: '改了。'}]});
        } else if (value.action === 'pause') {
          studio.items[0].state = 'pause';
        } else throw new Error('Unexpected studio change');
        studio.version += 'a';
      }
      return route.fulfill({json: studio});
    }
    if (path === '/api/web/turns') {
      const message = req.postDataJSON();
      warmup = req.headers()['x-voice-prepare'];
      state.items.push({...item, id: message.requestId, text: message.text, reply: '好呀，给我留个位置。',
                        presence: {...item.presence, expression: 'bright', gesture: 'lift'}});
      return route.fulfill({json: {}});
    }
    if (path === '/api/web/voice') {
      const data = req.postDataJSON();
      calls.push({data, view: req.headers()['x-conversation']});
      if (unclear) return route.fulfill({status: 422, json: {error: 'readback'}});
      return route.fulfill({path: fixture.sample, contentType: 'audio/wav',
        headers: {'X-Voice-Pause-Ms': '30', 'X-Voice-More': data.id === 'old' && data.part === 0 ? '1' : '0'}});
    }
    if (fixture.files[path]) return route.fulfill({path: fixture.files[path]});
    return route.fulfill({status: 404});
  });
  page.setDefaultTimeout(5000);
  await page.setViewportSize({width: 1366, height: 860});
  await page.goto(base + '/#voice');
  await button('进入').waitFor();
  check(!await page.locator('#presence-dialog').isVisible(), 'Shortcut before sign-in');
  await page.locator('.portrait').evaluate(el => el.decode());
  await page.screenshot({path: fixture.root + '/login.png'});
  await page.setViewportSize({width: 360, height: 780});
  await page.screenshot({path: fixture.root + '/signin.png'});
  await page.getByLabel('会话凭据').fill('fixture-only');
  await button('显示口令').click();
  check(await page.locator('#token').getAttribute('type') === 'text', 'Password visibility');
  await button('进入').click();
  await button('朗读这条回复').waitFor();
  check(!calls.length, 'Loaded message autoplayed');
  await page.locator('#presence-dialog[open]').waitFor();
  check(page.url() === base + '/', 'Voice shortcut not consumed');
  const speech = page.getByRole('switch', {name: '语音朗读'});
  const autoplay = page.getByLabel('本次会话自动读新回复');
  check(await speech.isChecked(), 'Voice should remain available on upgrade');
  const options = await page.locator('#voice-choice option').allTextContents();
  check(options[0].includes('汐音') && options.includes('本地') && !options.includes('远端'), 'Voice routing');
  await page.screenshot({path: fixture.root + '/settings.png'});
  await button('试听').click();
  await wait(() => window.played === 1);
  await autoplay.check();
  await speech.uncheck();
  await wait(() => window.stopped === 1);
  check(!await autoplay.isChecked() && !await page.locator('#voice-controls').isVisible(), 'Voice controls still enabled');
  await button('关闭声音与表情设置').click();
  check(!await page.locator('.read-reply').isVisible() && await page.locator('.reply-expression').isVisible(),
        'Muting should hide only speech');
  await button('声音与表情').click();
  await speech.check();
  check(!await autoplay.isChecked(), 'Autoplay resumed after enabling voice');
  check(calls[0].data.preview === true && Object.keys(calls[0].data).length === 1, 'Preview payload');
  await page.getByLabel('表情与动作').check();
  await page.getByLabel('本次会话自动读新回复').check();
  await button('关闭声音与表情设置').click();
  await button('朗读这条回复').click();
  await wait(() => window.played === 2);
  check(await page.evaluate(() => window.mockAudio.preservesPitch && window.mockAudio.playbackRate < 1),
        'Speech lost profile pacing or pitch preservation');
  await page.evaluate(() => window.mockAudio.onended());
  await wait(() => window.played === 3);
  await button('停止播放').click();
  check(!await page.locator('#speech-dock').isVisible(), 'Speech controls survived stop');
  check(calls.length === 3 && calls[1].data.id === 'old' && calls[2].data.part === 1, 'Fragment sequence');
  await page.getByLabel('消息', {exact: true}).fill('下次一起看吧。');
  await button('发送').click();
  await wait(() => window.played === 4);
  check(calls.every(c => c.view === 'synthetic' && !('text' in c.data)), 'Unexpected payload or view');
  check(calls[3].data.id === state.items[1].id, 'Wrong auto-read target');
  check(warmup === '1', 'Auto speech did not request text-free model preparation');
  const latest = page.locator('.reply-expression').last();
  check(await latest.getAttribute('data-gesture') === 'lift', 'New reply lost motion');
  await page.emulateMedia({reducedMotion: 'reduce'});
  check(await latest.evaluate(el => getComputedStyle(el).animationName === 'none'), 'Reduced motion ignored');
  check(await page.locator('#speaking-face .mouth').evaluate(el => getComputedStyle(el).animationName === 'none'),
        'Speaking motion ignored accessibility preferences');
  check(await page.evaluate(() => document.documentElement.scrollWidth === innerWidth), 'Phone overflow');
  await page.screenshot({path: fixture.root + '/phone.png'});
  state.items.pop();
  await button('停止朗读').waitFor({state: 'hidden'});
  await wait(() => window.stopped >= 3);
  unclear = true;
  await button('朗读这条回复').click();
  await wait(() => document.querySelector('#notice').textContent.includes('没读准'));
  check(await page.evaluate(() => window.played === 4), 'Rejected audio played');
  unclear = false;
  check(calls.length === 5 && calls[4].data.id === item.id, 'Unexpected request after rejection');
  const completedReads = calls.length;
  await page.setViewportSize({width: 1180, height: 760});
  await button('声音与表情').click();
  await page.locator('#voice-choice').selectOption('offline');
  await button('试听').click();
  await wait(() => window.saidLocally);
  await speech.uncheck();
  await wait(() => window.localCancelled);
  await button('关闭声音与表情设置').click();
  await page.reload();
  await page.getByText(item.reply).waitFor();
  check(!await page.locator('.read-reply').isVisible() && await page.locator('.reply-expression').isVisible(),
        'Mute setting did not persist independently');
  await button('声音与表情').click();
  check(!await speech.isChecked(), 'Voice re-enabled after reload');
  await page.getByLabel('纯文字').check();
  check(await speech.isDisabled(), 'Text mode should prevent speech');
  await button('关闭声音与表情设置').click();
  check(await page.locator('.read-reply,.reply-expression').count() === 0, 'Text-only mode');
  await page.reload();
  await page.getByText(item.reply).waitFor();
  check(await page.locator('.read-reply,.reply-expression').count() === 0, 'Mode did not persist');
  await button('声音与表情').click();
  await page.getByLabel('轻表情').check();
  check(!await speech.isChecked(), 'Mode change overrode mute preference');
  await speech.check();
  check(await page.locator('#voice-choice').inputValue() === 'offline', 'Muted voice selection was lost');
  check(!await page.getByLabel('本次会话自动读新回复').isChecked(), 'Autoplay persisted');
  await button('关闭声音与表情设置').click();
  await page.screenshot({path: fixture.root + '/desktop.png'});
  const compose = page.getByLabel('消息', {exact: true});
  await compose.fill('保留草稿');
  await page.goto(base + '/#books');
  await page.locator('#reader[open]').waitFor();
  check(page.url() === base + '/', 'Books shortcut not consumed');
  await page.locator('.book-link').first().waitFor();
  await button('汐音的书房').click();
  await button('＋ 放入新材料').click();
  await page.getByLabel('材料标题').fill('<b>测试材料</b>');
  await page.getByLabel('材料正文').fill('她在门上放了一枚小小的风铃。风从楼梯间经过，她才发现自己从来没有听见过它的声音。');
  await page.locator('.studio-consent input').check();
  await button('交给汐音').click();
  await page.locator('.study-title').waitFor();
  check(!await page.locator('#studio b').count(), 'Studio markup injection');
  await page.getByText('对照上一稿', {exact: true}).click();
  await page.locator('#studio .study-card details[open]').waitFor();
  await button('暂时搁下').click();
  await button('重新拾起').waitFor();
  await page.setViewportSize({width: 320, height: 740});
  check(await page.locator('#reader').evaluate(q => q.scrollWidth <= q.clientWidth + 1), 'Narrow studio');
  await page.screenshot({path: fixture.root + '/studio.png'});
  await button('短篇书架').click();
  check(!await page.locator('#studio *').count(), 'Private material remains');
  await page.locator('.book-link').first().click();
  await button('下一段').click();
  await button('聊聊这段').click();
  check((await compose.inputValue()).startsWith('保留草稿\n《换灯的人》') && state.items.length === 1, 'Lost or sent draft');
  await button('一起读').click();
  await page.getByText('那盏灯还亮着。', {exact: true}).waitFor();
  await button('关闭书架').click();
  await button('更多设置').click();
  await page.locator('#theme').click();
  await page.locator('#theme').click();
  await page.keyboard.press('Escape');
  check(await page.locator('html').getAttribute('data-theme') === 'night', 'Night mode');
  await page.screenshot({path: fixture.root + '/night.png'});
  for (const width of [320, 390, 740, 980]) {
    await page.setViewportSize({width, height: width === 740 ? 360 : 740});
    check(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth &&
      document.querySelector('#send').getBoundingClientRect().bottom <= innerHeight + 1), 'Layout ' + width);
  }
  state.conversation = 'guest';
  state.role = '访客';
  state.voiceEnabled = false;
  state.items = [];
  await page.getByText('访客 · 隔离会话').waitFor();
  check(await compose.inputValue() === '' && await page.locator('.book-link').count() === 0, 'Draft or bookmarks leaked');
  check(await button('声音与表情').isDisabled() && calls.length === completedReads && calls.every(c => c.view === 'synthetic'), 'Cross-session leak');
  await page.goto(base + '/#books');
  await page.locator('#reader[open]').waitFor();
  check(!await page.locator('#private-studio').isVisible(), 'Guest studio tab');
  await button('关闭书架').click();
  await page.locator('#reader[open]').waitFor({state: 'detached'});
  await page.goto(base + '/#voice');
  await page.getByText('声音与表情仅向搭档开放。', {exact: true}).waitFor();
  check(!await page.locator('#presence-dialog').isVisible() && calls.length === completedReads, 'Guest shortcut');
  await page.goto(base + '/#voice?autoplay=1');
  await page.waitForFunction(() => window.location.hash === '#voice?autoplay=1');
  check(!await page.locator('dialog[open]').count() && calls.length === completedReads, 'Unknown shortcut');
  check(errors.length === 0, errors.join('\n'));
  return {status: 'PASS', mode: 'offline fixtures', voiceRequests: calls.length};
}
