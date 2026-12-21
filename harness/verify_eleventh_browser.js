// python -B harness/verify_studio_11.py --sample
// node harness/verify_eleventh_browser.js
//
// Replay actual, synthetic studio projections in a disposable loopback-only
// Edge context. Never import a browser profile or contact a deployed service.
'use strict';
const {inBrowser} = require('./verify_eighth_browser');
const path = require('node:path');
const fs = require('node:fs');

const browser = async page => {
  const base = '__ORIGIN__';
  const source = __ROOM_SAMPLES__;
  const voiceFile = '__R8_ASSET__';
  const screens = [], checks = [], errors = [], calls = [];
  const check = (ok,note) => {
    if (!ok) throw Error(note);
    checks.push(note);
  };
  const state = {role:'搭档',conversation:'eleventh-example',items:[],historyRevision:'first',
    voiceEnabled:true,voiceSeventh:true,voiceEighth:true,speechInput:false};
  let pair = source.present;
  const held = pair.room.keepsake;
  const controls = () => calls.filter(r=>r.name==='studio' && r.value);
  const voice = () => calls.filter(r=>r.name==='voice' && !r.value.stop);
  let slowState, laggingRoom, missingDesk = false, roomFailure = false;
  function mutate(value) {
    // Accept only the exact choices used when generating these fixtures.
    if (pair.studio.version!==value.version) throw Error('stale version');
    if (value.action==='keepsake' && value.id===held.id && value.number===held.number &&
        Object.keys(value).sort().join()==='action,allow,id,number,version' && typeof value.allow==='boolean') {
      pair = value.allow ? source.present : source.withdrawn;
    } else if (value.action==='keepsakes' && Object.keys(value).sort().join()==='action,allow,version') {
      if (value.allow) pair = source.before;
      else {
        const version = 'corner-off';
        pair = {
          room:{...source.withdrawn.room,version,revision:version,keepsakesEnabled:false},
          studio:{...source.withdrawn.studio,version,revision:version,keepsakesEnabled:false,
            projects:source.withdrawn.studio.projects.map(row=>({...row,keepsakeOffer:null}))}
        };
      }
    } else if (value.action==='project_revisit' && value.id===held.id &&
        Object.keys(value).sort().join()==='action,allow,id,version' && typeof value.allow==='boolean') {
      const version = 'revisit-'+value.allow;
      pair = {
        room:{...pair.room,version,revision:version},
        studio:{...pair.studio,version,revision:version,projects:pair.studio.projects.map(row=>
          row.id===held.id ? {...row,revisitEnabled:value.allow} : row)}
      };
    } else throw Error('unplanned studio edit');
  }
  const c = await page.context().browser().newContext({viewport:{width:390,height:844},
    timezoneId:'Asia/Shanghai',deviceScaleFactor:1,serviceWorkers:'block',isMobile:true,hasTouch:true});
  await c.grantPermissions([],{origin:base});
  const p = await c.newPage();
  p.setDefaultTimeout(7800);
  // Actual media timing routed to an isolated, unmonitored stream. Do not use
  // any computer recording device, speaker output or real microphone.
  await c.addInitScript(()=>{
    const test = window.eleventh = {played:[],permission:0,moves:[],events:[],tones:[]};
    const record=kind=>test.events.push([kind,performance.now()]);
    document.addEventListener('click',event=>{
      if(event.target.closest('#end-speech'))record('stop');
      if(event.target.closest('.read-reply'))record('read');
      if(event.target.closest('#send'))test.sight=document.getElementById('pupils').getAttribute('transform');
    },true);
    const sinks=new WeakMap(),connect=AudioNode.prototype.connect;
    AudioNode.prototype.connect=function(target,...args) {
      if(target===this.context.destination) {
        if(!sinks.has(this.context))sinks.set(this.context,this.context.createMediaStreamDestination());
        target=sinks.get(this.context);
      }
      return connect.call(this,target,...args);
    };
    const oscillator=AudioContext.prototype.createOscillator;
    AudioContext.prototype.createOscillator=function() {
      const source=oscillator.call(this),start=source.start.bind(source);
      source.start=at=>{test.tones.push([source.frequency.value,at]);start(at);};
      return source;
    };
    const Native = window.Audio;
    window.Audio=function(){
      const audio = new Native();
      test.context ||= new AudioContext();
      test.stream ||= test.context.createMediaStreamDestination();
      test.context.createMediaElementSource(audio).connect(test.stream);
      audio.addEventListener('playing',()=>{test.played.push(audio.volume);test.audio=audio;record('playing');});
      // Stop releases src and calls load() immediately. In Edge this can drop
      // the queued pause event. Record the synchronous native paused state.
      const pause=audio.pause.bind(audio);
      audio.pause=()=>{
        const playing=!audio.paused;
        pause();
        if(playing && audio.paused) record('paused');
      };
      return audio;
    };
    Object.defineProperty(navigator.mediaDevices,'getUserMedia',{value:async()=>{
      test.permission++;throw Error('mic disabled');
    }});
    const battery = test.battery = Object.assign(new EventTarget(),{level:.7,charging:false});
    Object.defineProperty(navigator,'getBattery',{value:async()=>battery});
    document.addEventListener('DOMContentLoaded',()=>{
      const room=document.getElementById('room');
      new MutationObserver(changes=>{
        for (const {target,attributeName:key} of changes) {
          if (!['pupils','head-rig','left-brace','page-edge'].includes(target.id)) continue;
          if (key==='transform'||key==='d') {
            test.moves.push([target.id,Math.round(performance.now()),target.getAttribute(key),room.dataset.look]);
          }
        }
      }).observe(room,{attributes:true,subtree:true});
    });
  });
  p.on('pageerror',e=>errors.push(e.message));
  p.on('console',m=>{if(m.type()==='error' && !m.text().includes('Failed to load resource')) errors.push(m.text());});
  const first = sel => p.locator(sel).first();
  const click = sel => first(sel).tap();
  const see = sel => first(sel).waitFor();
  const shown = sel => first(sel).isVisible();
  const text = sel => first(sel).innerText();
  const idle = () => see('#studio:not([aria-busy]):not([hidden])');
  const done = () => p.getByRole('button',{name:'关闭书架',exact:true}).tap();
  const closeVoice = () => p.getByRole('button',{name:'关闭声音与表情设置',exact:true}).tap();
  const hidden = value => p.evaluate(hide => {
    Object.defineProperty(document,'hidden',{value:hide,configurable:true});
    document.dispatchEvent(new Event('visibilitychange'));
  },value);
  const refresh = () => p.evaluate(()=>XiyinRoom.refresh(true));
  const quiet = () => p.evaluate(()=>document.getElementById('window-art').dataset.active==='false' &&
      !document.getElementById('room').getAnimations({subtree:true}).length);
  const next = async test=>{
    const start=Date.now();
    while(!test() && Date.now() - start < 7000)await p.waitForTimeout(40);
    if(!test())throw Error('request not observed');
  };
  const set = (width,height) => p.setViewportSize({width,height});
  const fits = () => p.evaluate(() => {
    const {documentElement:root}=document;
    if(root.scrollWidth>innerWidth+1 || root.scrollHeight>innerHeight+1) return 'screen';
    const reader=document.querySelector('dialog[open]');
    if(reader) return reader.scrollWidth>reader.clientWidth+1 ? 'dialog width' : '';
    const art=document.getElementById('window-art').getBoundingClientRect();
    const x=art.x+.685*art.width,y=art.y+.325*art.height;
    for (const btn of document.querySelectorAll('#room button')) {
      const r=btn.getBoundingClientRect();
      if(!r.width)continue;
      if (r.left < -1 || r.top < -1 || r.bottom>innerHeight+1 || r.right>innerWidth+1 ||
          r.width<36 || r.height<34 || x>r.left && x<r.right && y>r.top && y<r.bottom ||
          !btn.contains(document.elementFromPoint(r.left+r.width/2,r.top+r.height/2))) {
        return [btn.id || btn.className,r.left,r.top,r.width,r.height].join(' ');
      }
    }
    return '';
  });
  const snap = async name => {
    await p.waitForTimeout(390);
    await p.screenshot({path:name+'.png'});
    screens.push(name);
    const miss = await fits();
    check(!miss,name+' fits '+miss);
  };
  await c.route('**/*',async route => {
    const req=route.request(), url=req.url(), headers=req.headers();
    if(!url.startsWith(base+'/')) {errors.push('off loopback');return route.abort();}
    if(missingDesk && ['/desk.js','/desk.css','/xiyin-window-8471cd39.webp'].includes(url.slice(base.length)))return route.abort();
    if(!url.startsWith(base+'/api/web/'))return route.continue();
    const name=url.slice(base.length+9);
    const value=req.method()==='POST'?req.postDataJSON():null;
    calls.push({name,value,headers});
    const ok=json=>route.fulfill({json}).catch(()=>{});
    if(name==='state') {
      if(slowState)await slowState;
      return ok({...state,studioRevision:state.role==='搭档'?pair.room.revision:undefined});
    }
    if(headers['x-conversation']!==state.conversation)errors.push('wrong conversation '+name);
    if(name==='room' && !value) {
      if(roomFailure)return route.fulfill({status:503,json:{error:'稍后重试'}});
      const result=pair.room;
      if(laggingRoom) {
        const old=laggingRoom;laggingRoom=null;
        await old;
      }
      return ok(result);
    }
    if(name==='studio') {
      if(headers['x-studio-format']!=='pages-v1')errors.push('missing format');
      if(value) {
        try {mutate(value);}
        catch(e){errors.push(e.message);return route.fulfill({status:409,json:{error:e.message}});}
      }
      return ok(pair.studio);
    }
    if(name==='voice') {
      if(value.stop)return ok({});
      return route.fulfill({path:'../../../docs/samples/'+voiceFile,contentType:'audio/wav',
        headers:{'X-Voice-More':'0'}}).catch(()=>{});
    }
    if(name==='turns') {
      await p.waitForTimeout(520);
      state.items.push({kind:'turn',id:value.requestId,text:value.text,reply:'嗯？',status:'ready',
        citations:[],presence:{expression:'curious',gesture:'tilt',pauseMs:190,rate:1,pitch:1}});
      return ok({});
    }
    if(name==='books')return ok({books:[]});
    errors.push('unexpected API '+name);
    return route.fulfill({status:400,json:{}});
  });
  try {
    await p.goto(base);
    await see('#open-room');
    check(!calls.some(r=>['studio','room','voice'].includes(r.name)),'no private room, studio or voice on entry');
    await click('#open-room');
    await see('#room[data-painted=true] #window-art[data-active=true]');
    await see('#room-project');
    await snap('window');
    await set(1366,850);
    await p.waitForFunction(()=>document.getElementById('page-rig').getAttribute('opacity')==='0' &&
      document.getElementById('head-rig').getAttribute('transform')?.includes('6.5)'));
    await p.waitForTimeout(920);
    await first('#room').screenshot({path:'reading.png'});
    await p.locator('#message').fill('汐音？');
    await p.evaluate(()=>{eleventh.moves=[];});
    await click('#send');
    await see('#room[data-emotion=curious]');
    await p.waitForTimeout(950);
    await first('#room').screenshot({path:'here.png'});
    const pose = await p.evaluate(()=>{
      const m=eleventh.moves.filter(row=>row[3]==='listen');
      const at=name=>m.find(row=>row[0]===name)?.[1];
      return {eyes:at('pupils'),head:at('head-rig'),
        hand:document.getElementById('left-brace').getAttribute('opacity')};
    });
    check(pose.eyes<pose.head && Number(pose.hand)>.2,'eye leads the head, finger stays on paper');
    await see('#room[data-look=read]');
    await p.waitForTimeout(1200);
    await first('#room').screenshot({path:'same-line.png'});
    check(await p.evaluate(()=>!!eleventh.sight && document.getElementById('pupils').getAttribute('transform')===eleventh.sight),
      'eyes return to the point actually saved on that sheet');
    check(await p.evaluate(()=>!eleventh.moves.some(row=>row[0]==='page-edge') &&
      document.getElementById('left-brace').getAttribute('opacity')==='0' &&
      !eleventh.played.length && !eleventh.permission),'resumed without page turn, write, mic or autoplay');
    pair={...source.present,room:{...source.present.room,energy:.26,desk:{activity:'rest',label:'歇一会儿',outfit:'night'}}};
    await refresh();await see('#window-art[data-dozing=true]');
    await first('#room').screenshot({path:'drowsy.png'});
    await p.locator('#message').fill('汐音？');await click('#send');
    await see('#window-art[data-dozing=false]');await see('#room[data-emotion=curious]');
    check(!controls().length,'only low energy plus rest produces a doze, interrupted on input');
    pair=source.present;
    await refresh();await see('#room[data-look=read]');
    await set(390,844);
    await p.locator('#message').fill('还没发出的小纸条');
    await click('#room-visit');
    await see('.folio');
    const sizes = [[390,844],[320,568],[844,390],[1366,850],[820,1180],[768,768],[1024,768],[1920,1080]];
    for (const [w,h] of sizes) {
      await set(w,h);
      for (const place of ['desk','shelf','frame']) {
        await click('#place-'+place);
        await snap(place+'-'+w);
      }
    }
    check(!calls.some(r=>r.name==='studio' || r.name==='voice'),'no full studio read, write, playback or page advance from looking around');
    await set(390,844);
    await click('.desk-frame');await idle();await see('.frame-offer');
    await snap('chosen');
    check((await text('.project-intro')).includes(held.title) && await shown('.work-draft[data-number="'+held.number+'"]') &&
      (await text('.frame-control'))==='从纪念角收起','frame opens the exact independent version');
    await done();await click('#place-shelf');
    check((await text('.shelf-resume')).includes('我读到 4 · 汐音读到 3'),'separate positions on a real synthetic book');
    await p.locator('.volume').nth(1).tap();
    check((await text('.shelf-resume')).includes('我还没放书签'),'an unmarked book stays unmarked');
    await click('.volume');
    await click('.shelf-resume');await idle();await snap('book');
    check((await text('.reading-sheet')).includes('第 4 页') && !controls().length,'mark is not advanced on open');
    check(await quiet(),'the hidden portrait and weather rest behind a long reading session');
    await done();await see('#window-art[data-active=true]');
    check(await first('#page-rig').getAttribute('opacity')==='0','closing the reader does not turn another page');
    await click('#place-desk');await click('.trail-slip');await idle();
    await see('.interest-note[open]');await snap('interest');
    check(await shown('.work-draft[data-number="2"]') && (await text('.interest-lines')).includes('交换针脚'),
      'desk interest leads to its actual second trial');
    await click('.interest-lines button');
    check((await text('.project-intro')).includes('两行音符以后') && await shown('.work-draft[data-number="2"]'),
      'origin jumps to the old melody draft, not the copy chosen for display');
    await done();await click('#desk-library');await idle();await first('.frame-choices > summary').tap();await snap('collection');
    await done();
    await first('#place-desk').focus();await p.keyboard.press('End');await see('.desk-frame');
    check(await shown('#place-frame[aria-selected=true]'),'tablist keyboard path');
    await click('#room-still');
    check(await quiet(),'static disables motion in every layer');
    await click('#room-still');
    await p.emulateMedia({reducedMotion:'reduce'});await see('#room[data-still=true]');
    check(await quiet(),'reduced motion disables furniture and eyes');
    await p.emulateMedia({reducedMotion:'no-preference'});
    await p.evaluate(()=>{eleventh.battery.level=.13;eleventh.battery.dispatchEvent(new Event('levelchange'));});
    check(await quiet(),'low battery, no animation');
    await p.evaluate(()=>{eleventh.battery.charging=true;eleventh.battery.dispatchEvent(new Event('chargingchange'));});
    await see('#window-art[data-active=true]');
    await p.keyboard.press('Escape');
    check(await shown('#room-visit') && await first('#message').inputValue()==='还没发出的小纸条',
      'leaving the room restores the composer without posting');
    await click('#room-focus');
    check(!await shown('#room-visit') && !await text('#room-interior').then(t=>t.includes(held.title)),'quiet view removes keepsake data');
    await click('#room-leave');
    await click('#open-presence');await first('#voice-choice').selectOption('xiyin-zh-r8');
    await snap('late-tide');
    await click('#voice-preview');await p.waitForFunction(()=>eleventh.played.length===1);
    check(voice()[0].value.preview && voice()[0].value.voice==='r8' && !voice()[0].value.text &&
      await p.evaluate(()=>Math.abs(eleventh.played[0]-.84)<.005),'R8 preview, original routing and gain');
    await click('#voice-preview');await closeVoice();
    await click('.read-reply');await see('#window-art[data-speaking=true]');
    const job=voice().at(-1).value;
    check(job.id && job.voice==='r8' && /^[0-9a-f]{32}$/.test(job.playback),'R8 playback has its own cancellation token');
    await click('#end-speech');
    await p.waitForFunction(()=>eleventh.events.at(-1)?.[0]==='paused');
    await p.locator('.read-reply').last().tap();
    await p.waitForFunction(()=>eleventh.events.at(-1)?.[0]==='playing');
    const audioMs=await p.evaluate(()=>{
      const recent=eleventh.events.slice(-4);
      const [stop,pause,read,playing]=recent.map(row=>row[1]);
      return {events:recent.map(row=>row[0]),stopToPause:Math.round(pause-stop),
        nextReadToPlaying:Math.round(playing-read),stopToNextPlaying:Math.round(playing-stop)};
    });
    const resumed=voice().at(-1).value;
    check(audioMs.events.join()==='stop,paused,read,playing' && resumed.id!==job.id && resumed.playback!==job.playback,
      'actual browser stop, pause, next read and playing are distinct');
    await click('#more');await click('#visit-desk');await see('.folio');
    await next(()=>calls.some(r=>r.name==='voice' && r.value.stop===resumed.playback && r.value.voice==='r8'));
    check(await p.evaluate(()=>eleventh.audio.paused && !eleventh.permission),'entering from more stops playback, never opens mic');
    await click('#desk-back');
    await click('#open-presence');await click('#speech-enabled');await closeVoice();
    await p.reload();await see('#open-room');await click('#open-presence');
    check(!await first('#speech-enabled').isChecked() && !await shown('#voice-controls'),'off survives reload');
    await click('#speech-enabled');
    check(await first('#voice-choice').inputValue()==='xiyin-zh-r8','R8 selection survives mute and reload');
    state.voiceEighth=false;
    await p.waitForFunction(()=>!document.querySelector('option[value="xiyin-zh-r8"]'));
    check(await first('#voice-choice').inputValue()==='xiyin-zh','retiring candidate restores default');
    state.voiceEighth=true;
    await p.waitForFunction(()=>document.getElementById('voice-choice').value==='xiyin-zh-r8');
    await closeVoice();
    await click('#more');await click('#visit-desk');await click('#place-frame');await see('.desk-frame');
    await click('#desk-back');
    check(!await shown('#room'),'room opened from More restores closed window');
    await click('#open-room');await click('#room-visit');await click('#place-frame');await see('.desk-frame');

    const other=await c.newPage();
    await other.goto(base);await other.locator('#more').tap();await other.locator('#visit-desk').tap();
    await other.locator('#place-frame').tap();await other.locator('.desk-frame').tap();
    await other.locator('.frame-offer').waitFor();
    let allowOld;
    laggingRoom = new Promise(resolve=>{allowOld=resolve;});
    await other.evaluate(()=>{XiyinRoom.refresh(true);});
    await next(()=>!laggingRoom);
    await click('.desk-frame');await idle();await click('.frame-control');await idle();
    await other.waitForFunction(()=>!document.getElementById('reader').open &&
      !!document.querySelector('.blank-frame') && !document.getElementById('studio').textContent);
    allowOld();
    await other.waitForTimeout(300);
    check(await other.locator('.blank-frame').isVisible() && !await other.locator('.brass-plate').count(),
      'another tab and a stale room response cannot restore a withdrawn piece');
    await other.close();
    await done();await see('.blank-frame');
    await snap('empty-frame');
    await click('.blank-frame');await idle();await see('.frame-choices[open]');
    await click('.collection-link');await see('.frame-offer');await click('.frame-control');await idle();await done();
    await see('.brass-plate');
    check(controls().map(r=>r.value.allow).join()==='false,true','only explicit placement or withdrawal writes');
    await click('#desk-library');await idle();await click('.frame-choices > summary');
    await p.getByRole('button',{name:'关闭纪念角',exact:true}).tap();await idle();await done();await see('.blank-frame');
    check((await text('.frame-caption')).includes('已关闭'),'closing the corner removes the piece');
    await click('.blank-frame');await idle();
    await p.getByRole('button',{name:'开启纪念角',exact:true}).tap();await idle();await done();await see('.blank-frame');
    check(!await shown('.brass-plate'),'reopening never silently replaces a retired piece');
    pair=source.reprise;await refresh();
    const returnTrips=pair.studio.projects.filter(row=>row.steps.some(s=>s.kind==='revise' && s.artifact && s.reprise));
    const project = async row => {
      await click('#desk-library');await idle();
      const index=pair.studio.projects.filter(other=>other.title===row.title).indexOf(row);
      const link = p.locator('.project-link').filter({hasText:row.title}).nth(index);
      if (!await link.isVisible())await click('details:has(.project-more)>summary');
      await link.tap();await see('.work-gallery');
    };
    check(returnTrips.some(row=>row.kind==='melody') && returnTrips.length>=2,'saved third drafts including a melody');
    for (const row of returnTrips) {
      const {number,spot}=row.steps.find(s=>s.kind==='revise' && s.reprise).reprise;
      await project(row);
      await click('.work-tabs button:nth-child(3)');
      if(row.kind!=='melody') {
        await click('.reprise-link');
        const marker=row.kind==='nonogram'?'.puzzle-clue.across.spot-row':'.spot-marker';
        check(await first('.version-choice').inputValue()===String(number) &&
          await p.locator('.work-gallery '+marker).count()===2 &&
          (await text('.version-changes')).includes('对照第 '+spot+' 行') && !await p.locator('.puzzle-answer').count(),
          'third '+row.kind+' draft compared with true source and row '+spot);
        await click('.work-tabs button:last-of-type');
        check(!await p.locator('.work-gallery '+marker).count(),'release row marks on returning to '+row.kind);
        await done();
        continue;
      }
      await click('.melody-first');
      await see('.melody-first[aria-pressed=true]');
      const version=row.steps.find(s=>s.version===3 && s.artifact);
      let pos=0;
      const count=version.artifact.notes.filter(([pitch,ticks,gain])=>{
        const before=pos<64;pos+=ticks;
        return before && pitch && gain;
      }).length;
      check(await p.evaluate(()=>eleventh.tones.length)===count,'only notes starting in the first four measures were scheduled');
      await click('.reprise-link');
      const select=first('.version-changes select:not(.version-choice)');
      check(await first('.version-choice').inputValue()===String(number) && await select.inputValue()===String(spot) &&
        await p.locator('.work-gallery .spot-marker').count()===2 && !await p.evaluate(()=>XiyinWorkshop.playing()),
        'third draft compared to its true origin, retained bar '+spot);
      await set(1366,850);await first('.work-gallery').evaluate(el=>el.scrollIntoView({block:'start'}));
      await snap('reprise-'+number);
      await click('.work-gallery .melody-excerpt');
      await see('.work-gallery .melody-excerpt[aria-pressed=true]');
      await select.selectOption(spot===1?'5':'1');
      check(!await p.evaluate(()=>XiyinWorkshop.playing()),'a change of bar releases queued notes');
      await first('.version-choice').selectOption(number===1?'2':'1');
      check(await p.locator('.work-gallery .spot-marker').count()===2,'switch comparison between first and second draft');
      await click('.work-tabs button:last-of-type');
      check(!await p.locator('.work-gallery .spot-marker').count() && await shown('.melody-first'),'closing comparison releases highlights');
      await p.evaluate(()=>{eleventh.tones=[];});
      await done();await set(390,844);
    }
    pair=source.present;await refresh();
    for(const kind of ['weave','nonogram']) {
      const row=pair.studio.projects.find(row=>row.kind===kind && row.steps.filter(s=>s.artifact).length>=2);
      await project(row);await click('.work-tabs button:last-of-type');
      await click('.version-changes .duet-changes');
      const selector=kind==='weave'?'.changed-thread':'.changed-clue';
      check(await p.locator('.work-gallery '+selector).count()>=2 && !await p.locator('.puzzle-answer').count(),
        'independent '+kind+' comparison marks changes without showing any solution');
      await click('.work-tabs button:last-of-type');
      check(!await p.locator('.work-gallery '+selector).count(),'highlight released on leaving '+kind+' comparison');
      await done();
    }
    check(controls().length===4,'listening or comparing never submits a preference');
    pair=source.pinned;await refresh();await see('.brass-plate');
    const exact = async ()=>(await text('.project-intro')).includes(held.title) &&
      await shown('.work-draft[data-number="'+held.number+'"]');
    check(pair.room.project.id===held.id && pair.room.project.number===held.number &&
      JSON.stringify(pair.room.project.artifact)===JSON.stringify(held.artifact),'pinned and displayed editions really match');
    await click('#desk-back');
    check((await first('#room-project').getAttribute('aria-label')).includes('初稿'),'chat window names displayed version');
    await click('#room-project');await idle();check(await exact(),'chat window leads to that exact edition');await done();
    await click('#room-visit');await click('.folio');await idle();check(await exact(),'desk leads to that exact edition');await done();
    await click('#place-shelf');await click('.shelf-folio');await snap('folio');
    await click('.shelf-resume');await idle();check(await exact(),'shelf album leads to that exact edition');await done();
    await click('#place-frame');await click('.desk-frame');await idle();check(await exact(),'frame leads to that exact edition');
    await click('.revisit-control');await idle();
    check((await text('.revisit-control'))==='允许以后重做' && await exact() &&
      (await text('.frame-control'))==='从纪念角收起','stop revisiting independently of the pinned work and framing');
    await click('.revisit-control');await idle();
    check((await text('.revisit-control'))==='不再自动重做' &&
      controls().filter(r=>r.value.action==='project_revisit').map(r=>r.value.allow).join()==='false,true',
      'revisiting requires an explicit versioned change');
    await done();await see('.brass-plate');
    roomFailure=true;await refresh();await see('.retry-room');
    check(!await p.locator('.brass-plate').count() && !await first('#room-project').getAttribute('title'),
      'an unavailable room retains neither an image nor a title');
    roomFailure=false;await click('.retry-room');await see('.brass-plate');
    check(controls().length===6,'reading after an outage is free of writes');
    pair=source.present;await refresh();await see('.brass-plate');
    await hidden(true);
    check(!await p.locator('.brass-plate').count() && await quiet() && !await first('#room-project').getAttribute('title'),
      'background wipes references, their labels and motion');
    let releaseState;
    slowState=new Promise(resolve=>{releaseState=resolve;});
    await hidden(false);await p.waitForTimeout(160);
    check(!await p.locator('.desk-frame').count() && await shown('#session-check'),'no room before fresh owner state');
    pair=source.withdrawn;slowState=null;releaseState();await see('.blank-frame');
    pair=source.present;await refresh();await see('.brass-plate');
    await c.setOffline(true);await see('#session-check');
    check(!await p.locator('.brass-plate').count(),'network loss removes the print');
    pair=source.withdrawn;await c.setOffline(false);await see('.blank-frame');
    check(!await p.locator('.brass-plate').count(),'revocation honoured on reconnect');
    pair=source.present;await refresh();await see('.brass-plate');
    await click('.desk-frame');await idle();await see('.frame-control');
    state.conversation='another-partner';state.items=[];
    const newRoom={...source.present.room,revision:'other-partner',version:'other-partner',shelf:[],
      bookmark:null,draft:null,project:null,keepsake:null,trail:null};
    pair={room:newRoom,studio:{version:newRoom.version,revision:newRoom.revision,items:[],projects:[]}};
    await p.waitForFunction(()=>!document.getElementById('reader').open && document.getElementById('room').hidden);
    check(!await p.evaluate(label=>document.body.textContent.includes(label),held.title) &&
      !await p.locator('.desk-frame,.work-gallery,.interest-note').count() &&
      !await first('#message').inputValue(),'another partner starts with no project, title or unfinished text');
    await click('#more');await click('#visit-desk');await click('#place-shelf');await see('.empty-place');
    check(!await p.locator('.volume,.shelf-folio').count(),'an empty shelf cannot inherit a previous album');
    await click('#place-frame');await see('.blank-frame');
    state.role='游客';state.conversation='separate-example';
    await p.waitForFunction(()=>document.getElementById('open-room').hidden);
    check(!await shown('#room') && !await p.locator('.brass-plate').count() && await first('#visit-desk').isHidden() &&
      !await p.evaluate(label=>[document.body.textContent,JSON.stringify(localStorage),JSON.stringify(sessionStorage)]
        .some(content=>content.includes(label)),held.title),'guest and browser storage contain no former work');
    state.role='搭档';state.conversation='eleventh-example';pair=source.present;
    missingDesk=true;
    await p.reload();await see('#open-room');await click('#open-room');await see('#room[data-painted=false]');
    await click('#room-project');await idle();
    check(!await shown('#room-visit') && await shown('.project-intro'),'text and studio survive missing scene modules and portrait');
    await p.getByRole('button',{name:'‹ 回到书房',exact:true}).tap();
    await click('details:has(.unframe)>summary');
    check((await text('.unframe')).includes(held.title),'the fallback reader still offers withdrawal');
    await click('.unframe');await idle();
    check(!await p.locator('.unframe').count() && controls().length===7 && controls().at(-1).value.allow===false,
      'withdrawal remains usable if the whole room module fails');
    await done();await click('#open-room');
    check(!errors.length,'CSP and API checks '+errors.join(' / '));
    return {status:'PASS',screens,checks:checks.length,eyeLeadMs:pose.head-pose.eyes,voiceFile,audioMs,
      studioWrites:controls().length};
  } catch(error) {
    await p.screenshot({path:'failure.png'}).catch(()=>{});
    const recent=await p.evaluate(()=>eleventh?.events?.slice(-6)).catch(()=>[]);
    throw Error(JSON.stringify({message:error.message.slice(0,580),last:checks.at(-1),errors:errors.slice(0,3),recent}));
  } finally {await c.close();}
};
const samples = path.resolve(__dirname,'.stage1/eleventh-20261221/projects-ui');
if(!fs.existsSync(path.join(samples,'room.json')))throw Error('先运行 python -B harness/verify_studio_11.py --sample');
const snapshot=suffix=>Object.fromEntries(['room','studio'].map(name=>[name,
  JSON.parse(fs.readFileSync(path.join(samples,name+suffix+'.json'),'utf8'))]));
const source={present:snapshot(''),before:snapshot('-before'),withdrawn:snapshot('-withdrawn'),
  reprise:snapshot('-reprise'),pinned:snapshot('-pinned')};
const sound='xiyin-wanxi.wav';
if(!fs.existsSync(path.join(__dirname,'../docs/samples',sound)))throw Error('需要公开的晚汐试听样本');
const driver=browser.toString().replace('__R8_ASSET__',sound).replace('__ROOM_SAMPLES__',()=>JSON.stringify(source));
inBrowser(driver,'eleventh').catch(error=>{console.error(error.stdout || error.message);process.exitCode=1;});
