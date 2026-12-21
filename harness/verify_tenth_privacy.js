// node harness/verify_tenth_privacy.js
// Two pages in a single disposable browser context. Cookie, records and WAV
// are synthetic or public. No connection outside the ephemeral loopback site.
'use strict';
const {inBrowser} = require('./verify_eighth_browser');

const browser = async page => {
  const base = '__ORIGIN__';
  const checks = [], errors = [];
  const test = (ok, detail) => { if (!ok) throw Error(detail); checks.push(detail); };
  async function exercise(fallback) {
    const c = await page.context().browser().newContext({
      viewport:{width:390,height:844}, serviceWorkers:'block', deviceScaleFactor:1,
    });
    await c.grantPermissions([],{origin:base});
    await c.addInitScript(fallback => {
      window.pulses = [];
      if (fallback) {
        Object.defineProperty(window,'BroadcastChannel',{value:undefined});
        window.addEventListener('storage',e=>{
          if (e.key==='xiyin-session-change' && e.newValue) window.pulses.push(e.newValue);
        });
      } else {
        const send = BroadcastChannel.prototype.postMessage;
        BroadcastChannel.prototype.postMessage = function(data) {
          window.pulses.push(data);
          return send.call(this,data);
        };
      }
      // The media element runs on its own clock but cannot play to a speaker.
      const Native = window.Audio;
      window.Audio = function() {
        const audio = window.lastAudio = new Native();
        const ctx = window.silentOutput = new AudioContext();
        ctx.createMediaElementSource(audio).connect(ctx.createMediaStreamDestination());
        return audio;
      };
    },fallback);
    const a = await c.newPage(), b = await c.newPage();
    for (const p of [a,b]) {
      p.setDefaultTimeout(4700);
      p.on('pageerror',e=>errors.push(e.message));
      p.on('console',m=>{if(m.type()==='error' && !m.text().includes('Failed to load resource')) errors.push(m.text());});
    }
    const person = async name => c.addCookies([{name:'test-view',value:name,url:base,httpOnly:true}]);
    const state = id => {
      const owner = id==='first';
      const row = {kind:'turn',id:'t1',status:'ready',text:owner?'海风带来的私信':'访客的风筝',reply:'有一页 [p.1]。',
        citations:[{page:1,attachmentId:'paper'}]};
      return {role:owner?'搭档':'访客',conversation:id,historyRevision:'sample',
        legacyView:owner?'0123456789abcdef0123':'abcdef0123456789abcd',
        canChangePassword:owner,voiceEnabled:owner,voiceSeventh:owner,
        items:[{kind:'attachment',id:'paper',fileName:owner?'私信附件.pdf':'风筝.pdf',pageCount:1,status:'ready'},row]};
    };
    // Hold one already authenticated response until after a newer one arrived.
    let gate = null, unreachable = false, recovering = null;
    const pauseNext = (p,path) => {
      let release;
      const wait = new Promise(ok=>{release=ok;});
      gate = {p,path,wait,release,seen:false};
      return gate;
    };
    const waitSeen = async g => {
      for(let i=0;i<140 && !g.seen;i++)await a.waitForTimeout(25);
      if (!g.seen) throw Error('expected request '+g.path);
    };
    await c.route('**/*',async route=>{
      const req = route.request(), url = req.url();
      if (!url.startsWith(base+'/')) {errors.push('unexpected external request');return route.abort();}
      if (!url.startsWith(base+'/api/web/')) return route.continue();
      const path = url.slice((base+'/api/web/').length);
      const id = (await req.headerValue('cookie'))?.match(/test-view=(\w+)/)?.[1] || 'none';
      const fail = () => route.fulfill({status:401,json:{error:'请先登录。'}}).catch(()=>{});
      const ok = json => route.fulfill({json}).catch(()=>{});
      const g = gate;
      if (g && !g.seen && g.p===req.frame().page() && g.path===path) { g.seen=true;await g.wait; }
      if (recovering && path==='state' && req.frame().page()===a) await recovering;
      if (path==='state' && unreachable && req.frame().page()===a) {
        return route.fulfill({status:503,json:{error:'暂时不可用'}});
      }
      if (path==='login') {
        const user = req.postDataJSON().token;
        if(!['first','second'].includes(user))return fail();
        await person(user);return ok({});
      }
      if (path==='logout') {await person('none'); return ok({});}
      if (id==='none') return fail();
      if (path==='state') return ok(state(id));
      if (req.headers()['x-conversation']!==id) {
        errors.push('foreign view for '+path);return route.abort();
      }
      if (path==='history') return ok({before:null,messages:[{id:1,role:'user',ts:'2026-12-20',
        text:id==='first'?'合成私信的历史记录':'访客的历史记录'}]});
      if (path==='attachments/paper/pages/1')return ok({text:'私信来源，第一页'});
      if (path==='voice')return route.fulfill({path:'../../../docs/samples/xiyin-qianxia.wav',
        contentType:'audio/wav',headers:{'X-Voice-More':'0'}}).catch(()=>{});
      if (path==='partner-password') return ok({});
      errors.push('unexpected request '+path);return route.abort();
    });
    const show = (p,value) => p.evaluate(visible=>{
      Object.defineProperty(document,'hidden',{configurable:true,value:!visible});
      Object.defineProperty(document,'visibilityState',{configurable:true,value:visible?'visible':'hidden'});
      document.dispatchEvent(new Event('visibilitychange'));
    },value);
    const click = (p,sel)=>p.locator(sel).first().click();
    const see = (p,sel)=>p.locator(sel).first().waitFor();
    const visible = (p,sel)=>p.locator(sel).first().isVisible();
    const identity = (p,who)=>p.locator('#identity').filter({hasText:who}).waitFor();
    const signIn = async (p,as)=>{
      await p.locator('#token').fill(as);
      await click(p,'#enter');
    };
    const signOut = async p=>{
      await click(p,'#more');await click(p,'#logout');await see(p,'#login');
    };
    const empty = p => p.evaluate(()=>!document.querySelector('#message').value &&
      !document.querySelector('dialog[open]') && !document.body.textContent.includes('私信') &&
      !document.querySelector('#current-password').value && !document.getElementById('token').value);
    const summary = async p=>{
      await p.waitForFunction(()=>document.getElementById('login').hidden===false);
      test(await empty(p),'cross-page logout removed the previous account'+(fallback?' via storage':''));
    };
    const signals = async p=>{
      const result = await p.evaluate(()=>({list:window.pulses,store:localStorage.getItem('xiyin-session-change')}));
      test(result.list.length>0 && result.list.every(item=>item==='changed') && result.store===null,
        'fixed pulse, no user ID, content or saved message'+(fallback?' via storage':''));
    };
    try {
      await person('first');
      await Promise.all([a.goto(base),b.goto(base)]);
      await Promise.all([identity(a,'搭档'),identity(b,'搭档')]);
      await a.locator('#message').fill('给早晨留一封私信');
      if (fallback) {
        await show(a,false);await signOut(b);await summary(a);await signals(a);
        return;
      }
      await a.evaluate(()=>{
        localStorage.setItem('ella.history.0123456789abcdef0123',JSON.stringify([{role:'me',text:'从前的私信'}]));
        document.getElementById('message').setSelectionRange(1,5);
      });
      await show(a,false);
      test(!await visible(a,'#message') && !await visible(a,'#identity') &&
        !await a.evaluate(()=>document.activeElement.id==='message'),'hidden page releases editor focus and hides the timeline');
      let g = pauseNext(a,'state');
      await show(a,true);await waitSeen(g);
      await a.keyboard.press('Escape');
      test(await visible(a,'#session-check') && !await visible(a,'#message'),'Escape cannot expose the page before verification');
      g.release();await see(a,'#message');
      test(await a.evaluate(()=>{
        const e=document.getElementById('message');
        return e===document.activeElement && e.selectionStart===1 && e.selectionEnd===5 && e.value==='给早晨留一封私信';
      }),'same conversation restores the draft and its keyboard selection');
      await a.evaluate(()=>window.dispatchEvent(new PageTransitionEvent('pagehide',{persisted:true})));
      test(!await visible(a,'#message'),'navigation hides private content before the browser freezes the page');
      unreachable=true;
      await a.evaluate(()=>window.dispatchEvent(new PageTransitionEvent('pageshow',{persisted:true})));
      await see(a,'#session-check button');
      test(!await visible(a,'#timeline') && !await visible(a,'#message'),'returning from browser history requires a successful state response');
      // The periodic state check may also fire during Playwright's actionability
      // checks. Hold recovery until the user has actually clicked the retry.
      let recover;
      recovering = new Promise(resolve=>{recover=resolve;});
      await click(a,'#session-check button');
      unreachable=false;recovering=null;recover();await see(a,'#message');
      test(await a.locator('#message').inputValue()==='给早晨留一封私信','manual retry recovers the same unsent text');
      await click(a,'#timeline .citation');await see(a,'#source-text');
      await a.getByText('私信来源，第一页',{exact:true}).waitFor();
      await show(a,false);
      test(!await visible(a,'#source') && !await visible(a,'#source-text'),'source modal masked when hidden');
      await show(a,true);await see(a,'#source-text');await a.keyboard.press('Escape');
      await click(a,'#open-history');await see(a,'#history-items li');
      test((await a.locator('#legacy-items').innerText()).includes('从前的私信'),'owner alone can read the matching local archive');
      await c.setOffline(true);await see(a,'#session-check button');
      test(!await visible(a,'#history-items') && !await visible(a,'#legacy-items') &&
        !await visible(a,'#timeline'),'offline hides both histories and chat');
      await a.screenshot({path:'offline-390.png'});
      await c.setOffline(false);await see(a,'#history-items');
      test((await a.locator('#history-items').innerText()).includes('合成私信'),'reconnect restores the verified history');
      await a.keyboard.press('Escape');
      await click(a,'#more');await click(a,'#open-password');await a.locator('#current-password').fill('temporary');
      await show(a,false);await show(a,true);await see(a,'#identity');
      test(!await visible(a,'#password-dialog') && !await a.locator('#current-password').inputValue(),
        'previous password field is cleared instead of reopening');
      await click(a,'#open-history');await see(a,'#history-items li');
      g=pauseNext(a,'state');await waitSeen(g);
      await show(a,false);await signOut(b);await summary(a);await signals(b);
      await signIn(b,'second');await identity(b,'访客');
      await show(a,true);await identity(a,'访客');
      g.release();await a.waitForTimeout(145);
      test(await empty(a) && (await a.locator('#timeline').innerText()).includes('访客的风筝'),
        'delayed owner response does not replace the visitor, even after two account changes');
      await click(a,'#open-history');await see(a,'#history-items li');
      test(!await visible(a,'#legacy-history') && !(await a.locator('#history-dialog').textContent()).includes('私信') &&
        await a.evaluate(()=>localStorage.getItem('ella.history.0123456789abcdef0123').includes('从前的私信')),
        'guest cannot see a different legacy archive, which remains intact');
      await signOut(b);await summary(a);
      await c.setOffline(true);await a.waitForTimeout(120);
      test(await visible(a,'#login') && !await visible(a,'#session-check'),'offline anonymous page remains usable');
      await c.setOffline(false);
      await signIn(a,'unknown');await see(a,'#login-error:not(:empty)');
      test(await visible(a,'#login') && !await visible(a,'#session-check'),'bad credentials never lock the public page');
      g=pauseNext(a,'login');
      await signIn(a,'second');await waitSeen(g);
      await signIn(b,'first');await identity(b,'搭档');
      test(!await visible(a,'#timeline'),'pending login never adopts a competing response');
      g.release();await Promise.all([identity(a,'访客'),identity(b,'访客')]);
      test(await empty(a) && await empty(b),'both pages follow the last completed cookie change');
      await signOut(a);await summary(b);
      await signIn(b,'first');await Promise.all([identity(a,'搭档'),identity(b,'搭档')]);
      await a.locator('#message').fill('旧口令会话里的私信');
      await click(b,'#more');await click(b,'#open-password');
      await b.locator('#current-password').fill('first');
      for(const sel of ['#new-password','#repeat-password'])await b.locator(sel).fill('disposable-example-for-test');
      await click(b,'#save-password');
      await b.getByText('口令已更新。其他设备需要用新口令登录。',{exact:true}).waitFor();
      await a.waitForFunction(()=>!document.getElementById('message').value);await identity(a,'搭档');
      test(!await visible(a,'#session-check'),'credential rotation rechecks sibling views and clears a previous session draft');
      await click(a,'#open-presence');await click(a,'#voice-preview');
      await a.waitForFunction(()=>window.lastAudio && !window.lastAudio.paused);
      await signOut(b);await summary(a);
      test(await a.evaluate(()=>window.lastAudio.paused),'remote sign-out interrupts local speech');
      await signIn(b,'first');await Promise.all([identity(a,'搭档'),identity(b,'搭档')]);
      await a.locator('#message').fill('即将撤销的私信');
      g=pauseNext(a,'state');await waitSeen(g);
      await person('none');await click(a,'#open-history');await summary(a);
      g.release();await a.waitForTimeout(140);
      test(await visible(a,'#login') && await empty(a),'401 on a private endpoint invalidates stale state polls');
      test(!errors.length,'no page, CSP or unexpected requests: '+errors.join(' / '));
    } catch (error) {
      await a.screenshot({path:'failure.png'}).catch(()=>{});
      throw Error(JSON.stringify({last:checks.at(-1),message:error.message.slice(0,640),errors}));
    } finally {
      gate?.release();
      await c.close();
    }
  }
  await exercise(false);await exercise(true);
  return {status:'PASS',checks:checks.length,contexts:2,offlineScreenshot:'offline-390.png'};
};

inBrowser(browser,'tenth-privacy').catch(error=>{console.error(error.stdout||error.message);process.exitCode=1;});
