// python -B harness/verify_studio_11.py --sample
// node harness/verify_body12_fallback.js
// Reuse the generated, mutually selected first edition and its withdrawal.
// No real contacts, accounts, microphone, speakers, history or local profile.
'use strict';
const fs=require('node:fs');
const path=require('node:path');
const {inBrowser}=require('./verify_eighth_browser');
const fixtures=path.join(__dirname,'.stage1/eleventh-20261221/projects-ui');
const sample=suffix=>Object.fromEntries(['room','studio'].map(k=>[k,
  JSON.parse(fs.readFileSync(path.join(fixtures,k+suffix+'.json'),'utf8'))]));
const source={on:sample(''),off:sample('-withdrawn')};
const folder=path.resolve(__dirname,'../output/playwright/body12-fallback');
fs.mkdirSync(folder,{recursive:true});
// Non-musical 24 kHz test signal routed to an unmonitored in-memory stream.
const wav=Buffer.alloc(44+48000*5);
wav.write('RIFF');wav.writeUInt32LE(wav.length-8,4);wav.write('WAVEfmt ',8);
wav.writeUInt32LE(16,16);wav.writeUInt16LE(1,20);wav.writeUInt16LE(1,22);
wav.writeUInt32LE(24000,24);wav.writeUInt32LE(48000,28);wav.writeUInt16LE(2,32);
wav.writeUInt16LE(16,34);wav.write('data',36);wav.writeUInt32LE(wav.length-44,40);
for(let i=0;i<120000;i++)wav.writeInt16LE(Math.round(4800*Math.sin(Math.PI*i/50)),44+2*i);
fs.writeFileSync(path.join(folder,'probe.wav'),wav);

