// node harness/verify_eighth_browser.js
// Serve only the fixed public shell on an ephemeral loopback port. The browser script below
// intercepts the web API. A real same-origin page is needed for AudioWorklet and picture-in-picture.
'use strict';

const path = require('node:path');
const fs = require('node:fs');
const {createServer} = require('node:http');
const {execFile} = require('node:child_process');
const {promisify} = require('node:util');

const assets = {
  '/':'text/html', '/chat.css':'text/css', '/room.css':'text/css', '/chat.js':'text/javascript',
  '/room.js':'text/javascript', '/listening.js':'text/javascript', '/mic-worklet.js':'text/javascript',
  '/window-motion.js':'text/javascript', '/workshop.js':'text/javascript', '/workshop.css':'text/css',
  '/together.js':'text/javascript', '/together.css':'text/css',
  '/desk.js':'text/javascript', '/desk.css':'text/css',
  '/isla-0659c342.webp':'image/webp', '/xiyin-window-8471cd39.webp':'image/webp', '/xiyin-avatar-9a44addc.webp':'image/webp'
};
const server = createServer((req,res) => {
  const url = req.url;
  // Picture-in-picture creates a second target before Playwright can attach page routes.
  // Serve just enough fictional state to test that window in its own, un-routed context.
  if (req.method==='GET' && ['/api/web/state','/api/web/room'].includes(url)) {
    res.writeHead(200,{'Content-Type':'application/json','Cache-Control':'no-store'});
    const value = url.endsWith('/state') ?
      {role:'搭档',conversation:'window-sample',items:[],studioRevision:'sample'} :
      {phase:'下午',revision:'sample',version:'1',hour:13,energy:.79,
       bookmark:{title:'小窗不可见的书名',hint:'一张纸条',step:0,id:'story'},
       desk:{season:'spring',outfit:'spring',activity:'read',label:'翻过一页',object:'none'}};
    return res.end(JSON.stringify(value));
  }
  if (req.method!=='GET' || !Object.hasOwn(assets,url)) { res.writeHead(404);res.end();return; }
  res.writeHead(200,{'Content-Type':assets[url],'Cache-Control':'no-store','X-Content-Type-Options':'nosniff',
    'Permissions-Policy':'camera=(), geolocation=(), microphone=(self)',
    'Content-Security-Policy':"default-src 'self'; script-src 'self'; style-src 'self'; media-src 'self' blob:; object-src 'none'; frame-ancestors 'none'"});
  const file = path.join(__dirname, 'web', url==='/' ? 'index.html' : url.slice(1));
  fs.createReadStream(file).pipe(res);
});

async function run(phase, output, ...args) {
  const cli = ['playwright-cli', '-s='+phase+'-'+process.pid, ...args];
  const command = process.platform==='win32' ? ['cmd.exe','/d','/c',...cli] : cli;
  const result = await promisify(execFile)(command[0],command.slice(1),{
    cwd:output,windowsHide:true,timeout:phase.startsWith('voice12-') ? 420000 : 125000,encoding:'utf8'
  });
  return result.stdout.trim();
}

