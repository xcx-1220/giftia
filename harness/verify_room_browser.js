// Real page, isolated harness and native browser media graph. Never open the physical microphone.
// verify_room.py supplies synthetic assets and credentials. No endpoint here can target production.
async page => {
  const f = "__ROOM_FIXTURE__";
  const origin = 'http://127.0.0.1:' + f.port;
  if (!page.url().startsWith(origin + '/')) throw Error('Only run against an isolated listener');
  const context = await page.context().browser().newContext({viewport:{width:390,height:844},
    serviceWorkers:'block', hasTouch:true});
  const p = await context.newPage(), errors = [], posted = [], status = [];
  const check = (ok, label) => { if(!ok) throw Error(label); };
  const click = sel => p.locator(sel).first().click();
  const wait = (sel,time=6500) => p.locator(sel).first().waitFor({timeout:time});
  const input = sel => p.locator(sel).first().inputValue();
  const visible = sel => p.locator(sel).first().isVisible();
  const inject = method => p.evaluate(method);
  const live = '#mic-dock[data-live="true"]';
  const playback = '#speech-dock[data-playing="true"]:not([hidden])';
  const reset = async () => {
    if (await visible('#mic-end')) await click('#mic-end');
    if (await visible('#end-speech')) await click('#end-speech');
  };
  p.setDefaultTimeout(7500);
  p.on('pageerror',e=>errors.push(e.message));
  p.on('request',req=>{
    if(req.method()==='POST')posted.push(req.url().slice(origin.length));
  });
  p.on('response',res=>{if(res.url().endsWith('/listen'))status.push(res.status());});
  await p.route('**/known-test.wav',route=>route.fulfill({path:f.wav,contentType:'audio/wav'}));
  await p.addInitScript(()=>{
    const w = window.roomTest = {active:[],asked:0, denied:false, armed:0, pauses:[], plays:0};
    const original = HTMLMediaElement.prototype.pause;
    HTMLMediaElement.prototype.pause = function(){
      const before = !this.paused;
      const r = original.call(this);
      if (before && this.paused && w.armed) {
        w.pauses.push(performance.now()-w.armed);
        w.armed = 0;
      }
      return r;
    };
    const play = HTMLMediaElement.prototype.play;
    HTMLMediaElement.prototype.play = function(){
      this.addEventListener('playing',()=>{w.plays++;w.audible=performance.now();},{once:true});
      return play.call(this);
    };
    w.tracks = ()=>w.active.filter(t=>t.readyState==='live').length;
    w.say = async (real=false)=>{
      const source = real ? w.ctx.createBufferSource() : w.ctx.createOscillator();
      if(real)source.buffer=await w.ctx.decodeAudioData(await (await fetch('/known-test.wav')).arrayBuffer());
      const gain = w.ctx.createGain();
      gain.gain.value = real ? 1 : .21;
      source.connect(gain).connect(w.out);
      w.armed=performance.now();
      source.start();
      if(!real)source.stop(w.ctx.currentTime+.23);
    };
    Object.defineProperty(navigator.mediaDevices,'getUserMedia',{value:async()=>{
      w.asked++;
      if (w.denied) throw new DOMException('Synthetic denial','NotAllowedError');
      if (w.delay) await new Promise(resolve=>setTimeout(resolve,500));
      if(!w.ctx) w.ctx=new AudioContext();
      await w.ctx.resume();
      w.out=w.ctx.createMediaStreamDestination();
      w.active.push(...w.out.stream.getTracks());
      return w.out.stream;
    }});
  });
  const hold = async()=>{
    const box=await p.locator('#mic-hold').boundingBox();
    await p.mouse.move(box.x+box.width/2,box.y+box.height/2);
    await p.mouse.down();
    await wait(live);
  };
  const begin = async(mode='press')=>{
    await click('#open-mic');
    await click(mode==='press'?'#mic-press-opt':'#mic-turn-opt');
    if(mode==='turn')await wait(live);
  };
  try{
    await p.goto(origin);
    await p.getByLabel('会话凭据').fill(f.owner);
    await click('#enter');
    await wait('#open-room');
    check(await p.locator('#window-painting').getAttribute('href') === null, 'Closed room fetched the portrait');
    await click('#open-room');
    await wait('#room[data-painted=true] #window-painting');
    await wait('.read-reply');
    if (f.timing) {
      // Real page capture → independent recognizer → scripted offline text → synthesis → playing.
      // No additional permission, physical mic, or requests to an external model.
      await inject(() => {
        const call = window.fetch;
        window.fetch = async (...args) => {
          const key = String(args[0]).split('/').pop();
          if (key === 'voice') roomTest.voiceAt = performance.now();
          const response = await call.apply(window, args);
          if (key === 'listen') roomTest.heard = performance.now();
          return response;
        };
        document.addEventListener('pointerup', e => {
          if(e.target.closest('#mic-hold')) roomTest.release = performance.now();
        }, true);
      });
      const times = [];
      for (const index of [0, 1]) {
        await click('#open-presence');
        await p.locator('#voice-choice').selectOption({index});
        await p.locator('#auto-speak').check();
        await p.getByRole('button',{name:'关闭声音与表情设置'}).click();
        await click('#open-mic');
        await p.locator('#mic-quick').check();
        await click('#mic-press-opt');
        for (const [n, reply] of f.timing.entries()) {
          await hold();
          await inject(() => roomTest.say(true));
          await p.waitForTimeout(f.duration+170);
          await p.mouse.up();
          const ok = await p.waitForFunction(count => roomTest.plays > count, times.length,
            {timeout:26000}).then(()=>true,()=>false);
          check(ok, 'No playback at '+index+'/'+n+' '+await p.locator('#mic-hint').innerText()+' '+
            await p.locator('#notice').innerText()+' '+status.join(','));
          const measurement = await inject(() => {
            const {release, heard, voiceAt, audible} = roomTest;
            return {asr:Math.round(heard-release), reply:Math.round(voiceAt-heard),
              synthesis:Math.round(audible-voiceAt), total:Math.round(audible-release)};
          });
          check(measurement.total > 0 && measurement.asr > 0 && measurement.reply > 0 &&
            measurement.synthesis > 0 && !await inject(()=>roomTest.tracks()), 'Invalid timings');
          check(await p.getByText(reply, {exact:false}).count() > 0, 'Wrong scripted reply');
          times.push({version:index+3, condition:['cold','warm','warm','fixed'][n],...measurement});
          await p.locator('#speech-dock').waitFor({state:'hidden', timeout:12000});
          await p.waitForTimeout(300);
        }
        await reset();
      }
      check(errors.length===0 && status.length===8 && status.every(s=>s===200) &&
        posted.filter(x=>x==='/api/web/turns').length===8, 'Failed or duplicated turn');
      const reads = () => posted.filter(x=>x==='/api/web/voice').length;
      const before = reads();
      await begin();
      await p.locator('#message').fill('一会儿我还有话说。');
      await click('#send');
      await p.waitForFunction(()=>!document.getElementById('send').disabled);
      await hold();
      await p.getByText('这段话等你说完再读。',{exact:false}).first().waitFor();
      await p.waitForTimeout(380);
      await p.mouse.move(20,10);await p.mouse.up();
      await p.waitForTimeout(820);
      check(before === reads() && !await visible('#end-speech') && !errors.length, 'Late reply played over partner');
      await reset();
      return {status:'PASS',times,overlapSilent:true};
    }
    for (const [control, target] of [['#room-bookmark', '.marked-card .source-page[open]'],
                                     ['#room-draft', '.marked-card.manuscript .study-quote']]) {
      await click(control);
      await wait('#reader[open] ' + target);
      await click('#reader [aria-label="关闭书架"]');
    }
    const project = await visible('#room-project');
    if (project) {
      const name = await p.locator('#room-project b').textContent();
      await click('#room-project');
      await wait('#reader[open] .project-intro');
      check(await p.locator('.project-intro h3').textContent() === name, 'Wrong project');
      if (await visible('.project-step .source-page summary')) {
        await click('.project-step .source-page summary');
        await wait('.project-step .source-page[open] .study-text');
      }
      await click('#reader [aria-label="关闭书架"]');
    }
    await p.emulateMedia({reducedMotion:'reduce'});
    await wait('#room[data-still="true"]');
    await p.emulateMedia({reducedMotion:'no-preference'});
    await wait('#room[data-still="false"]');
    await click('#room-still'); await wait('#room[data-still="true"]');
    await click('#room-still');
    await click('#open-presence');
    await p.locator('#room-look').selectOption('spring');
    check(await p.locator('#room').getAttribute('data-outfit')==='spring', 'Outfit control did not apply');
    await p.locator('#room-look').selectOption('night');
    check(await visible('#room .night-trim')&&!await visible('#room .spring-pin'),'Outfit layers did not change');
    const choices=await p.locator('#voice-choice option').allTextContents();
    check(choices[0].includes('潮声')&&choices[1].includes('涟漪'),'Both site voices must be independently selectable');
    const fifth=choices.some(name=>name.includes('汐语'));
    check(!fifth || choices[2].includes('汐语'), 'Fifth voice changed the default ordering');
    await p.locator('#voice-choice').selectOption({index:1});
    await p.getByRole('button',{name:'关闭声音与表情设置'}).click();
    await click('#open-mic');
    check(!await inject(()=>roomTest.asked),'Asked for microphone before consent');
    await click('#mic-press-opt');
    await inject(()=>roomTest.denied=true);
    await p.locator('#mic-hold').press('Space');
    await p.getByText('没有打开麦克风权限',{exact:false}).waitFor();
    check(await visible('#message'),'Permission failure blocked typing');
    await inject(()=>{roomTest.denied=false;roomTest.delay=true;});
    await begin();
    await p.locator('#mic-hold').press('Space');
    await reset();
    await p.waitForTimeout(650);
    check(!await inject(()=>roomTest.tracks()),'Late permission reopened input');
    await inject(()=>roomTest.delay=false);
    await begin();
    await hold();
    await p.mouse.move(20,10);
    await p.mouse.up();
    check(!await inject(()=>roomTest.tracks())&&!posted.includes('/api/web/listen'),'Slide cancel captured or uploaded');
    await hold();
    await inject(()=>roomTest.say(true));
    await p.waitForTimeout(f.duration+200);
    await inject(()=>roomTest.release=performance.now());
    await p.mouse.up();
    await wait('#mic-review',18000);
    const recognitionMs=await inject(()=>performance.now()-roomTest.release);
    const text=await input('#mic-text');
    check(text.includes('小叶子')&&status[0]===200,'End-to-end isolated ASR failed');
    check(!posted.includes('/api/web/turns')&&!await inject(()=>roomTest.tracks()),'Private transcript escaped');
    await p.locator('#mic-text').fill('改好再发，约在星期三。');
    await click('#mic-keep');
    check((await input('#message')).includes('星期三'),'Draft correction was dropped');
    await p.locator('#message').fill('');
    check(!posted.includes('/api/web/turns'),'Editing a transcript posted it');
    // Freeze only voice transport for device latency. Playback is a real 24 kHz WAV.
    let stall = 0, answer='我叫小禾明天三点见', uncertain=true, networkDelay=0;
    await p.route('**/api/web/voice',async route=>{
      try{
        if(stall)await p.waitForTimeout(stall);
        await route.fulfill({path:f.long,contentType:'audio/wav',headers:{'X-Voice-More':'0'}});
      }catch{}
    });
    await p.route('**/api/web/listen',async route=>{
      try{
        if(networkDelay)await p.waitForTimeout(networkDelay);
        await route.fulfill({json:{text:answer,uncertain}});
      }catch{}
    });
    await begin('turn');
    for(let k=0;k<f.rounds;k++){
      await click('.read-reply');
      await wait(playback);
      if(k===0)await wait('#window-art[data-speaking="true"]');
      await inject(()=>roomTest.say());
      await wait('#mic-resume');
      await p.waitForTimeout(48);
      check(!await visible(playback),'Playback failed to pause');
      check(await p.locator('#window-art').getAttribute('data-speaking')==='false','Mouth stayed open');
      await click('#mic-cancel');
      await click('#end-speech');
      await wait(live);
    }
    const delays=(await inject(()=>roomTest.pauses.slice(-100))).sort((a,b)=>a-b);
    check(delays.length===f.rounds,'Did not measure each interruption');
    const p95=delays[Math.ceil(delays.length*.95)-1];
    check((await p.locator('.playback-result').first().textContent()).includes('没播完'),
      'An interrupted reading counted as complete');
    // A response can arrive between voice detection and recognition. Keep it silent until resumed.
    const beforeLoad=await inject(()=>roomTest.plays);
    stall=620;
    await click('.read-reply');
    await wait('#end-speech');
    await inject(()=>roomTest.say());
    await wait('#mic-resume');
    await p.waitForTimeout(650);
    check(beforeLoad===await inject(()=>roomTest.plays),'Late speech over the user');
    await click('#mic-cancel');await click('#end-speech');
    check(await p.locator('.playback-result').first().textContent()==='尚未播放',
      'A prepared but unplayed response was counted as played');
    stall=0;
    await wait(live);
    answer='嗯';
    await click('.read-reply');await wait(playback);
    await inject(()=>roomTest.say());
    await wait('#mic-resume');await wait(playback);
    check(!posted.includes('/api/web/turns'),'Backchannel was posted');
    await wait(live);
    answer='等一下我来讲';
    await inject(()=>roomTest.say());await wait('#mic-resume');
    await p.locator('#speech-dock').waitFor({state:'hidden'});
    await wait(live);
    // A key time and identity stay a draft even with quick greetings enabled.
    await reset();
    await click('.read-reply');await wait(playback);
    await p.locator('#speech-dock').waitFor({state:'hidden',timeout:17000});
    check(await p.locator('.playback-result').first().textContent()==='已播放完','Incomplete playback progress');
    await click('#open-mic');await click('#mic-quick');await click('#mic-press-opt');
    answer='我叫小禾明天三点见';uncertain=false;
    await hold();await inject(()=>roomTest.say());await p.waitForTimeout(370);await p.mouse.up();
    await wait('#mic-review');
    check((await input('#mic-text'))===answer&&!posted.includes('/api/web/turns'),'Sensitive phrase auto-sent');
    await click('#mic-discard');
    networkDelay=900;
    await hold();await inject(()=>roomTest.say());await p.waitForTimeout(380);await p.mouse.up();
    await click('#mic-end');await p.waitForTimeout(1000);
    check(!await input('#mic-text')&&!await input('#message'),'Late transcript was restored');
    await begin('turn');
    await context.setOffline(true); await p.waitForTimeout(200);
    check(!await inject(()=>roomTest.tracks())&&!await visible('#mic-dock'),'Offline capture continued');
    await context.setOffline(false);
    await p.waitForTimeout(550);
    check(!await inject(()=>roomTest.tracks()),'Reconnection re-enabled the microphone');
    stall=950;
    const old=await inject(()=>roomTest.plays);
    await click('.read-reply');
    await wait('#end-speech');await click('#open-presence');
    await p.locator('#speech-enabled').uncheck();
    await p.waitForTimeout(1300);
    check(old===await inject(()=>roomTest.plays),'Late audio played after disabling');
    await p.getByRole('button',{name:'关闭声音与表情设置'}).click();
    check(!await visible('.read-reply'),'Playback controls remained after disabling');
    check(!errors.length,errors.join(' / '));
    return {status:'PASS',project,fifth,rounds:delays.length,medianMs:delays[Math.floor(delays.length/2)],p95Ms:p95,
      maxMs:delays.at(-1),recognitionMs,actualTranscripts:1,autoPosted:posted.filter(s=>s==='/api/web/turns').length,
      pausedWithinBudget:delays.filter(n=>n<=250).length};
  }finally{await context.close();}
}