const browser=async page=>{
  const base='__ORIGIN__',source=__SOURCE__,browser=page.context().browser();
  const checks=[],errors=[],touches=[],runs=[];
  const check=(ok,name)=>{if(!ok)throw Error(name);checks.push(name);};
  const painting='/xiyin-window-8471cd39.webp';
  async function replay(mode,width,height,missing) {
    const c=await browser.newContext({viewport:{width,height},deviceScaleFactor:2,
      isMobile:true,hasTouch:true,serviceWorkers:'block'});
    const state={role:'搭档',conversation:'body12-'+mode,items:[],historyRevision:'demo',voiceEnabled:true};
    const held=source.on.room.keepsake;
    let pair=source.on,writes=0,voices=0,ownerCheck;
    const failed=new Set();
    await c.grantPermissions([],{origin:base});
    await c.addInitScript(()=>{
      if(location.hostname!=='127.0.0.1')return;
      const t=window.body12={frames:0,mic:0,plays:0,events:[],lifecycle:[]};
      const raf=window.requestAnimationFrame.bind(window);
      window.requestAnimationFrame=fn=>raf(time=>{if(fn.name==='frame')t.frames++;fn(time);});
      const battery=t.power=Object.assign(new EventTarget(),{level:.8,charging:false});
      const link=t.link=Object.assign(new EventTarget(),{saveData:false});
      Object.defineProperty(navigator,'getBattery',{value:async()=>battery});
      Object.defineProperty(navigator,'connection',{value:link});
      if(navigator.mediaDevices)Object.defineProperty(navigator.mediaDevices,'getUserMedia',
        {value:async()=>{t.mic++;throw Error('disabled');}});
      const Native=window.Audio;
      window.Audio=function(){
        const player=t.player=new Native();
        t.graph ||= new AudioContext();
        t.stream ||= t.graph.createMediaStreamDestination();
        t.graph.createMediaElementSource(player).connect(t.stream);
        player.addEventListener('playing',()=>t.plays++);
        return player;
      };
      // Capture the change after the application's synchronous cleanup.
      document.addEventListener('DOMContentLoaded',()=>{
        for(const key of ['freeze','resume'])document.addEventListener(key,()=>{
          t.lifecycle.push({key,hidden:document.hidden,frames:t.frames});
        });
        document.addEventListener('visibilitychange',()=>{
          const art=document.getElementById('window-art');
          t.events.push({hidden:document.hidden,frames:t.frames,book:art.dataset.book,
            active:art.dataset.active,hasLabel:!!document.getElementById('room-bookmark').title,
            playing:!!t.player && !t.player.paused});
        });
      });
    });
    await c.route('**/*',async route=>{
      const req=route.request(),url=req.url();
      if(!url.startsWith(base+'/')){errors.push('external request');return route.abort();}
      const key=url.slice(base.length);
      if(missing.includes(key)){failed.add(key);return route.abort();}
      if(!key.startsWith('/api/web/') && req.method()==='GET')return route.continue();
      const post=req.method()==='POST',value=post?req.postDataJSON():null;
      const ok=json=>route.fulfill({json}).catch(()=>{});
      if(key==='/api/web/state' && !post){
        if(ownerCheck)await ownerCheck;
        return ok({...state,studioRevision:pair.room.revision});
      }
      if(req.headers()['x-conversation']!==state.conversation)errors.push('wrong view');
      if(key==='/api/web/room' && !post)return ok(pair.room);
      if(key==='/api/web/books' && !post)return ok({books:[]});
      if(key==='/api/web/studio'){
        if(req.headers()['x-studio-format']!=='pages-v1')errors.push('studio format');
        if(post){
          if(value.action!=='keepsake' || value.allow!==false || value.id!==held.id ||
              value.number!==held.number || value.version!==pair.studio.version ||
              Object.keys(value).sort().join()!=='action,allow,id,number,version' || pair!==source.on){
            errors.push('unexpected studio change');return route.abort();
          }
          writes++;
          pair=source.off;
        }
        return ok(pair.studio);
      }
      if(key==='/api/web/turns' && post){
        state.items.push({id:value.requestId,kind:'turn',status:'ready',text:value.text,
          reply:'我在呀。',citations:[],presence:{expression:'curious',gesture:'tilt',rate:1,pitch:1}});
        return ok({});
      }
      if(key==='/api/web/voice' && post){
        if(value.stop)return ok({});
        if(value.id!==state.items.at(-1)?.id || value.part!==0)errors.push('voice scope');
        voices++;
        return route.fulfill({path:'probe.wav',contentType:'audio/wav',headers:{'X-Voice-More':'0'}}).catch(()=>{});
      }
      errors.push('unexpected '+key);return route.abort();
    });
    const p=await c.newPage(),client=await c.newCDPSession(p);
    p.setDefaultTimeout(6500);
    p.on('pageerror',e=>errors.push(e.message));
    const el=key=>p.locator(key).last();
    const see=key=>el(key).waitFor();
    const tap=key=>el(key).tap();
    const idle=()=>see('#studio:not([hidden]):not([aria-busy])');
    const active=()=>see('#window-art[data-active=true]');
    const scale=factor=>client.send('Emulation.setPageScaleFactor',{pageScaleFactor:factor});
    const touch=async(key,zoom=1)=>{
      const target=el(key);
      await target.waitFor();
      await scale(zoom);
      await target.evaluate(node=>node.scrollIntoView({block:'center',inline:'center',behavior:'instant'}));
      const hit=await target.evaluate(async node=>{
        await new Promise(done=>requestAnimationFrame(()=>requestAnimationFrame(done)));
        const v=visualViewport,r=node.getBoundingClientRect(),x=r.x+r.width/2,y=r.y+r.height/2;
        const u=x-v.offsetLeft,w=y-v.offsetTop;
        body12.touch=null;
        document.addEventListener('touchstart',e=>{
          body12.touch={trusted:e.isTrusted,actual:e.target.id||e.target.tagName,
            x:e.touches[0].clientX,y:e.touches[0].clientY,expected:node.contains(e.target)};
        },{capture:true,once:true});
        return {scale:v.scale,width:v.width,height:v.height,visible:u>=0 && u<v.width && w>=0 && w<v.height,
          hit:node.contains(document.elementFromPoint(x,y)),center:[Math.round(u),Math.round(w)]};
      });
      if(!hit.visible || !hit.hit || hit.scale!==zoom)throw Error('unreachable '+key+' '+JSON.stringify(hit));
      // Locator.tap uses layout coordinates at this zoom. Use CSS pixels
      // relative to the visible window and check the actual event target.
      await p.touchscreen.tap(...hit.center);
      const event=await p.evaluate(()=>body12.touch);
      if(!event?.trusted || !event.expected)throw Error('tap '+key+' '+JSON.stringify({hit,event}));
      touches.push({mode,key,...hit,event});
      if(zoom!==1)await scale(1);
    };
    const point=async()=>{
      await p.evaluate(()=>XiyinRoom.silent());
      await see('#room[data-look=read]');
      await p.waitForTimeout(1750);
      await p.evaluate(()=>{XiyinRoom.thinking();XiyinRoom.respond({expression:'tender',gesture:'nod'},true);});
      await see('#window-art[data-book=tilting]');
    };
    const quiet=async name=>{
      await p.waitForFunction(()=>document.getElementById('window-art').dataset.book==='still');
      const before=await p.evaluate(()=>body12.frames);
      await p.waitForTimeout(350);
      check(await p.evaluate(n=>body12.frames===n &&
        document.getElementById('window-art').dataset.speaking==='false' &&
        !document.getElementById('room').getAnimations({subtree:true}).length &&
        ['rest-book','page-finger','page-rig','left-brace'].every(id=>
          document.getElementById(id).getAttribute('opacity')==='0'),before),name);
    };
    const power=level=>p.evaluate(value=>{
      body12.power.level=value;body12.power.dispatchEvent(new Event('levelchange'));
    },level);
    const data=on=>p.evaluate(value=>{
      body12.link.saveData=value;body12.link.dispatchEvent(new Event('change'));
    },on);
    try{
      await p.goto(base);await tap('#open-room');
      // Below 840 x 541 the chat deliberately gives the full height to text.
      const roomState=mode==='modules'?'attached':'visible';
      await el('#room[data-look=read]').waitFor({state:roomState});
      if(mode==='live'){
        await active();await point();await power(.2);
        await quiet('20% unplugged interrupts a moving book');
        await p.emulateMedia({reducedMotion:'reduce'});await data(true);await power(.21);
        await quiet('leaving low power still respects both other preferences');
        await p.emulateMedia({reducedMotion:'no-preference'});
        await quiet('data saving alone keeps the room static');
        await data(false);await active();
        await point();
        // Headless tabs may remain "visible" even when a different tab
        // is in front. Record that distinction. As in the original study,
        // supply the missing signal separately from the actual freeze.
        const other=await c.newPage();
        await other.bringToFront();
        const simulated=await p.evaluate(()=>!document.hidden);
        const visibility=hide=>p.evaluate(hidden=>{
          if(hidden)Object.defineProperty(document,'hidden',{value:true,configurable:true});
          else delete document.hidden;
          document.dispatchEvent(new Event('visibilitychange'));
        },hide);
        if(simulated)await visibility(true);
        await client.send('Page.setWebLifecycleState',{state:'frozen'});
        await p.waitForTimeout(1250);
        await client.send('Page.setWebLifecycleState',{state:'active'});
        await other.close();
        await p.bringToFront();
        if(simulated)await visibility(false);
        await active();
        const {events,lifecycle}=await p.evaluate(()=>({events:body12.events,lifecycle:body12.lifecycle}));
        const h=events.findIndex(e=>e.hidden),a=events[h],b=events[h+1];
        check(a && b && !b.hidden && a.book==='still' && a.active==='false' &&
          !a.hasLabel && !a.playing && b.frames===a.frames,'lifecycle freeze clears the mark and stops all portrait callbacks');
        await see('#window-art[data-book=upright]');
        check(await el('#room-bookmark').getAttribute('title').then(v=>v.includes(pair.room.bookmark.hint)) &&
          !writes && !voices && !state.items.length,'resumed at the same bookmark with no writes');
        runs.push({mode,width,height,simulatedVisibility:simulated,events,lifecycle,writes,voices});
        return;
      }
      await el('#room[data-painted=false]').waitFor({state:roomState});
      if(mode==='modules')check(await el('#room').isHidden() &&
        await p.evaluate(()=>!window.XiyinWindowMotion && !window.XiyinDesk),
        'small landscape reserves the space for chat even without scene modules');
      check(missing.every(key=>failed.has(key)),mode+' requested missing assets');
      await touch('#message',2);
      await el('#message').fill('你还在吗？');await touch('#send',2);
      await see('.read-reply');
      check(state.items.length===1 && state.items[0].text==='你还在吗？' &&
        await p.getByText('我在呀。',{exact:true}).last().isVisible(),mode+' text sent and reply visible');
      await tap('.read-reply');await see('#speech-dock[data-playing=true]');
      await p.waitForFunction(()=>body12.player?.currentTime>.07);
      await touch('#end-speech',2);
      check(await p.evaluate(()=>body12.player.paused && !body12.player.getAttribute('src') &&
        document.getElementById('speech-dock').hidden && body12.plays===1 && !body12.mic),
        mode+' stopped the live player and released the source');
      if(mode==='portrait'){
        await touch('#room-visit');await tap('#place-frame');await tap('.desk-frame');await idle();
        await see('.frame-control');
        check(await el('.frame-control').innerText()==='从纪念角收起',mode+' current edition selected');
      }else{
        await touch('#open-books');await tap('#private-studio');await idle();
        await tap('details:has(.unframe)>summary');
        check((await el('.unframe').innerText()).includes(held.title) && !await el('#room-visit').isVisible(),
          mode+' independent text path to the selected work');
      }
      await p.setViewportSize({width:height,height:width});
      await p.waitForTimeout(350);
      check(writes===0,mode+' opening, playing and rotating do not advance the studio');
      await touch(mode==='portrait'?'.frame-control':'.unframe',2);await idle();
      check(writes===1 && pair===source.off && !await p.locator('.unframe').count() &&
        !await p.getByText('从纪念角收起',{exact:true}).count(),mode+' exactly one scoped withdrawal');
      await p.getByRole('button',{name:'关闭书架',exact:true}).tap();
      if(mode==='portrait')await see('.blank-frame');
      await c.setOffline(true);await see('#session-check');
      check(await p.evaluate(()=>!navigator.onLine && !document.getElementById('room-bookmark').title &&
        !document.querySelector('.desk-frame,.frame-control,.unframe')),mode+' offline hides all old references');
      let release;
      ownerCheck=new Promise(done=>{release=done;});
      await c.setOffline(false);await p.waitForTimeout(300);
      check(await el('#session-check').isVisible() && !await p.locator('.desk-frame,.unframe').count(),
        mode+' reconnect waits for fresh authorization');
      ownerCheck=null;release();
      await el('#session-check').waitFor({state:'hidden'});
      if(mode==='portrait'){await see('.blank-frame');await touch('#desk-back');}
      await touch('#open-books');await tap('#private-studio');await idle();
      check(!await p.locator('.unframe,.desk-frame').count() && writes===1 && voices===1 &&
        await p.evaluate(()=>body12.player.paused && body12.plays===1 && !body12.mic),
        mode+' no automatic replay or restoration after reconnect');
      runs.push({mode,width,height,missing:[...failed],writes,voices});
    }catch(e){
      const events=await p.evaluate(()=>body12.events).catch(()=>[]);
      throw Error(JSON.stringify({mode,reason:e.message.slice(0,530),events,errors,last:checks.at(-1),touch:touches.at(-1)}));
    }finally{await c.close();}
  }
  await replay('live',390,844,[]);
  await replay('portrait',320,568,[painting]);
  await replay('modules',568,320,[painting,'/desk.js','/desk.css','/window-motion.js','/isla-0659c342.webp']);
  if(errors.length)throw Error(errors.join(';'));
  return {status:'PASS',edge:browser.version(),checks,runs,touches};
};
const driver=browser.toString().replace('__SOURCE__',()=>JSON.stringify(source));
inBrowser(driver,'body12-fallback').catch(e=>{console.error(e.stdout || e.message);process.exitCode=1;});
