// node harness/verify_ninth_browser.js
// Test the actual application and the public R6 sample with fictional activity only.
'use strict';
const {inBrowser} = require('./verify_eighth_browser');

const browser = async page => {
  const base = '__ORIGIN__';
  const c = await page.context().browser().newContext({
    viewport:{width:390,height:844}, serviceWorkers:'block', deviceScaleFactor:1,
  });
  await c.grantPermissions([], {origin:base});
  const p = await c.newPage();
  p.setDefaultTimeout(6400);
  const checks = [], errors = [], screens = [], calls = [];
  const check = (value,label) => {
    if (!value) throw Error(label);
    checks.push(label);
  };
  const wait = fn => p.waitForFunction(fn);
  const see = sel => p.locator(sel).first().waitFor();
  const shown = sel => p.locator(sel).first().isVisible();
  const click = sel => p.locator(sel).first().click();
  const center = (sel,where='start') => p.locator(sel).first().evaluate((el,b)=>el.scrollIntoView({block:b}),where);
  const button = name => p.getByRole('button', {name,exact:true}).first();
  const idle = () => see('#studio:not([aria-busy])');
  const screenshot = async name => {
    await p.mouse.move(2,2);
    await p.screenshot({path:name+'.png'});
    screens.push(name);
  };
  const portrait = async name => {
    await p.locator('#room').screenshot({path:name+'.png',animations:'allow'});
    screens.push(name);
  };
  const size = (width,height)=>p.setViewportSize({width,height});
  const visible = value=>p.evaluate(value=>{
    Object.defineProperty(document,'hidden',{configurable:true,value:!value});
    document.dispatchEvent(new Event('visibilitychange'));
  },value);
  const waitUntil = async (fn, note) => {
    const start = Date.now();
    while (!fn() && Date.now()-start < 2500) await p.waitForTimeout(30);
    check(fn(),note);
  };
  const clearReader = () => button('关闭书架').click();
  const openStudio = async () => { await click('#open-books');await click('#private-studio');await idle(); };
  const book = title=>p.locator('.project-link').filter({hasText:title}).first();
  const state = {role:'搭档',conversation:'ninth-sample',historyRevision:'test-view',studioRevision:'first',
    items:[],voiceEnabled:true,voiceCandidate:true,voiceFifth:true,voiceSixth:true,speechInput:true};
  let v = 1, conflict = false, slow = false, retry = 0, holdPart = false;
  let micReply = '你继续吧。';
  const at = '2026-12-21T15:00:00';
  const indicator = {id:'page',title:'午后的旧钢琴',hint:'第 2 页',step:2};
  const draft = {id:'page',title:'午后的旧钢琴',hint:'手稿 · 第 1 稿',step:4};
  const desk = {season:'winter',outfit:'tide',object:'leaf',activity:'read',label:'读到第二页'};
  const samples = [
    ['weave','织纹','雨后的花砖','有几块颜色挨得太近了。'],
    ['melody','小曲','雨落下来','试试把最后两个音收轻一点。'],
    ['nonogram','数织','一把小伞','怎样把伞沿从格子里分出来？'],
  ];
  function pattern(kind, second) {
    if (kind==='weave') {
      const strand = Array.from('0112210330122310',Number);
      const rows = strand.map((a,y)=>strand.map((b,x)=>{
        const u=Math.min(x,15-x), w=Math.min(y,15-y);
        return second && (u===w || w+u===7) ? '3' : (strand[u]+strand[w])%3;
      }).join(''));
      return {type:kind,rows,colors:['#143954','#8cbab5','#fae3be','#bd6454']};
    }
    if (kind==='melody') {
      const notes=[];
      for(let i=0;i<8;i++) {
        const offset = i%3===0 ? 0 : 5;
        const line = [62,66,69,71,second?66:78];
        for(let k=0;k<5;k++) notes.push([line[k]+offset,[2,2,4,4,4][k],k===4?second?38:73:65]);
      }
      return {type:kind,notes,bpm:96};
    }
    const rows=['00000000','00111000','01111100',second?'11111110':'11111111','10101010','00010000','01010000','01100000'];
    const clue = row => (row.match(/1+/g)||[]).map(line=>line.length);
    const down = rows.map((_,x)=>clue(rows.map(row=>row[x]).join('')));
    return {type:kind,rows,across:rows.map(clue),down};
  }
  const projects = samples.map(([kind,kindLabel,title,question],i)=>({
    id:kind,kind,kindLabel,title,status:'进行中',state:'active',canJoin:false,canPause:true,pinned:0,kept:i===1?2:0,
    updated:at,created:at,question,next:'等下一次有空再看。',
    origin:i<2 ? {id:samples[i+1][0],title:samples[i+1][2],step:3} : undefined,
    steps:[
      {kind:'idea',label:'有了念头',note:question,at},
      ...[1,2].map(n=>({kind:n===1?'draft':'revise',at,label:n===1?'第一次试做':'换一种做法',
        version:n,artifact:pattern(kind,n===2),metric:['两边对称。','8 小节，最后一个音轻一点。','8 × 8 格。'][i],
        origin:i===0 && n===1 ? {id:'nonogram',title:'一把小伞',step:2} : undefined})),
    ],
  }));
  const idea = {id:'new',kind:'weave',kindLabel:'织纹',title:'另一片布',state:'interested',status:'有个想法',
    updated:at,created:at,canPause:true,canJoin:false,kept:0,pinned:0,
    steps:[{kind:'idea',label:'先想一想',sourceTitle:'纸船',text:'我把一只小纸船放进水里。',note:'想试试小船的轮廓。',at}]};
  projects.push(idea);
  const studio={items:[],limit:12,projectsEnabled:true,projectsPaused:false,hobbiesEnabled:true,hobbiesPaused:false,
    canRead:true,canWrite:true,choices:[],reflection:'active'};
  function advance() {state.studioRevision='a'+(++v);}
  const ref = ()=>({version:String(v),revision:state.studioRevision});
  const shared = ()=>studio.projectsEnabled && !studio.projectsPaused && studio.hobbiesEnabled && !studio.hobbiesPaused ? projects : [];
  const room = ()=>{
    const available=shared().filter(p=>p.state!=='paused');
    const choice=available.find(p=>p.pinned)||available[0];
    const entry=choice && choice.steps.find(s=>s.version===(choice.pinned||2));
    const project=choice?{id:choice.id,title:choice.title,hint:choice.status,kind:choice.kind,pinned:!!choice.pinned,
      artifact:entry?.artifact,number:entry?.version||0}:null;
    return {...ref(),hour:15,energy:.8,phase:'午后',bookmark:indicator,draft,project,desk};
  };
  function change(data) {
    if (data.version !== String(v)) throw Error('incorrect revision');
    const target=projects.find(p=>p.id===data.id);
    if(data.action==='project_hobbies') studio.hobbiesEnabled=data.allow;
    else if(data.action==='project_pin') {
      if(!target.steps.some(s=>s.version===data.number) && data.number!==0)throw Error('invalid draft');
      projects.forEach(p=>p.pinned=p===target?data.number:0);
    } else if(data.action==='project_pause'||data.action==='project_resume') {
      const paused=data.action==='project_pause';
      Object.assign(target,{state:paused?'paused':'active',status:paused?'暂停':'进行中',canResume:paused,canPause:!paused});
    } else throw Error('unexpected studio action');
    advance();
  }
  p.on('pageerror',e=>errors.push(e.message));
  p.on('console',m=>{ if(m.type()==='error' && !m.text().includes('Failed to load resource')) errors.push(m.text()); });
  await p.route('**/*',async route=>{
    const req=route.request(), url=req.url();
    if(!url.startsWith(base+'/')){ errors.push('request left loopback');return route.abort(); }
    const u=url.slice(base.length).split('?')[0];
    if(!u.startsWith('/api/web/'))return route.continue();
    const path=u.slice(9);
    const post=req.method()==='POST';
    const value=post && path!=='listen' ? req.postDataJSON() : null;
    const headers=req.headers();
    if(path!=='state' && headers['x-conversation']!=='ninth-sample')errors.push('wrong identity on '+path);
    calls.push({path,post,value,at:Date.now(),warm:headers['x-voice-prepare']});
    if(path==='state')return route.fulfill({json:state});
    if(path==='books')return route.fulfill({json:{books:[]}});
    if(path==='room')return route.fulfill({json:room()});
    if(path==='studio') {
      if(conflict && post) return route.fulfill({status:409,json:{error:'作品有变动。'}});
      if(post)change(value);
      return route.fulfill({json:{...studio,...ref(),projects:shared()}});
    }
    if(path==='turns'){
      if(slow)await p.waitForTimeout(1350);
      state.items.push({id:value.requestId,text:value.text,kind:'turn',status:'ready',citations:[],
        reply:state.items.length ? '好呀。那我接着看了。' : '嗯？',
        presence:{expression:'bright',gesture:'nod',rate:.96,pitch:1,pauseMs:380}});
      return route.fulfill({json:{}});
    }
    if(path==='mic-ready')return route.fulfill({json:{}});
    if(path==='listen')return route.fulfill({json:{text:micReply,uncertain:false}});
    if(path==='voice'){
      if(value.stop)return route.fulfill({json:{}});
      if(retry>0){retry--;return route.fulfill({status:429,json:{}});}
      if(holdPart && value.part===1){
        await p.waitForTimeout(1200);
        return route.fulfill({status:409,json:{}}).catch(()=>{});
      }
      return route.fulfill({path:'../../../docs/samples/xiyin-qinglan.wav',contentType:'audio/wav',
        headers:{'X-Voice-More':value.part===0?'1':'0','X-Voice-Pause-Ms':'55'}}).catch(()=>{});
    }
    errors.push('unexpected '+path);
    return route.fulfill({status:404,json:{}});
  });
  const voice = ()=>calls.filter(r=>r.path==='voice' && !r.value.stop);
  const stops = ()=>calls.filter(r=>r.path==='voice' && r.value.stop);
  const turns = ()=>calls.filter(r=>r.path==='turns');
  const edits = ()=>calls.filter(r=>r.path==='studio' && r.post);
  await p.addInitScript(()=>{
    const w = window.ninth = {tracks:[],asked:0,played:[],ended:[],notes:[],mouth:[],hands:[],sheets:[],closed:0};
    w.battery = Object.assign(new EventTarget(),{level:.65,charging:false});
    Object.defineProperty(navigator,'getBattery',{value:async()=>w.battery});
    // Use zero-volume sinks. The real WAV still drives its HTML audio clock and its lip curves.
    const context = window.AudioContext;
    const add = AudioNode.prototype.connect;
    const sinks = new WeakMap();
    AudioNode.prototype.connect = function(target,...args) {
      if (target===this.context.destination) {
        if(!sinks.has(this.context))sinks.set(this.context,this.context.createMediaStreamDestination());
        target=sinks.get(this.context);
      }
      return add.call(this,target,...args);
    };
    const create = context.prototype.createOscillator;
    context.prototype.createOscillator = function(){
      const oscillator = create.call(this);
      const start=oscillator.start.bind(oscillator);
      oscillator.start=at=>{if(at!==undefined)w.notes.push([oscillator.frequency.value,at]);start(at);};
      return oscillator;
    };
    const close = context.prototype.close;
    context.prototype.close = function() {w.closed++;return close.call(this);};
    const NativeAudio=window.Audio;
    window.Audio=function() {
      const audio=new NativeAudio();
      w.output ||= new context();
      w.output.createMediaElementSource(audio).connect(w.output.destination);
      audio.addEventListener('playing',()=>{
        w.last=audio;
        w.played.push({time:performance.now(),volume:audio.volume,rate:audio.playbackRate});
      });
      audio.addEventListener('ended',()=>w.ended.push(performance.now()));
      return audio;
    };
    Object.defineProperty(navigator.mediaDevices,'getUserMedia',{value:async()=>{
      w.asked++;
      w.ctx ||= new context();
      await w.ctx.resume();
      w.out=w.ctx.createMediaStreamDestination();
      w.tracks.push(...w.out.stream.getTracks());
      return w.out.stream;
    }});
    w.interject=()=>{
      const sound=w.ctx.createOscillator(), volume=w.ctx.createGain();
      volume.gain.value=.23;
      sound.connect(volume).connect(w.out);
      sound.start();sound.stop(w.ctx.currentTime+.28);
    };
    document.addEventListener('DOMContentLoaded',()=>{
      const record = new MutationObserver(records=>{
        for(const {target,attributeName} of records) {
          if(target.id==='lip-sync' && attributeName==='d')w.mouth.push(target.getAttribute('d'));
          if((target.id==='left-joint'||target.id==='right-joint') && attributeName==='transform')
            w.hands.push([target.id,target.getAttribute('transform')]);
          if(target.id==='page-surface' && attributeName==='d')w.sheets.push(target.getAttribute('d'));
        }
      });
      record.observe(document.getElementById('window-art'),{attributes:true,subtree:true});
    });
  });
  const stayInside = ()=>p.evaluate(()=>{
    const root=document.documentElement;
    if(root.scrollWidth>innerWidth+1 || root.scrollHeight>innerHeight+1) return false;
    const box=id=>document.getElementById(id).getBoundingClientRect();
    const reader=document.getElementById('reader');
    if(reader.open && reader.scrollWidth>reader.clientWidth+1) return false;
    const art=box('window-art'), seat=box('room');
    const x=art.x+art.width*.685, y=art.y+art.height*.33;
    if (!seat.width || y<seat.top || y>seat.bottom || x<seat.left || x>seat.right) return false;
    if(box('composer').bottom>innerHeight+1) return false;
    return [...document.querySelectorAll('#room button')].every(el=>{
      const r=el.getBoundingClientRect();
      return !r.width || (r.width>=36 && r.height>=34 && r.bottom<=seat.bottom+1 && r.right<=seat.right+1 &&
        (x<r.x || x>r.right || y<r.y || y>r.bottom));
    });
  });
  const quiet = () => p.evaluate(()=>document.getElementById('window-art').dataset.active==='false' &&
    !document.getElementById('room').getAnimations({subtree:true}).length &&
    document.getElementById('window-art').dataset.speaking==='false');
  const animate = () => see('#window-art[data-active=true]');
  const reading = () => wait(()=>document.getElementById('head-rig').getAttribute('transform')?.includes('6.5)'));
  const visit = async (i)=>{await book(samples[i][2]).click();await see('.work-draft');};
  const back=()=>button('‹ 回到书房').click();
  const openVoice=()=>click('#open-presence');
  const closeVoice=()=>button('关闭声音与表情设置').click();
  const choose=value=>p.locator('#voice-choice').selectOption(value);
  const playing='#speech-dock[data-playing=true]:not([hidden])';
  const readyMic='#mic-dock[data-live=true]';
  const say = ()=>p.evaluate(()=>ninth.interject());
  let handSamples, gap, preview;
  try {
    await p.goto(base);
    await see('#open-room');
    check(!await p.locator('#window-painting').getAttribute('href') &&
      !calls.some(r=>r.path==='room'),'deferred picture');
    await size(1366,850);
    await click('#open-room');await animate();await see('#book-keepsake[data-piece=weave]');
    await wait(()=>ninth.sheets.length>3 && document.getElementById('page-edge').getBBox().y<745);
    await portrait('page-turn');
    await wait(()=>document.getElementById('page-rig').getAttribute('opacity')==='0');
    await reading();
    handSamples=await p.evaluate(()=>[new Set(ninth.sheets).size,...['left','right'].map(hand=>
      new Set(ninth.hands.filter(([id])=>id.startsWith(hand)).map(([,angle])=>angle)).size)]);
    check(handSamples.every(n=>n>=4),'the sheet and both finger joints moved');
    check(await p.evaluate(()=>ninth.asked===0 && !ninth.notes.length && !ninth.played.length),'silent without permission');
    const seen=await p.evaluate(()=>ninth.sheets.length);
    const count = calls.filter(r=>r.path==='room').length;
    await p.evaluate(()=>XiyinRoom.refresh(true));await reading();
    for(const [w,h] of [[320,568],[390,844],[420,900],[1366,850]]) {
      await size(w,h);check(await stayInside(),'room '+w);await screenshot('reading-'+w);
    }
    check(await p.evaluate(()=>ninth.sheets.length)===seen && calls.filter(r=>r.path==='room').length>count,
      'polling the same bookmark does not turn a second time');
    slow=true;
    await p.locator('#message').fill('汐音？');
    await click('#send');
    await see('#room[data-look=listen]');await see('#room[data-look=aside]');
    await see('#room[data-emotion=bright]');await see('#window-art #jaw[opacity="1"]');
    await screenshot('look-up');
    await portrait('response');
    await see('#room[data-look=read]');await reading();
    await portrait('back-to-book');
    check(await p.evaluate(()=>ninth.sheets.length)===seen && !voice().length,'returned to same place after a text-only exchange');
    slow=false;
    await click('#room-still');check(await quiet(),'manual still');
    await click('#room-still');await animate();
    await p.emulateMedia({reducedMotion:'reduce'});
    await see('#room[data-still=true]');check(await quiet(),'system reduced motion');
    await p.emulateMedia({reducedMotion:'no-preference'});await animate();
    await p.evaluate(()=>{Object.defineProperty(navigator.connection,'saveData',{value:true,configurable:true});
      navigator.connection.dispatchEvent(new Event('change'));});
    check(await quiet(),'dynamic data saving');
    await p.evaluate(()=>{delete navigator.connection.saveData;navigator.connection.dispatchEvent(new Event('change'));});
    await animate();
    await p.evaluate(()=>{ninth.battery.level=.15;ninth.battery.dispatchEvent(new Event('levelchange'));});
    check(await quiet() && await p.locator('#room-still').isDisabled(),'low battery stops the scene');
    await p.evaluate(()=>{ninth.battery.charging=true;ninth.battery.dispatchEvent(new Event('chargingchange'));});
    await animate();
    await click('#room-focus');await see('#room-clock');
    check(await p.locator('#book-keepsake').evaluate(el=>!el.childElementCount) &&
      !await p.locator('#room-project').getAttribute('aria-label'),'companion hides private work');
    await screenshot('companion');
    await click('#room-leave');await see('#book-keepsake[data-piece=weave]');
    if(await p.evaluate(()=>!!window.documentPictureInPicture?.requestWindow)){
      const extra = await page.context().browser().newContext({viewport:{width:1280,height:870},serviceWorkers:'block'});
      try {
        const source = await extra.newPage();
        await source.goto(base);
        await source.locator('#open-room').click();
        await source.waitForSelector('#window-art[data-active=true]');
        await source.locator('#room-focus').click();
        const popup = extra.waitForEvent('page',{timeout:5600});
        await source.locator('#room-pip').click();
        const child = await popup;
        await child.setViewportSize({width:340,height:460});
        await child.waitForFunction(()=>document.querySelector('.floating-window[data-painted=true] time')?.textContent);
        check(!await child.locator('#book-keepsake, #studio, dialog, button, input, textarea, script').count() &&
          !(await child.locator('body').innerText()).includes('小窗不可见的书名'),'private data absent in floating window');
        await child.screenshot({path:'floating.png'});screens.push('floating');
        await source.bringToFront();
        await source.locator('#room-still').click();
        await child.waitForFunction(()=>document.getElementById('window-art').dataset.active==='false');
        await source.locator('#room-still').click();
        await source.waitForSelector('#window-art[data-active=true]');
        await source.evaluate(()=>XiyinRoom.respond({expression:'shy'}));
        await child.waitForFunction(()=>document.getElementById('red-cheeks').getAttribute('opacity')==='0.86');
        check(await child.locator('.floating-window').getAttribute('data-look')==='aside','child follows posture and static mode');
        await source.locator('#room-leave').click();
        await source.waitForFunction(()=>!window.documentPictureInPicture.window);
      } finally { await extra.close(); }
    }
    await p.bringToFront();await animate();

    // Browse the actual gallery, follow two different sources, compare and pin real versions.
    Object.assign(desk,{activity:'weave',object:'cloth',label:'排了几行织纹'});advance();
    await see('#room[data-activity=weave]');await click('#room-project');await idle();
    check(await shown('.work-draft[data-number="2"] .woven-cloth') && await stayInside(),'newest woven version');
    await click('.work-tabs button:last-of-type');
    await center('.work-gallery');
    check(await p.locator('.work-draft .woven-cloth').count()===2 &&
      await p.locator('.thread-palette span').count()===8,'both versions rendered from the four threads');
    await screenshot('compare');
    await size(320,568);await center('.work-gallery');
    check(await stayInside(),'comparison fits 320');
    await click('.work-draft[data-number="1"] .pin-draft');await idle();
    check(edits().at(-1).value.number===1 && edits().at(-1).value.id==='weave' &&
      await shown('.work-draft[data-number="1"] .pin-draft[aria-pressed=true]'),'pinned the first draft');
    await clearReader();await see('#book-keepsake[data-piece=weave]');
    await click('#room-project');await idle();
    check(await shown('.work-draft[data-number="1"]'),'room opens exact pinned version');
    await click('.project-intro .hobby-origin');
    check(await shown('.project-steps li:nth-child(3).marked-card') && await shown('.melody-play'),'linked idea source and step');
    await center('.work-gallery');
    check(!await p.evaluate(()=>ninth.notes.length) && await stayInside(),'music stays silent until tapped');
    await click('.melody-play');
    await wait(()=>ninth.notes.length===40);
    check(await p.evaluate(()=>ninth.notes.every(([hz,t],i,a)=>hz>80 && hz<1700 && (!i || t>a[i-1][1])) &&
      XiyinWorkshop.playing()),'Web Audio scheduled correct pitches and monotonic note times');
    await screenshot('melody-320');
    await click('.melody-play');
    check(await p.evaluate(()=>!XiyinWorkshop.playing() && ninth.closed>0),'local stop closes audio graph');
    await click('.melody-play');await click('.work-tabs button');
    check(await p.evaluate(()=>!XiyinWorkshop.playing()),'switching draft stops music');
    await click('.pin-draft');await idle();
    check(projects[1].pinned===1 && !projects[0].pinned && projects[1].kept===2,'pinning replaces only the desk choice');
    await back();await visit(0);
    await click('.project-step .hobby-origin');
    check(await shown('.project-steps li:nth-child(2).marked-card') && await shown('.number-weave'),
      'technique points to the earlier version it used');
    check(!await p.locator('.puzzle-answer').count() && await p.locator('.puzzle-cell').count()===64 &&
      (await p.locator('.puzzle-clue.across').first().textContent())==='0','answer concealed, zero row supported');
    check(await stayInside() && await p.locator('.puzzle-cell').first().evaluate(el=>el.getBoundingClientRect().width>=24),
      'all 64 cells fit 320px and allow individual taps');
    await size(390,844);await center('.work-gallery');
    const editsBefore=edits().length;
    const cells=p.locator('.puzzle-cell');
    await cells.first().click();
    await p.keyboard.press('ArrowRight');
    await p.keyboard.press('Enter');
    await click('.puzzle-tools button:nth-child(2)');await cells.nth(2).click();
    check(await cells.nth(1).getAttribute('data-fill')==='1' && await cells.nth(2).getAttribute('data-fill')==='2',
      'keyboard, fill and cross');
    await click('.puzzle-tools button:last-of-type');
    check(await cells.nth(2).getAttribute('data-fill')==='0','undo cross');
    await button('重新填').click();await click('.puzzle-tools button');
    const expected=projects[2].steps[1].artifact.rows.join('');
    await cells.evaluateAll((nodes,want)=>nodes.forEach((el,i)=>{if(want[i]==='1')el.click();}),expected);
    check((await p.locator('.puzzle-notice').textContent()).includes('拼好了') && edits().length===editsBefore,
      'solution checked locally against clues');
    await screenshot('number-weave');
    await button('对照原图').click();await see('.puzzle-answer');
    await button('收起原图').click();
    check(!await p.locator('.puzzle-answer').count(),'answer removed when closed');
    await clearReader();await see('#book-keepsake[data-piece=melody]');
    Object.assign(desk,{activity:'compose',object:'score',label:'写了几小节'});advance();
    await see('#room[data-activity=compose][data-look=write]');
    check(await shown('#book-keepsake .melody-roll') && !await p.evaluate(()=>XiyinWorkshop.playing()),
      'desk follows a composing event without replaying the tune');
    await click('#room-project');await idle();
    await button('暂停这个项目').click();await idle();
    check(!await shown('.melody-play[aria-pressed=true]') && await shown('button.pin-draft[aria-pressed=true]'),
      'paused item allows withdrawing old pin');
    await click('.pin-draft');await idle();
    check(!projects[1].pinned && !await shown('button.pin-draft'),'no new pin on paused item');
    await button('继续这个项目').click();await idle();await back();
    await click('.projects details summary');await book(idea.title).click();
    check(!await shown('.work-gallery') && !await shown('.pin-draft') && await shown('.project-text'),
      'a thought cannot pass for a finished object');
    await back();await click('#hobbies-toggle');await idle();
    check(!await shown('.project-link') && !await shown('#room-project') &&
      await p.locator('#book-keepsake').evaluate(el=>!el.childElementCount),'practice pause removes links and room sample');
    await click('#hobbies-toggle');await idle();await visit(0);
    conflict=true;
    await click('.pin-draft');
    await button('重新打开书房').waitFor();
    check(!await shown('.work-draft') && !await shown('.project-intro'),'stale edit clears current draft');
    conflict=false;
    await button('重新打开书房').click();await idle();await visit(1);await click('.melody-play');
    await visible(false);
    check(await quiet() && !await shown('.work-gallery') && await p.evaluate(()=>!XiyinWorkshop.playing()),
      'background stops rehearsal and hides private gallery');
    studio.hobbiesPaused=true;advance();await visible(true);
    await wait(()=>!document.getElementById('reader').open);
    check(!await p.locator('#studio').textContent() && !await p.locator('#book-keepsake').textContent(),
      'external withdrawal clears hidden material');
    await openStudio();
    check(!await shown('.project-link') && await shown('#hobbies-toggle'),'chat pause blocks practice list');
    await clearReader();
    studio.hobbiesPaused=false;advance();await see('#room-project');

    // The player should preserve old preferences and use a fresh cancellation handle for
    // each unbroken R6 performance, including retries and the single prefetched part.
    await openVoice();
    const menu = p.locator('#voice-choice');
    const choices=await menu.locator('option').allTextContents();
    check(['潮声','涟漪','汐语','轻澜'].every((name,i)=>choices[i]?.includes(name)) &&
      await menu.inputValue()==='xiyin-zh' && !await p.locator('#auto-speak').isChecked(),'R3 remains the default');
    await choose('xiyin-zh-r5');await closeVoice();await p.reload();await see('#open-room');await openVoice();
    check(await menu.inputValue()==='xiyin-zh-r5','saved fifth voice still selected');
    await closeVoice();await click('#open-room');await animate();await openVoice();
    await choose('xiyin-zh-r6');await screenshot('voice-sixth');
    await click('#voice-preview');await wait(()=>ninth.played.length===1);
    preview=await p.evaluate(()=>ninth.played[0]);
    check(voice().length===1 && voice()[0].value.preview && voice()[0].value.voice==='r6' &&
      !voice()[0].value.playback && Math.abs(preview.volume-.84)<.005,'R6 preview and gain');
    await click('#voice-preview');
    check(stops().length===0,'no audio cancellation for preview');
    await p.locator('#auto-speak').check();await closeVoice();
    retry=1;
    await p.locator('#message').fill('没事，看看你。');await click('#send');await see(playing);
    await wait(()=>ninth.mouth.length>7 && document.getElementById('window-art').dataset.speaking==='true');
    await screenshot('speaking');
    const first=voice()[1].value.playback;
    await waitUntil(()=>voice().length===4,'R6 initial rate limit retried and next phrase prefetched');
    check(/^[a-f0-9]{32}$/.test(first) && turns().at(-1).warm==='r6' &&
      voice().slice(1).every(({value})=>value.playback===first && value.voice==='r6' && !value.text &&
        value.id===turns().at(-1).value.requestId) && voice().slice(1).map(r=>r.value.part).join()==='0,0,1',
      'only one ID and one playback handle for the two phrases');
    check(await p.evaluate(()=>new Set(ninth.mouth).size>3 &&
      Math.abs(ninth.played.at(-1).rate-.9748)<.01),'actual PCM changes the jaw and preserves rate');
    await click('#room-still');check(await quiet(),'static turns off articulation during an utterance');
    await click('#room-still');await see('#window-art[data-speaking=true]');
    await p.evaluate(()=>XiyinRoom.refresh(true));
    await see('#window-art[data-speaking=true]');
    check(await p.evaluate(()=>!ninth.last.paused) && voice().length===4,'resume and desk refresh keep the same clip');
    await wait(()=>ninth.played.length>=3);
    gap=await p.evaluate(()=>ninth.played[2].time-ninth.ended[0]);
    check(gap>28 && gap<450,'real server pause used between phrases');
    await wait(()=>document.getElementById('speech-dock').hidden);
    check(!stops().length && await p.locator('#window-art').getAttribute('data-speaking')==='false',
      'natural end closes mouth without cancellation');
    holdPart=true;
    await click('.read-reply');await see(playing);
    await waitUntil(()=>voice().at(-1).value.part===1 && voice().at(-1).value.playback!==first,'replay starts a fresh task');
    const old=voice().at(-1).value.playback;
    await click('#end-speech');
    await waitUntil(()=>stops().at(-1)?.value.stop===old,'the abandoned prefetch is cancelled');
    check(await p.evaluate(()=>ninth.last.paused && document.getElementById('window-art').dataset.speaking==='false'),
      'local stop and lip release are immediate');
    holdPart=false;
    await click('.read-reply');await see(playing);
    check(voice().at(-1).value.playback!==old && stops().length===1,'same reply can start again after stop');
    await click('#open-room');
    check(await quiet() && await p.evaluate(()=>!ninth.last.paused),'hiding room stops only the illustration');
    await click('#open-room');await see('#window-art[data-speaking=true]');
    await openStudio();await visit(1);await click('.melody-play');
    await waitUntil(()=>stops().length===2,'explicit local music interrupts the voice');
    check(await p.evaluate(()=>ninth.last.paused && XiyinWorkshop.playing()),'only music is left playing');
    await clearReader();
    await click('#open-mic');check(await p.evaluate(()=>ninth.asked===0),'no automatic access to microphone');
    await click('#mic-turn-opt');await see(readyMic);
    check(calls.some(r=>r.path==='mic-ready' && r.warm==='r6'),'explicit microphone turn warms the selected voice');
    const before=stops().length;
    // A standalone “嗯” is deliberately not a continue signal while another “嗯” is sounding.
    // Exercise assent over the longer line, which does not contain either cue.
    await p.locator('.read-reply').last().click();await see(playing);
    for(const cue of ['嗯。','你继续读吧。']){
      micReply=cue;
      const turnsBefore=turns().length;
      await say();await see('#mic-resume');
      await wait(()=>ninth.last.paused && document.getElementById('window-art').dataset.speaking==='false');
      await see(playing);await see(readyMic);
      check(turns().length===turnsBefore && stops().length===before && !await shown('#mic-review'),
        'brief acknowledgement resumes playback '+cue);
    }
    micReply='停一下。';
    await say();await wait(()=>document.getElementById('speech-dock').hidden);
    await waitUntil(()=>stops().length===before+1,'spoken stop cancels remote job');
    await click('#mic-end');
    await click('.read-reply');await see(playing);
    await openVoice();await click('#speech-enabled');await closeVoice();
    await waitUntil(()=>stops().length===before+2,'voice off also interrupts');
    check(!await shown('.read-reply') && await p.evaluate(()=>ninth.last.paused && !ninth.tracks.some(t=>t.readyState==='live')),
      'no active voice or input after switch-off');
    await openVoice();await click('#speech-enabled');await closeVoice();
    await click('.read-reply');await see(playing);
    state.voiceSixth=false;
    await wait(()=>document.getElementById('speech-dock').hidden);
    await openVoice();
    check(await menu.inputValue()==='xiyin-zh' && !await menu.locator('[value="xiyin-zh-r6"]').count() &&
      !await p.locator('#auto-speak').isChecked(),'removing R6 never causes an automatic fallback performance');
    await closeVoice();await click('#room-project');await idle();await see('.work-gallery');
    state.role='访客';state.conversation='another-view';state.items=[];
    await wait(()=>document.getElementById('open-room').hidden);
    check(!await p.locator('#studio').textContent() && !await p.locator('#book-keepsake > *').count() &&
      !await shown('#room') && !await shown('#open-mic') && await quiet(),'identity switch clears the workshop and stops motion');
    check(!errors.length,'no errors under gateway CSP');
    return {status:'PASS',checks:checks.length,screens,handSamples,gapMs:Math.round(gap),voiceJobs:stops().length+1};
  } catch (error) {
    await p.screenshot({path:'failure.png'}).catch(()=>{});
    throw Error(JSON.stringify({last:checks.at(-1),message:error.message.slice(0,700),errors:errors.slice(0,3)}));
  } finally {await c.close();}
};
inBrowser(browser,'ninth').catch(error=>{console.error(error.stdout || error.message);process.exitCode=1;});