async function inBrowser(driver, phase) {
  const output = path.resolve(__dirname,'../output/playwright',phase);
  const cli = (...args) => run(phase,output,...args);
  fs.mkdirSync(output,{recursive:true});
  await new Promise(resolve=>server.listen(0,'127.0.0.1',resolve));
  const base = 'http://127.0.0.1:'+server.address().port;
  const name = phase+'-'+process.pid+'.js';
  try {
    fs.writeFileSync(path.join(output,name), driver.toString().replace('__ORIGIN__',base));
    await cli('open','about:blank','--browser=msedge');
    await cli('snapshot');
    const raw = await cli('--raw','run-code','--filename',name);
    if (!raw.startsWith('{')) throw Error(raw.slice(0,1600));
    const result = JSON.parse(raw);
    if (result.status!=='PASS') throw Error(JSON.stringify(result));
    console.log(JSON.stringify(result));
  } finally {
    await cli('close').catch(()=>{});
    server.close();
  }
}
const browser = async page => {
  const base = '__ORIGIN__';
  const root = '../../../';
  const c = await page.context().browser().newContext({viewport:{width:390,height:844},serviceWorkers:'block',deviceScaleFactor:1});
  await c.grantPermissions([],{origin:base});
  const p = await c.newPage();
  p.setDefaultTimeout(4800);
  const errors = [], requests = [], posts = [], screens = [], checks = [];
  const check = (ok, label) => {
    if (!ok) throw Error(label);
    checks.push(label);
  };
  const shown = sel => p.locator(sel).first().isVisible();
  const click = sel => p.locator(sel).first().click();
  const button = name => p.getByRole('button', {name, exact:true}).first();
  const see = sel => p.locator(sel).first().waitFor();
  const visibleText = value => p.getByText(value, {exact:true}).first().waitFor();
  const wait = cb => p.waitForFunction(cb);
  const size = (width,height) => p.setViewportSize({width,height});
  const snap = async name => {
    await p.mouse.move(1,1);
    await p.screenshot({path:name + '.png', animations:'allow'});
    screens.push(name);
  };
  const owner = 'artwork-preview';
  const state = {role:'搭档',conversation:owner,items:[],production:false,speechInput:true,voiceEnabled:true,
    voiceCandidate:true,voiceFifth:true,studioRevision:'1',historyRevision:'live'};
  const at = '2026-12-21T15:20:00+08:00';
  const excerpt = '孩子把票折成一只鸟。';
  const original = '堤岸起雾了。她把口琴装进旧皮箱，离开前又回了一次头。渡轮响了两声。她没有登船，却把票留给了岸边的孩子。' + excerpt;
  const manuscript = '船开往对岸，纸鸟却飞回了家。';
  const work = {id:'story',title:'第三次潮水',read:1,pages:1,text:original,readPages:[original],state:'active',status:'在读',
    steps:[{kind:'read',quote:excerpt,page:1,at,note:'我喜欢这个开头。'},
      {kind:'poem',version:1,text:manuscript,at,note:'想让纸鸟慢一点。'}]};
  const study = {id:'shore',title:'海岸 · 故事小稿',kind:'sketch',kindLabel:'故事小稿',state:'active',status:'进行中',created:at,updated:at,
    question:'那张船票，后来去了哪儿？',next:'还想替那只纸鸟写个结尾。',canJoin:true,canPause:true,canResume:false,joined:false,
    steps:[{kind:'idea',label:'留了个问题',note:'我想试着从孩子的角度写。',at,quote:excerpt,page:1,sourceId:work.id,sourceTitle:work.title},
      {kind:'draft',label:'初稿',note:'先写两行。',at,text:manuscript}]};
  const puzzle = {id:'lamp',title:'天象 · 字谜',kind:'puzzle',kindLabel:'字谜',state:'finished',status:'已完成',created:at,updated:at,
    question:'少了它，还认得出这句话吗？',next:'',canJoin:false,canPause:false,canResume:false,joined:false,
    steps:[{kind:'draft',label:'初稿',note:'猜一个字。',at,text:'孩子把票折成一只□。',answer:'鸟',page:1,sourceId:work.id,sourceTitle:work.title}]};
  const desk = {activity:'write',label:'写了几行',season:'winter',outfit:'tide',object:'pencil'};
  const studio = {projectsEnabled:true,projectsPaused:false,projects:[study,puzzle],items:[work],limit:12,canRead:true,canWrite:true,
    model:'demo',outlook:'有时我会在书页里夹张票，隔段时间再翻开，想想那天为什么没舍得扔。',reflection:'active',
    modes:['off','shadow','active'],choices:[],patterns:[]};
  const scene = {hour:16,phase:'午后阅读',energy:.78,desk,
    bookmark:{title:work.title,hint:'第 1 页',id:work.id,step:0},draft:{title:work.title,hint:'剪贴诗 · 第 1 稿',id:work.id,step:1}};
  let revision = 1;
  let rejected = 0, delay = 0, ack = '嗯。';
  const bump = () => { state.studioRevision = String(++revision); };
  const ref = () => ({revision:state.studioRevision,version:'version-' + revision});
  const publicItems = () => studio.projectsEnabled && !studio.projectsPaused ? studio.projects : [];
  function room() {
    const current = publicItems().find(v => v.state !== 'paused');
    const project = current ? {title:current.title,id:current.id,hint:current.status} : null;
    return {...scene,...ref(),project,desk:{...desk,object:project ? desk.object : 'none'}};
  }
  function change(data) {
    if (data.version !== ref().version) throw Error('missing version');
    if (data.action === 'projects') studio.projectsEnabled = data.allow;
    else if (data.action === 'reflection' && studio.modes.includes(data.mode)) studio.reflection = data.mode;
    else {
      const target = publicItems().find(v => v.id === data.id);
      if (!target) throw Error('missing project');
      if (data.action === 'project_join') {
        if (!target.canJoin || !data.consent || !data.text || data.text.length > 80) throw Error('unapproved relay');
        target.joined = true;
        target.canJoin = false;
        target.steps.push({label:'你接的一句',at,kind:'join',note:'只留在这份接力里。',text:data.text});
      } else if (data.action === 'project_withdraw') {
        target.steps = target.steps.slice(0,target.steps.findIndex(s=>s.kind==='join'));
        target.joined = false;
        target.canJoin = true;
      } else if (['project_resume','project_pause'].includes(data.action)) {
        const active = data.action === 'project_resume';
        Object.assign(target,{state:active?'active':'paused',status:active?'进行中':'已暂停',
          canPause:active,canResume:!active,canJoin:active&&!target.joined});
      } else if (data.action === 'project_remove') studio.projects = studio.projects.filter(v => v !== target);
      else throw Error('unexpected action');
    }
    bump();
  }
  p.on('pageerror',e=>errors.push(e.message));
  p.on('console',m=>{
    if (m.type()==='error' && !m.text().includes('Failed to load resource')) errors.push(m.text().slice(0,180));
  });
  p.on('request',req=>requests.push(req.url().slice(base.length).split('?')[0]));
  await p.route(base+'/api/web/**',async route=>{
    const req = route.request(), u = req.url().slice(base.length).split('?')[0];
    const headers = req.headers();
    if (u !== '/api/web/state' && headers['x-conversation'] !== owner) errors.push('wrong identity at '+u);
    const data = req.method()==='POST' && u!=='/api/web/listen' ? req.postDataJSON() : null;
    if (req.method()==='POST') posts.push({u,data,prepare:headers['x-voice-prepare']});
    if (u==='/api/web/state') return route.fulfill({json:state});
    if (u==='/api/web/room') return route.fulfill({json:room()});
    if (u==='/api/web/books') return route.fulfill({json:{books:[]}});
    if (u==='/api/web/studio') {
      if (rejected) return route.fulfill({status:rejected,json:{error:'书房有更新，请重新打开。'}});
      if (data) change(data);
      return route.fulfill({json:{...studio,...ref(),projects:publicItems()}});
    }
    if (u==='/api/web/turns') {
      state.items.push({kind:'turn',status:'ready',id:data.requestId,text:data.text,reply:'好呀。那我接着读啦。',citations:[],
        presence:{expression:'bright',gesture:'lift',rate:1,pitch:1,pauseMs:420}});
      return route.fulfill({json:{}});
    }
    if (u==='/api/web/voice') {
      if (delay) await p.waitForTimeout(delay);
      return route.fulfill({path:root+'docs/samples/xiyin-suyu.wav',contentType:'audio/wav',headers:{
        'X-Voice-More':!data.preview && data.part===0 ? '1' : '0','X-Voice-Pause-Ms':'45'}}).catch(()=>{});
    }
    if (u==='/api/web/mic-ready') return route.fulfill({json:{}});
    if (u==='/api/web/listen') return route.fulfill({json:{text:ack,uncertain:false}});
    errors.push('unexpected request '+u);
    return route.fulfill({status:404,json:{}});
  });
  const closePresence = () => button('关闭声音与表情设置').click();
  const closeReader = () => button('关闭书架').click();
  const paint = () => see('#room[data-painted=true] #window-painting');
  const idle = () => see('#studio:not([aria-busy])');
  const status = () => p.evaluate(() => Array.from(document.querySelectorAll('#room, #room-drawing, #window-art, #room-phase, #room-still, #room-draft, #room-project, #composer')).map(el=>{
    const {x,y,width,height} = el.getBoundingClientRect(); return [el.id,...[x,y,width,height].map(Math.round)];
  }));

  const layout = () => p.evaluate(() => {
    const box = id => document.getElementById(id).getBoundingClientRect();
    const visible = selector => Array.from(document.querySelectorAll(selector)).filter(e => e.getClientRects().length);
    const root = document.documentElement, room = box('room'), art = box('window-art');
    const eye = {x:art.x + .68*art.width,y:art.y + .33*art.height};
    const buttons = visible('#room button');
    const issues = [];
    if (root.scrollWidth>innerWidth || root.scrollHeight>innerHeight+1) issues.push('body overflow');
    if (!room.height || art.width!==art.height || eye.y<room.y || eye.y>room.bottom || eye.x<room.x || eye.x>room.right) issues.push('portrait crop');
    const low = box('composer');
    if (low.height && low.bottom>innerHeight+1) issues.push('composer below fold');
    for (const el of buttons) {
      const r = el.getBoundingClientRect();
      if (r.x<room.left-1 || r.right>room.right+1 || r.y<room.y-1 || r.bottom>room.bottom+1) issues.push(el.id + ' outside room');
      if (eye.x>r.x && eye.x<r.right && eye.y>r.y && eye.y<r.bottom) issues.push(el.id+' covers face');
      if (r.width<36 || r.height<34) issues.push(el.id+' too small');
      if (!el.contains(document.elementFromPoint(r.x+r.width/2,r.y+r.height/2))) issues.push(el.id+' blocked');
    }
    return issues;
  });
  const dimensions = async (sizes, quiet=false) => {
    for (const [w,h] of sizes) {
      await size(w,h);
      const notes = await layout();
      check(!notes.length, (quiet?'quiet':'room')+' '+w+'x'+h+' '+notes.join('/'));
      if (quiet && [390,820,1366,640].includes(w)) await snap('quiet-'+w);
      if (!quiet && [320,390,420,1366].includes(w)) await snap('room-'+w);
    }
  };
  const update = async (values) => {
    Object.assign(desk,values);bump();
    await see('#room[data-object='+desk.object+'][data-activity='+desk.activity+'][data-season='+desk.season+']');
  };
  const visibility = hidden => p.evaluate(value=>{
    Object.defineProperty(document,'hidden',{configurable:true,value});
    document.dispatchEvent(new Event('visibilitychange'));
  },hidden);
  const studioNav = async () => {
    await click('#open-books');await click('#private-studio');await idle();
  };
  await p.addInitScript(() => {
    const w = window.eighth = {asked:0,tracks:[],played:[],ends:[]};
    w.live = () => w.tracks.some(t=>t.readyState==='live');
    w.say = () => {
      const sound = w.ctx.createOscillator(), volume=w.ctx.createGain();
      volume.gain.value=.23;
      sound.connect(volume).connect(w.out);
      sound.start();
      sound.stop(w.ctx.currentTime+.28);
    };
    Object.defineProperty(navigator.mediaDevices,'getUserMedia',{value:async()=>{
      w.asked++;
      if(!w.ctx)w.ctx=new AudioContext();
      await w.ctx.resume();
      w.out=w.ctx.createMediaStreamDestination();
      w.tracks.push(...w.out.stream.getTracks());
      return w.out.stream;
    }});
    // Decode and time actual WAVs in the browser, without playing any sound on the host device.
    const AudioClass=window.Audio;
    window.Audio=function() {
      const audio = new AudioClass();
      audio.muted=true;
      audio.addEventListener('playing',()=>{w.last=audio;w.played.push({at:performance.now(),volume:audio.volume});});
      audio.addEventListener('ended',()=>w.ends.push(performance.now()));
      return audio;
    };
  });
  try {
    await p.goto(base+'/');
    await see('#open-room');
    check(!requests.some(s=>s.includes('xiyin-window-') || s.endsWith('/room')), 'closed by default');
    await click('#open-room');await paint();await see('#room-project');
    await dimensions([[320,568],[390,844],[420,896],[740,660],[820,1180],[840,580],[970,762],[1366,850],[1920,1080]]);
    await size(390,844);
    for (const [control,target,text] of [['#room-bookmark','.marked-card .source-page[open]',original],
                                          ['#room-draft','.marked-card .study-quote',manuscript]]) {
      await click(control);await see(target);
      check((await p.locator(target).innerText()).includes(text),control+' source');
      await closeReader();
    }
    await p.locator('#message').fill('还没写完');
    await click('#room-focus');await see('#room-clock');
    check(!await shown('#chat') && !await shown('#room-project') && !await p.locator('#room-project').getAttribute('title') &&
      !(await p.locator('#room').textContent()).includes(study.title),'quiet hides chat and private titles');
    await dimensions([[320,568],[390,844],[420,896],[640,360],[820,1180],[840,940],[1024,768],[1366,850],[1920,1080]],true);
    if (await shown('#room-pip')) {
      const extra=await c.browser().newContext({viewport:{width:1200,height:780},serviceWorkers:'block'});
      try {
        const scene=await extra.newPage();
        scene.setDefaultTimeout(5000);
        await scene.goto(base+'/');
        await scene.locator('#open-room').click();
        await scene.locator('#room[data-painted=true] #room-bookmark').waitFor();
        await scene.locator('#room-focus').click();
        const popup = extra.waitForEvent('page',{timeout:5000});
        await scene.locator('#room-pip').click();
        const child = await popup;
        await child.setViewportSize({width:340,height:460});
        await child.waitForFunction(()=>document.styleSheets.length && document.querySelector('.floating-window[data-painted=true] time')?.textContent,null,{timeout:5000});
        await child.screenshot({path:'floating.png'});
        screens.push('floating');
        check(!await child.locator('#composer, #room-project, #room-bookmark, #room-draft, input, textarea, script').count() &&
          !(await child.locator('body').innerText()).includes('小窗不可见的书名'),'small window contains only artwork and clock');
        await scene.bringToFront();
        await scene.locator('#room-leave').click();
        await scene.waitForFunction(()=>!window.documentPictureInPicture.window);
      } finally {
        await extra.close();
      }
    }
    await p.bringToFront();
    await p.keyboard.press('Escape');await see('#message');
    check(await p.locator('#message').inputValue()==='还没写完','quiet preserved draft');
    await p.locator('#message').fill('');
    await size(390,844);
    await click('#room-still');await see('#room[data-still=true]');
    check(await p.locator('#room').evaluate(el=>!el.getAnimations({subtree:true}).length),'manual still');
    await click('#room-still');await see('#room[data-still=false]');
    await p.emulateMedia({reducedMotion:'reduce',colorScheme:'dark'});
    await see('#room[data-still=true]');
    check(await p.locator('#room-still').isDisabled(),'system reduced motion');
    await click('#open-presence');
    await p.locator('#room-look').selectOption('night');
    await p.locator('#room-weather').selectOption('rain');
    await closePresence();
    await see('#room[data-outfit=night][data-weather=rain]');
    await size(320,640);await snap('room-night');
    await click('#open-presence');
    await p.locator('#room-look').selectOption('auto');
    await p.locator('#room-weather').selectOption('auto');
    await closePresence();
    await p.emulateMedia({reducedMotion:'no-preference',colorScheme:'light'});
    await size(1366,850);await click('#room-focus');
    for (const [object,season,activity,outfit,hour,label,weather] of [
      ['riddle','summer','play','tide',12,'琢磨谜题','fireflies'],['leaf','autumn','sort','tide',17,'整理书桌','leaves'],
      ['ticket','winter','rest','night',22,'歇一会儿','snow'],['pencil','spring','read','spring',7,'翻过一页','petals']
    ]) {
      scene.hour=hour;
      await update({object,season,activity,outfit,label});
      check(await shown('#room[data-outfit='+outfit+'][data-weather='+weather+']') &&
        await p.locator('.book-object > g:visible').count()===1,object+' seasonal scene');
      await snap('quiet-'+object);
    }
    await click('#room-leave');
    scene.hour=16;
    await update({object:'pencil',season:'winter',activity:'think',outfit:'tide',label:'想了想'});
    await size(390,844);
    check(posts.length===0 && await p.evaluate(()=>!eighth.asked),'no unsolicited action');

    await click('#room-project');await idle();await see('.project-intro');
    await snap('project');
    await click('.project-step .source-page summary');
    check((await p.locator('.project-step .source-page[open]').innerText()).includes(original),'project original page');
    await click('.project-step .source-page summary');
    await button('我也接一句').click();
    const input = p.locator('#project-line'), submit = button('留下这句');
    const answer = '再留一张纸票，等风。<b>试写</b>';
    await input.fill(answer);await snap('relay');
    await visibility(true);
    check(!await shown('#studio') && !await p.locator('#room-project').getAttribute('title'),'background masks private desk and reader');
    await visibility(false);await idle();
    check(await input.inputValue()===answer,'same owner recovers unsent relay');
    check(await submit.isDisabled() && !posts.length,'relay needs consent');
    await p.locator('#project-consent').check();
    await input.fill('两行\n不行');
    check(await submit.isDisabled() && await shown('.relay-warning'),'single line');
    await input.fill('海'.repeat(81));
    check(await submit.isDisabled(),'80 character limit');
    await input.fill(answer);await submit.click();await idle();
    check(posts.length===1 && posts[0].u==='/api/web/studio' && posts[0].data.consent===true &&
      posts[0].data.text===answer && posts[0].data.id===study.id && posts[0].data.action==='project_join','private relay');
    check(await p.locator('.project-text').last().textContent()===answer && !await shown('.project-text b'),'literal relay text');
    await visibleText('撤回我的接句');
    await p.getByText('撤回我的接句',{exact:true}).click();
    await button('确认撤回接句').click();await idle();
    check(!(await p.locator('#studio').textContent()).includes(answer) && await shown('#project-line'),'withdraw text');
    await button('暂停这个项目').click();await idle();
    check(await button('继续这个项目').isVisible() && !await shown('#project-line'),'pause');
    await button('继续这个项目').click();await idle();await see('#project-line');
    await button('‹ 回到书房').click();await snap('projects');
    await p.locator('.project-link').last().click();
    check(!await shown('.project-answer p'),'answer concealed');
    await click('.project-answer summary');
    check(await p.locator('.project-answer p').innerText()==='鸟','answer revealed');
    await p.getByText('移除这个项目',{exact:true}).click();
    await button('确认移除项目').click();await idle();
    check(!await shown('.project-answer') && await p.locator('.project-link').count()===1 && await shown('.study-book'),'remove keeps material');
    await click('#project-toggle');await idle();
    await see('#room[data-object=none]');
    check(await button('恢复探索').isVisible() && !await shown('#room-project') && !(await p.locator('#studio').textContent()).includes(study.title),'global pause clears view');
    await click('#project-toggle');await idle();await see('#room-project');
    await click('.project-link');rejected=409;await button('暂停这个项目').click();
    await button('重新打开书房').waitFor();
    check(!await shown('.project-step') && !(await p.locator('#studio').textContent()).includes(study.title),'stale version cleared');
    rejected=0;await button('重新打开书房').click();await idle();await click('.project-link');
    studio.projectsPaused=true;bump();
    await wait(()=>!document.getElementById('reader').open && document.getElementById('room-project').hidden);
    check(!await p.locator('#studio').textContent() && !await p.locator('#room-project').getAttribute('aria-label'),'other-device pause cleared private UI');
    await studioNav();
    check(!await shown('.project-link') && (await p.locator('#studio').textContent()).includes('恢复暂停'),'paused in chat');
    const habits = p.getByRole('group',{name:'选稿和相处习惯'});
    const expandHabits = async () => {
      if (!await habits.isVisible()) await p.getByText('汐音的取舍与读书习惯',{exact:true}).click();
      await habits.waitFor();
    };
    await expandHabits();
    for (const [label,mode] of [['只观察','shadow'],['暂停记录','off'],['用于聊天和改稿','active']]) {
      await button(label).click();await idle();await expandHabits();
      check(studio.reflection===mode && await button(label).getAttribute('aria-pressed')==='true' &&
        await habits.evaluate(el=>el.scrollWidth<=el.clientWidth+1), 'habit control '+mode);
    }
    await closeReader();studio.projectsPaused=false;bump();await see('#room-project');
    await click('#room-project');await idle();
    await c.setOffline(true);
    await wait(()=>!document.getElementById('reader').open && document.getElementById('room-project').hidden);
    check(!await p.locator('#studio').textContent(),'offline cleared private view');
    await c.setOffline(false);await see('#room-project');

    await p.route(base+'/xiyin-window-8471cd39.webp', route=>route.fulfill({status:503,body:''}),{times:1});
    await p.reload();await see('#open-room');await click('#open-room');await see('#room[data-painted=false]');
    check(await shown('#room-shelf') || await shown('#room-project'),'original cover fallback keeps navigation');
    await p.evaluate(()=>window.dispatchEvent(new Event('online')));await paint();
    check(await shown('#room[data-painted=true]'),'window artwork recovers');

    await size(390,844);
    const voices = () => posts.filter(r=>r.u==='/api/web/voice');
    const turns = () => posts.filter(r=>r.u==='/api/web/turns');
    const audible = '#speech-dock[data-playing=true]:not([hidden])';
    const live = '#mic-dock[data-live=true]';
    const say = () => p.evaluate(()=>eighth.say());
    const openVoice = () => click('#open-presence');
    const choose = version => p.locator('#voice-choice').selectOption(version);
    await openVoice();
    const choices = await p.locator('#voice-choice option').allTextContents();
    check(choices[0].includes('潮声') && choices[1].includes('涟漪') && choices[2].includes('汐语') &&
      (await p.locator('#voice-choice').inputValue())==='xiyin-zh' && !await p.locator('#auto-speak').isChecked(),'R3 default, R4 and R5 opt-in');
    await choose('xiyin-zh-r5');await snap('voice-settings');
    await click('#voice-preview');await wait(()=>eighth.played.length===1);
    check(voices()[0].data.preview && voices()[0].data.voice==='r5' && await p.evaluate(()=>Math.abs(eighth.last.volume-.84)<.01),'R5 preview and level');
    await click('#voice-preview');
    await choose('xiyin-zh-r4');await click('#voice-preview');await wait(()=>eighth.played.length===2);
    check(voices()[1].data.voice==='r4' && await p.evaluate(()=>eighth.last.volume===1),'R4 unchanged');
    await click('#voice-preview');await closePresence();await p.reload();
    await see('#open-room');await click('#open-room');await paint();await see('#room-project');await openVoice();
    check((await p.locator('#voice-choice').inputValue())==='xiyin-zh-r4','stored R4 preference survives R5 availability');
    await choose('xiyin-zh-r5');
    await p.locator('#auto-speak').check();await closePresence();
    await p.locator('#message').fill('再陪我看一会儿书吧。');await click('#send');await see(audible);
    await snap('reading');
    await wait(()=>eighth.played.length>=2);
    check(turns().length===1 && turns()[0].prepare==='r5' && voices().length===4 &&
      voices().slice(-2).every(({data},part)=>data.id===turns()[0].data.requestId && data.part===part && data.voice==='r5' && !data.text),
      'R5 auto-read, bounded prefetch, no reply text in voice payload');
    const gap = await p.evaluate(()=>eighth.played[1].at-eighth.ends[0]);
    check(gap>22 && gap<360, 'R5 next part uses server pause instead of profile fallback');
    await click('#end-speech');
    await click('#open-mic');
    check(await p.evaluate(()=>!eighth.asked),'microphone unopened before consent');
    await click('#mic-turn-opt');await see(live);
    check(posts.some(r=>r.u==='/api/web/mic-ready' && r.prepare==='r5'),'R5 mic warmup');
    for (const phrase of ['嗯。','你继续读吧。']) {
      ack=phrase;
      await click('.read-reply');await see(audible);await say();await see('#mic-resume');
      check(await p.evaluate(()=>eighth.last.paused),'pause on speech');
      await see(audible);await see(live);
      check(turns().length===1 && !await shown('#mic-review') && await p.evaluate(()=>!eighth.last.paused),'local resume '+phrase);
      await click('#end-speech');
    }
    ack='那我接着读啦。';
    await click('.read-reply');await see(audible);await say();await see('#mic-resume');
    await wait(()=>document.querySelector('#mic-dock').dataset.live==='false');await see(live);
    check(!await shown(audible) && !await shown('#mic-review'),'echo waits for manual resume');
    await click('#mic-resume');await see(audible);await click('#end-speech');
    ack='等一下，我来讲。';
    await click('.read-reply');await see(audible);await say();await see('#mic-resume');
    await wait(()=>document.getElementById('speech-dock').hidden);await see(live);
    check(turns().length===1 && !await shown('#mic-review'),'explicit stop is not a message');
    ack='等一下，其实是周五。';
    await click('.read-reply');await see(audible);await say();await see('#mic-review');
    check(await p.locator('#mic-text').inputValue()===ack && turns().length===1,'longer correction awaits review');
    await click('#mic-discard');await see(live);
    await click('#more');await click('#open-companion');await see('#room-clock');
    check(await p.evaluate(()=>!eighth.live()) && !await shown('#mic-dock'),'quiet closes mic');
    await click('#room-leave');
    check(!await shown('#mic-dock') && await p.evaluate(()=>!eighth.live()),'leaving quiet does not listen');
    delay=700;
    const before = await p.evaluate(()=>eighth.played.length);
    await click('.read-reply');await see('#end-speech');await click('#room-focus');
    await p.waitForTimeout(900);
    check(await p.evaluate(()=>eighth.played.length)===before,'quiet cancels future audio');
    await click('#room-leave');delay=0;
    await click('.read-reply');await see(audible);
    state.voiceFifth=false;
    await wait(()=>document.getElementById('speech-dock').hidden);
    await openVoice();
    check((await p.locator('#voice-choice').inputValue())==='xiyin-zh' &&
      !await p.locator('#auto-speak').isChecked() && !await p.locator('option[value="xiyin-zh-r5"]').count(),'voice withdrawal interrupts without autoplay');
    await closePresence();
    await click('#room-project');await idle();await see('#project-line');
    await p.locator('#project-line').fill('换人时不保留');
    await visibility(true);state.role='访客';state.items=[];await visibility(false);
    await wait(()=>document.getElementById('open-room').hidden && !document.getElementById('reader').open);
    check(!await p.locator('#studio').textContent() && !await p.locator('#room-project').getAttribute('aria-label') &&
      !await p.locator('#message').inputValue() && !await shown('#open-companion') &&
      await p.evaluate(()=>!eighth.live() && !/海岸|换人时不保留|第三次潮水/.test(JSON.stringify(localStorage))),
      'identity change removes private material, draft and room');

    check(!errors.length,'console or transport errors: '+errors.join(' / '));
    return {status:'PASS',checks:checks.length,gapMs:Math.round(gap),screens};
  } catch(e) {
    const label = e.message.slice(0,400);
    await p.screenshot({path:'failure.png'}).catch(()=>{});
    throw Error(label+' · '+JSON.stringify({errors,last:checks.at(-1),shape:await status()}));
  } finally {
    await c.close();
  }
};

module.exports = {inBrowser};
if (require.main === module) inBrowser(browser, 'eighth').catch(error=>{
  console.error(error.stdout || error.message);
  process.exitCode=1;
});
