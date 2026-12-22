// node harness/verify_twelfth_playback.js
// The player, Web Audio and microphone worklet are real. Both fixtures are
// generated tones. All outputs go to unplayed streams. No device is opened.
'use strict';
const fs = require('node:fs');
const path = require('node:path');
const {inBrowser} = require('./verify_eighth_browser');
const dir=path.resolve(__dirname,'../output/playwright/twelfth-playback');
fs.mkdirSync(dir,{recursive:true});
for(const [index,ms] of [2050,790].entries()){
  const samples=ms*24;
  const wav=Buffer.alloc(44+samples*2);
  wav.write('RIFF');wav.writeUInt32LE(wav.length-8,4);wav.write('WAVEfmt ',8);
  wav.writeUInt32LE(16,16);wav.writeUInt16LE(1,20);wav.writeUInt16LE(1,22);
  wav.writeUInt32LE(24000,24);wav.writeUInt32LE(48000,28);wav.writeUInt16LE(2,32);
  wav.writeUInt16LE(16,34);wav.write('data',36);wav.writeUInt32LE(wav.length-44,40);
  for(let sample=24*110;sample<samples-24*135;sample++){
    wav.writeInt16LE(Math.round(Math.sin(2*Math.PI*240*sample/24000)*5600),44+2*sample);
  }
  fs.writeFileSync(path.join(dir,'part'+index+'.wav'),wav);
}
const browser=async page=>{
  const base='__ORIGIN__',errors=[],checks=[],calls=[];
  const check=(ok,note)=>{if(!ok)throw Error(note);checks.push(note);};
  const state={role:'搭档',conversation:'synthetic-playback',voiceEnabled:true,voiceEighth:true,
    voiceNinth:true,speechInput:true,historyRevision:'original',items:[],studioRevision:'first'};
  const room={version:'1',revision:'first',phase:'中午',hour:12,energy:.86,
    bookmark:{title:'风吹到这边',id:'a',step:1,hint:'第 1 页'},desk:{activity:'read',object:'none',outfit:'tide'}};
  const response=(text,id)=>({id,text,kind:'turn',status:'ready',reply:'那我接着把刚才那句话说完。',citations:[],
    presence:{expression:'tender',gesture:'nod',pauseMs:172,rate:1,pitch:1}});
  state.items.push(response('说说看。','opening'));
  const c=await page.context().browser().newContext({viewport:{width:390,height:844},deviceScaleFactor:1,
    isMobile:true,hasTouch:true,serviceWorkers:'block'});
  await c.grantPermissions([],{origin:base});
  await c.addInitScript(()=>{
    if(location.hostname!=='127.0.0.1')return;
    const t=window.speech12={players:0,times:[],tracks:[],asked:0,mouth:[],probes:[],labels:[]};
    const get=id=>document.getElementById(id);
    const mark=name=>t.times.push([name,Math.round(performance.now())]);
    document.addEventListener('click',event=>{
      if(event.target.closest('#end-speech'))mark('stop');
      if(event.target.closest('.read-reply'))mark('read');
    },true);
    document.addEventListener('DOMContentLoaded',()=>{
      const art=get('window-art');
      new MutationObserver(()=>t.mouth.push([art.dataset.speaking,t.audio?.currentTime||0]))
        .observe(art,{attributes:true,attributeFilter:['data-speaking']});
      const progress=get('speech-progress');
      new MutationObserver(()=>t.labels.push(progress.textContent)).observe(progress,{childList:true});
    });
    const Native=window.Audio;
    window.Audio=function(){
      const audio=t.audio=new Native();
      t.players++;
      t.graph ||= new AudioContext();
      t.sink ||= t.graph.createMediaStreamDestination();
      t.graph.createMediaElementSource(audio).connect(t.sink);
      for(const name of ['playing','loadeddata','ended'])audio.addEventListener(name,()=>{
        mark(name);
        if(name==='playing')t.probes.push([audio.volume,audio.preservesPitch,audio.playbackRate]);
      });
      const pause=audio.pause.bind(audio);
      audio.pause=()=>{const active=!audio.paused;pause();if(active && audio.paused)mark('paused');};
      return audio;
    };
    Object.defineProperty(navigator.mediaDevices,'getUserMedia',{value:async()=>{
      t.asked++;
      t.input ||= new AudioContext();
      await t.input.resume();
      t.mic=t.input.createMediaStreamDestination();t.tracks.push(...t.mic.stream.getTracks());
      return t.mic.stream;
    }});
    t.speak=()=>{
      const probe=t.input.createOscillator(),gain=t.input.createGain();
      gain.gain.value=.25;probe.connect(gain).connect(t.mic);probe.start();probe.stop(t.input.currentTime+.3);
    };
  });
  const p=await c.newPage();
  p.setDefaultTimeout(7400);
  p.on('pageerror',error=>errors.push(error.message));
  p.on('console',m=>{if(m.type()==='error' && !m.text().includes('Failed to load resource'))errors.push(m.text());});
  let cue={text:'嗯。',uncertain:true},parts=2,fail=false,delayedVoice,delayedReply,missing=false;
  await c.route('**/*',async route=>{
    const req=route.request(),url=req.url();
    if(!url.startsWith(base+'/')){errors.push('external');return route.abort();}
    if(missing && url.endsWith('xiyin-window-8471cd39.webp'))return route.abort();
    if(!url.startsWith(base+'/api/web/'))return route.continue();
    const name=url.slice(base.length+9);
    const headers=req.headers();
    const value=req.method()==='POST' && name!=='listen'?req.postDataJSON():null;
    if(name!=='state')calls.push({name,value,warm:headers['x-voice-prepare'],view:headers['x-conversation']});
    const ok=json=>route.fulfill({json}).catch(()=>{});
    if(name==='state')return ok(state);
    // The last stop can arrive *after* the server has changed accounts. It
    // must carry the original token and view, never the new guest's identity.
    if(name==='voice' && value?.stop){
      const source=calls.find(call=>call.name==='voice' && call.value?.playback===value.stop);
      if(!source || source.view!==headers['x-conversation'])errors.push('stop scope');
      return ok({});
    }
    if(headers['x-conversation']!==state.conversation)errors.push('conversation '+name);
    if(name==='room')return ok(room);
    if(name==='turns'){
      if(delayedReply){const old=delayedReply;delayedReply=null;await old;}
      if(value.text==='然后呢？')state.historyRevision='changed-with-this-answer';
      if(value.text==='以后别叫我小满了。')state.historyRevision='address-withdrawn';
      state.items.push(response(value.text,value.requestId));return ok({});
    }
    if(name==='mic-ready')return ok({});
    if(name==='listen')return ok(cue);
    if(name==='voice'){
      if(fail)return route.fulfill({status:422,json:{error:'无法核对'}}).catch(()=>{});
      if(delayedVoice && value.part===delayedVoice.part){
        const old=delayedVoice;delayedVoice=null;await old.promise;
      }
      return route.fulfill({path:'part'+(value.part||0)+'.wav',contentType:'audio/wav',
        headers:{'X-Voice-More':value.part===0 && parts===2?'1':'0','X-Voice-Pause-Ms':'355'}}).catch(()=>{});
    }
    errors.push(name);return route.abort();
  });
  const posts=name=>calls.filter(c=>c.name===name);
  const voices=()=>posts('voice').filter(c=>!c.value.stop);
  const stops=()=>posts('voice').filter(c=>c.value.stop);
  const el=selector=>p.locator(selector).first();
  const tap=selector=>el(selector).tap(),see=selector=>el(selector).waitFor();
  const wait=fn=>p.waitForFunction(fn);
  const end=()=>wait(()=>document.getElementById('speech-dock').hidden &&
    document.getElementById('window-art').dataset.speaking==='false');
  const read=()=>p.locator('.read-reply').last().tap();
  const speak=()=>p.evaluate(()=>speech12.speak());
  const live=()=>see('#mic-dock[data-live=true]');
  const mouth=()=>see('#window-art[data-speaking=true]');
  const stop=async()=>{await tap('#end-speech');await end();};
  const settings=()=>tap('#open-presence');
  const close=()=>p.getByRole('button',{name:'关闭声音与表情设置',exact:true}).tap();
  const send=async text=>{await el('#message').fill(text);await tap('#send');};
  const refresh=()=>p.evaluate(()=>refresh());
  const silent=()=>p.evaluate(()=>speech12.audio.paused && !speech12.audio.getAttribute('src') &&
    document.getElementById('window-art').dataset.speaking==='false');
  const until=async fn=>{
    const start=Date.now();while(!fn() && Date.now()-start<6100)await p.waitForTimeout(50);
    if(!fn())throw Error('no request');
  };
  const block=part=>{
    let release;
    delayedVoice={part,promise:new Promise(ok=>{release=ok;})};
    return release;
  };
  const metrics={};
  try{
    await p.goto(base);await tap('#open-room');await see('#window-art[data-active=true]');
    await settings();
    const choice=el('#voice-choice');
    check(await choice.inputValue()==='xiyin-zh' && !await el('#auto-speak').isChecked() &&
      (await choice.innerText()).includes('轻汀') && !posts('voice').length,'default and opt-in selection');
    await choice.selectOption('xiyin-zh-r9');
    await p.screenshot({path:'voice-choice.png'});
    await close();await read();await mouth();await end();
    const events=await p.evaluate(()=>({times:speech12.times,players:speech12.players,
      mouth:speech12.mouth,probes:speech12.probes,asked:speech12.asked}));
    const times=name=>events.times.filter(row=>row[0]===name).map(row=>row[1]);
    metrics.gapMs=times('playing')[1]-times('ended')[0];
    metrics.preparedMs=times('loadeddata')[1]-times('ended')[0];
    check(metrics.gapMs>=335 && metrics.gapMs<710 && metrics.preparedMs>=0 && metrics.preparedMs<metrics.gapMs &&
      events.players===1,'a single player decodes the second part during the server gap');
    check(events.probes.length===2 && events.probes.every(([gain,pitch,rate])=>Math.abs(gain-.84)<.001 && pitch && rate===1) &&
      events.asked===0,'one gain adjustment, no pitch reset or microphone');
    check(await p.evaluate(()=>speech12.labels.filter(line=>line.includes('准备声音')).length===1),
      'ordinary breaths do not reannounce preparation to screen readers');
    check(events.mouth.find(([v])=>v==='true')?.[1]>=.11 && events.mouth.at(-1)[0]==='false',
      'mouth follows the live playhead after the known attack');
    check(voices().map(v=>v.value.part).join()==='0,1' && voices().every(v=>v.value.voice==='r9' &&
      !v.value.text && v.value.playback===voices()[0].value.playback) && !stops().length,
      'one private token for both parts, no arbitrary speech or stop on natural completion');
    let release=block(0);
    const played=await p.evaluate(()=>speech12.probes.length);
    await read();await until(()=>!delayedVoice);await stop();release();await p.waitForTimeout(320);
    check(await silent() && await p.evaluate(n=>speech12.probes.length===n,played),'stopped before the first byte, late result cannot play');
    release=block(1);await read();await mouth();await until(()=>!delayedVoice);
    const handle=voices().at(-1).value.playback;
    await stop();await until(()=>stops().at(-1)?.value.stop===handle);
    const timesStop=await p.evaluate(()=>speech12.times.slice(-2));
    metrics.stopToPausedMs=timesStop[1][1]-timesStop[0][1];
    check(timesStop.map(r=>r[0]).join()==='stop,paused' && await silent(),'audible segment stops synchronously and releases the clip');
    await read();await mouth();release();await p.waitForTimeout(190);
    check(await p.evaluate(()=>!speech12.audio.paused) && voices().at(-1).value.playback!==handle,
      'old prefetch cannot replace replay of the same id');
    await wait(()=>speech12.times.at(-1)[0]==='loadeddata' && speech12.audio.paused);
    const inGap=await p.evaluate(()=>speech12.probes.length);
    await stop();await p.waitForTimeout(590);
    check(await silent() && await p.evaluate(n=>speech12.probes.length===n,inGap),'stopping in a breath leaves the next decoded part silent');
    release=block(1);await read();await mouth();await until(()=>!delayedVoice);
    await wait(()=>document.getElementById('speech-progress').textContent.includes('准备声音'));
    await stop();release();await p.waitForTimeout(260);
    check(await silent() && !await el('#speech-progress').textContent(),'a long wait is announced and can be cancelled');
    await read();await mouth();
    state.items[0].reply='更正后的内容。';await refresh();await end();
    check(await silent() && !await p.locator('.playback-result:not([hidden])').count(),
      'same id with corrected content loses the prior rendition and progress');
    fail=true;await read();await see('#notice:not(:empty)');await end();fail=false;
    check((await el('#notice').innerText()).includes('没读准') && await el('#message').isVisible(),
      'unconfirmed pronunciation leaves a working composer');
    await settings();await el('#auto-speak').check();await close();
    let resolveReply;
    delayedReply=new Promise(ok=>{resolveReply=ok;});
    await send('请慢一点。');await until(()=>!delayedReply);
    const oldReads=voices().length;
    await settings();await tap('#speech-enabled');await tap('#speech-enabled');await el('#auto-speak').check();await close();
    resolveReply();await p.waitForTimeout(1450);
    check(voices().length===oldReads && posts('turns').at(-1).warm==='r9',
      'muting an unanswered turn prevents it from starting after opt-in returns');
    await send('然后呢？');await mouth();
    check(voices().at(-1).value.voice==='r9' && voices().at(-1).value.id===posts('turns').at(-1).value.requestId,
      'a genuinely new reply remains eligible when delivered alongside a revision');
    await stop();
    await tap('#open-mic');check(await p.evaluate(()=>!speech12.asked),'mic only opens after consent');
    await tap('#mic-turn-opt');await live();
    check(posts('mic-ready').at(-1)?.warm==='r9','explicit microphone consent prepares the chosen voice');
    await read();await mouth();await speak();await see('#mic-resume');
    await until(()=>posts('listen').length===1);await live();await p.waitForTimeout(400);
    check(await p.evaluate(()=>speech12.audio.paused) && await el('#mic-resume').isVisible() &&
      await el('#window-art').getAttribute('data-speaking')==='false','uncertain assent waits in silence');
    await tap('#mic-resume');await mouth();
    cue={text:'等一下，我说的是我室友。',uncertain:false};
    await speak();await see('#mic-review:not([hidden])');await end();
    check(await silent() && await el('#mic-text').inputValue()===cue.text && posts('turns').length===2,
      'spoken correction stops old sound, goes to review, and is never auto-sent');
    await tap('#mic-end');
    check(await p.evaluate(()=>speech12.tracks.every(track=>track.readyState==='ended')),'closing releases every generated input track');
    await read();await mouth();
    await tap('#more');await tap('#open-companion');await end();
    check(await silent(),'quiet companion cancels playback');
    await tap('#room-leave');await read();await mouth();
    state.voiceNinth=false;await refresh();await end();
    check(await choice.inputValue()==='xiyin-zh' && !await el('#auto-speak').isChecked() && await silent(),
      'service withdrawal stops without substituting another voice');
    state.voiceNinth=true;await refresh();
    check(await choice.inputValue()==='xiyin-zh-r9','the saved candidate returns without autoplay');
    release=block(1);await read();await mouth();await until(()=>!delayedVoice);
    const prior=voices().at(-1).value.playback;
    const spoken=await p.evaluate(()=>speech12.probes.length);
    // A silent withdrawal can leave every row and the current role unchanged.
    // Exercise the ordinary foreground poll, not a direct call to stopReading.
    state.historyRevision='source-withdrawn';await end();
    await until(()=>stops().some(call=>call.value.stop===prior));release();await p.waitForTimeout(350);
    check(await silent() && await p.evaluate(n=>speech12.probes.length===n,spoken) &&
      !await p.locator('.playback-result:not([hidden])').count(),
      'a revision alone cancels the player, progress and late prefetch via the normal poll');
    await read();await mouth();
    await wait(()=>speech12.times.at(-1)[0]==='loadeddata' && speech12.audio.paused);
    state.historyRevision='source-withdrawn-again';await refresh();await end();
    await p.waitForTimeout(470);
    check(await silent() && await p.evaluate(n=>speech12.probes.length===n+1,spoken),
      'the same text cannot restart a decoded segment after withdrawal during a pause');
    const other=await c.newPage();await other.goto(base);
    await read();await mouth();
    const playing=voices().at(-1).value.playback;
    await other.locator('#message').fill('以后别叫我小满了。');await other.locator('#send').tap();
    await end();await until(()=>stops().some(call=>call.value.stop===playing));
    check(await silent() && await el('#message').isVisible() && !await p.locator('.playback-result:not([hidden])').count(),
      'a real second-tab turn revoking an address invalidates an unchanged old reply on this page');
    await other.locator('#open-presence').tap();
    await read();await mouth();await other.locator('#speech-enabled').tap();await end();
    check(await silent() && !await el('.read-reply').isVisible(),'mute in a second tab stops the current player');
    await other.close();await p.reload();await settings();
    check(!await el('#speech-enabled').isChecked(),'device mute survives a reload');
    await tap('#speech-enabled');await close();await tap('#open-room');await read();await mouth();
    await c.setOffline(true);await end();await c.setOffline(false);await see('#open-room');
    await p.waitForTimeout(940);
    check(await silent(),'offline and reconnect do not resume an old voice');
    missing=true;await p.reload();await tap('#open-room');await see('#room[data-painted=false]');await read();
    await see('#speech-dock[data-playing=true]');await stop();
    check(await silent(),'speaker can be stopped when the portrait fails');
    await read();await see('#speech-dock[data-playing=true]');
    state.role='游客';state.conversation='new-view';state.items=[];
    await refresh();await end();
    check(await silent() && !await el('#room').isVisible() && !await p.locator('.read-reply').count(),
      'switching roles drops the private queue and all old controls');
    await until(()=>stops().at(-1)?.value.stop===voices().at(-1).value.playback);
    check(stops().at(-1).view==='synthetic-playback','the final stop is scoped to the original conversation');
    if(errors.length)throw Error(errors[0]);
    return {status:'PASS',checks,metrics,stops:stops().length};
  }catch(e){
    await p.screenshot({path:'failed.png'}).catch(()=>{});
    const trace=await p.evaluate(()=>speech12.times.slice(-7)).catch(()=>[]);
    throw Error(JSON.stringify({message:e.message.slice(0,460),last:checks.at(-1),trace,metrics,errors:errors.slice(0,3)}));
  }finally{await c.close();}
};
inBrowser(browser,'twelfth-playback').catch(e=>{console.error(e.stdout||e.message);process.exitCode=1;});
