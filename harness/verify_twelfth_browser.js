// node harness/verify_twelfth_browser.js
// Isolated, synthetic conversations. Keep the actual generated studio projections
// intact for screenshots. Only the simulated POSTs and fault cases mutate copies.
'use strict';
const {inBrowser} = require('./verify_eighth_browser');
const path = require('node:path');
const fs = require('node:fs');

const browser = async page => {
  const base='__ORIGIN__', source=__SAMPLES__;
  const structuredClone=value=>JSON.parse(JSON.stringify(value));
  const checks=[], errors=[], calls=[], screens=[];
  const check=(ok,note)=>{if(!ok)throw Error(note);checks.push(note);};
  const state={role:'搭档',conversation:'twelfth-private-sample',items:[],historyRevision:'first'};
  let pair=structuredClone(source.main), reply='嗯？', broken=false, delayed=null;
  const reading=()=>Object.assign(pair.room.desk,{activity:'read',label:'看书',object:'ticket',season:'spring'});
  reading();
  let stamp=0;
  function change(value) {
    const item=pair.studio.items.find(book=>book.id===value.id);
    if(!item || value.version!==pair.studio.version || typeof value.allow!=='boolean' ||
        Object.keys(value).sort().join()!=='action,allow,id,version')throw Error('invalid consent');
    if(value.action==='reading_browse'){
      if(!item.reading.canBrowse)throw Error('permission');
      item.reading.browse=value.allow;
      if(!value.allow)item.reading.visits=[];
      item.reading.canBrowse=item.reading.enabled || value.allow;
    }else if(value.action==='reading_toggle'){
      item.reading.enabled=value.allow;
      item.reading.canMark=value.allow;
      item.reading.canBrowse=item.reading.browse || value.allow;
      item.reading.visits=[];
    }else throw Error('unexpected write '+value.action);
    pair.studio.version=pair.room.version='new-'+(++stamp);
    pair.studio.revision=pair.room.revision='revision-'+stamp;
  }
  const c=await page.context().browser().newContext({viewport:{width:1366,height:850},
    deviceScaleFactor:1,isMobile:true,hasTouch:true,serviceWorkers:'block'});
  await c.grantPermissions([],{origin:base});
  await c.addInitScript(()=>{
    if(location.hostname!=='127.0.0.1')return;
    const test=window.scene12={moves:[],frames:0,overlaps:0,mic:0,contact:{samples:0,misses:0,below:0}};
    const raf=requestAnimationFrame.bind(window);
    window.requestAnimationFrame=fn=>raf(t=>{if(fn.name==='frame')test.frames++;fn(t);});
    const battery=test.battery=Object.assign(new EventTarget(),{charging:false,level:.76});
    Object.defineProperty(navigator,'getBattery',{value:async()=>battery});
    if(navigator.mediaDevices)Object.defineProperty(navigator.mediaDevices,'getUserMedia',{value:async()=>{test.mic++;throw Error('disabled');}});
    const connection=test.link=Object.assign(new EventTarget(),{saveData:false});
    Object.defineProperty(navigator,'connection',{value:connection});
    const get=id=>document.getElementById(id);
    document.addEventListener('click',e=>{
      if(!e.target.closest('#send'))return;
      test.sight=get('pupils').getAttribute('transform');
      test.moves=[];
    },true);
    document.addEventListener('DOMContentLoaded',()=>{
      new MutationObserver(events=>{
        for(const {target} of events){
          if(!['pupils','head-rig','page-edge','finger-outline','slot-front','board-light','book-heel'].includes(target.id))continue;
          test.moves.push([target.id,Math.round(performance.now()),get('room').dataset.look]);
        }
        if(+get('page-rig').getAttribute('opacity')>.03 && +get('page-finger').getAttribute('opacity')>.03)test.overlaps++;
        // Sample the actual SVG geometry during both directions of travel.
        // Bound overlap is a regression guard, not an anatomy score.
        if(events.some(({target})=>target.id==='board-light') && +get('rest-book').getAttribute('opacity')>.9 &&
            +get('slot-front').getAttribute('opacity')>.99){
          const a=get('finger-tip').getBBox(),b=get('slot-front').getBBox(),heel=get('book-piping').getBBox();
          test.contact.samples++;
          if(a.x+a.width<b.x || a.x>b.x+b.width || a.y>b.y+b.height || a.y+a.height<b.y)test.contact.misses++;
          if(heel.y+heel.height>1158.01)test.contact.below++;
        }
      }).observe(get('window-art'),{attributes:true,subtree:true,attributeFilter:['d','transform','opacity']});
    });
  });
  await c.route('**/*',async route=>{
    const req=route.request(), url=req.url();
    if(!url.startsWith(base+'/')){errors.push('network');return route.abort();}
    if(broken && url.endsWith('xiyin-window-8471cd39.webp'))return route.abort();
    if(!url.startsWith(base+'/api/web/'))return route.continue();
    const name=url.slice(base.length+9);
    const value=req.method()==='POST'?req.postDataJSON():null;
    calls.push({name,value});
    const ok=json=>route.fulfill({json}).catch(()=>{});
    if(name==='state')return ok({...state,studioRevision:pair.room.revision});
    if(req.headers()['x-conversation']!==state.conversation)errors.push('conversation '+name);
    if(name==='room' && !value)return ok(pair.room);
    if(name==='turns' && value){
      await p.waitForTimeout(405);
      state.items.push({kind:'turn',id:value.requestId,status:'ready',text:value.text,reply,
        presence:{expression:'curious',gesture:'tilt',pauseMs:170,pitch:1,rate:1},citations:[]});
      return ok({});
    }
    if(name==='books')return ok({books:[]});
    if(name==='studio'){
      if(req.headers()['x-studio-format']!=='pages-v1')errors.push('format');
      if(value){
        try{change(value);}catch(e){errors.push(e.message);return route.fulfill({status:409,json:{error:'过期'}});}
      }else if(delayed){
        const old=structuredClone(pair.studio),wait=delayed;
        delayed=null;
        await wait;
        return ok(old);
      }
      return ok(pair.studio);
    }
    errors.push('unexpected '+name);return route.abort();
  });
  c.on('page',p=>{
    p.on('pageerror',e=>errors.push(e.message));
    p.on('console',m=>{if(m.type()==='error' && !m.text().includes('Failed to load resource'))errors.push(m.text());});
  });
  const p=await c.newPage();
  p.setDefaultTimeout(8300);
  const el=q=>p.locator(q).first(),tap=q=>el(q).tap(),see=q=>el(q).waitFor();
  const at=phase=>see('#window-art[data-book='+phase+']');
  const done=()=>p.getByRole('button',{name:'关闭书架',exact:true}).tap();
  const idle=()=>see('#studio:not([aria-busy]):not([hidden])');
  const writes=()=>calls.filter(r=>r.name==='studio' && r.value);
  const set=(width,height)=>p.setViewportSize({width,height});
  const refresh=()=>p.evaluate(()=>XiyinRoom.refresh(true));
  const snap=async (name,room=false)=>{
    await p.waitForTimeout(130);
    await (room?el('#room'):p).screenshot({path:name+'.png'});
    screens.push(name);
  };
  const fits=()=>p.evaluate(()=>{
    const d=document.documentElement;
    if(d.scrollWidth>innerWidth+1 || d.scrollHeight>innerHeight+1)return 'window';
    const modal=document.querySelector('dialog[open]');
    if(modal)return modal.scrollWidth>modal.clientWidth+1?'book':'';
    const buttons=document.querySelectorAll('#room-interior button,#desk-back,#room-still,#send,#open-books,#message');
    for(const item of buttons){
      const {x,y,width:w,height:h}=item.getBoundingClientRect();
      if(!w || !h)continue;
      if(x<-.5 || y<-.5 || x+w>innerWidth+.5 || y+h>innerHeight+.5 ||
          !item.contains(document.elementFromPoint(x+w*.5,y+h*.5)))return item.id || item.className;
    }
    return '';
  });
  const send=async text=>{await el('#message').fill(text);await tap('#send');};
  const art='#window-art[data-active=true]';
  const still=async label=>{
    await at('still');
    const before=await p.evaluate(()=>scene12.frames);
    await p.waitForTimeout(250);
    check(await p.evaluate(n=>scene12.frames===n &&
      !document.getElementById('room').getAnimations({subtree:true}).some(a=>a.playState==='running') &&
      ['rest-book','page-rig','page-finger','left-brace'].every(id=>document.getElementById(id).getAttribute('opacity')==='0') &&
      document.getElementById('window-art').dataset.speaking==='false',before),label);
  };
  const book=title=>p.locator('.study-book').filter({hasText:title}).first().tap();
  const first=source.main.studio.items.find(row=>row.reading.visits?.length);
  const held=source.main.room.inquiry;
  const facts=async()=>p.evaluate(()=>{
    const at=name=>scene12.moves.find(([id])=>id===name)?.[1];
    const box=id=>document.getElementById(id).getBBox();
    const nail=box('finger-tip'),lip=box('slot-front'),heel=box('book-piping');
    return {eye:at('pupils'),head:at('head-rig'),hand:at('finger-outline'),tilt:at('board-light'),
      touching:nail.x+nail.width>=lip.x && nail.y<=lip.y+lip.height && nail.y+nail.height>=lip.y,
      clearance:heel.height ? Math.round(1158-heel.y-heel.height) : null,overlap:scene12.overlaps};
  });
  try{
    await p.goto(base);
    await tap('#open-room');await see(art);
    await p.waitForFunction(()=>scene12.moves.some(([id])=>id==='page-edge') &&
      +document.getElementById('page-rig').getAttribute('opacity')===0);
    await p.waitForTimeout(430);
    await snap('reading',true);
    await send('汐音？');
    await at('marked');await see('#room[data-emotion=curious]');
    await p.waitForTimeout(610);await snap('marked',true);
    const short=await facts();
    check(short.touching && short.eye<short.head && short.eye<short.hand &&
      !short.tilt,'brief call moves gaze before the neck and fingertip, without lowering');
    await see('#room[data-look=read]');await at('upright');await p.waitForTimeout(530);
    check(await p.evaluate(()=>scene12.sight && scene12.sight===document.getElementById('pupils').getAttribute('transform') &&
      !scene12.moves.some(([id])=>id==='page-edge')),'returns to the saved point without a second turn');
    await snap('resumed',true);
    reply='在想那个船夫。小孩还在星图上找北岸呢，他就把桨收了。我读到这儿，第一反应居然是，哎呀，船要转圈了。后来又觉得……要是有人这么等我，我大概也能慢慢找到了。';
    await send('想在这儿多待一会儿。你刚才在想什么呀？');await at('supported');await p.waitForTimeout(620);
    const long=await facts();
    check(long.touching && long.clearance!=null && long.clearance>=0 && long.clearance<6 && long.hand<long.tilt && !long.overlap,
      'index stays between pages, the lower edge ends on the table, no page overlap');
    await snap('supported',true);
    for(const style of ['spring','night','tide']){
      await p.locator('#room-look').evaluate((menu,style)=>{menu.value=style;menu.dispatchEvent(new Event('change'));},style);
      await at('supported');
      if(style!=='tide')await snap('supported-'+style,true);
      check((await facts()).touching,'contact retained in '+style);
    }
    await set(390,844);await snap('conversation-390');
    check(!await fits(),'phone chat controls remain usable');
    await tap('#room-still');await still('switch stops the live head, hand, book and weather');
    await snap('quiet-390');
    await tap('#room-still');await see(art);
    await p.emulateMedia({reducedMotion:'reduce'});await still('system reduced motion');
    await p.emulateMedia({reducedMotion:'no-preference'});await see(art);
    await p.evaluate(()=>{scene12.battery.level=.16;scene12.battery.dispatchEvent(new Event('levelchange'));});
    await still('low battery');
    await p.evaluate(()=>{scene12.battery.charging=true;scene12.battery.dispatchEvent(new Event('chargingchange'));});
    await see(art);
    await p.evaluate(()=>{scene12.link.saveData=true;scene12.link.dispatchEvent(new Event('change'));});
    await still('data saving mode');
    await p.evaluate(()=>{scene12.link.saveData=false;scene12.link.dispatchEvent(new Event('change'));});
    await see(art);
    await p.evaluate(()=>XiyinRoom.silent());
    pair.room.bookmark.step++;
    await refresh();
    await p.waitForFunction(()=>+document.getElementById('page-rig').getAttribute('opacity')>.45);
    await send('能再说一会儿吗？');await at('supported');
    check((await facts()).overlap===0,'a call during the turn settles the loose sheet first');
    await p.evaluate(()=>XiyinRoom.silent());
    await at('tilting');await send('等一下。');await at('supported');
    const contact=await p.evaluate(()=>scene12.contact);
    check((await facts()).touching && contact.samples>10 && !contact.misses && !contact.below,
      'reversing the lift keeps the page pocket connected and the board above the desk');
    pair.room.bookmark=null;
    await refresh();await at('upright');
    check(await el('#room-bookmark').isHidden() && !await p.locator('#room-bookmark[title]').count(),
      'withdrawn sheet releases the old mark and label');
    pair=structuredClone(source.main);await refresh();
    await el('#message').fill('还没发出去的半句话');
    await tap('#room-visit');await see('.inquiry-slip');
    for(const [w,h] of [[390,844],[320,568],[844,390],[568,320],[1366,850],[683,425],[768,768]]){
      await set(w,h);await p.waitForTimeout(360);
      const miss=await fits();
      check(!miss,'desk '+w+'×'+h+' '+miss);
      if([390,320,844,1366].includes(w))await snap('desk-'+w);
    }
    check(!calls.some(r=>['studio','voice'].includes(r.name)),'the room loads no studio, narration or reading progress');
    await set(390,844);
    const mobile=await c.newCDPSession(p);
    await mobile.send('Emulation.setPageScaleFactor',{pageScaleFactor:2});
    check(await p.evaluate(()=>visualViewport.scale===2 &&
      document.getElementById('desk-back').getBoundingClientRect().bottom<visualViewport.height),
      'twofold mobile zoom leaves the return control within the viewport');
    await mobile.send('Emulation.setPageScaleFactor',{pageScaleFactor:1});await mobile.detach();
    await tap('.inquiry-slip');await idle();await see('.inquiry-paper');
    const item=source.main.studio.inquiries.find(row=>row.id===held.id && row.at===held.at);
    check(await el('.inquiry-paper h3').textContent()===held.question && await el('.inquiry-work').textContent()===item.work &&
      await p.locator('.inquiry-ref').count()===item.refs.length && !await fits(),'question and draft resolve to every live source');
    await snap('question');await still('motion sleeps behind the note');
    await p.emulateMedia({forcedColors:'active'});await p.keyboard.press('Tab');
    check(await p.evaluate(()=>document.activeElement.classList.contains('inquiry-ref')) &&
      !await fits(),'the note opens with keyboard access to its sources in forced colours');
    await p.emulateMedia({forcedColors:'none'});
    await p.locator('.inquiry-ref').nth(1).tap();await see('.reading-sheet');
    check(await el('.reading-sheet h3').textContent()===item.refs[1].title,'source opens the authorized page');
    await tap('.pair-nav button');await see('.inquiry-paper');
    await done();await tap('#desk-library');await idle();await tap('.question-link');await see('.inquiry-paper');
    check(!writes().length,'opening sources, notes and drafts is read only');
    await done();
    const old=structuredClone(pair);
    pair.studio.inquiries[0].at='2028-05-08T12:00:00';
    await tap('.inquiry-slip');await idle();
    check(!await p.locator('.inquiry-paper').count() && !!await el('#reader-status').textContent(),
      'matching id alone cannot open a replacement question');
    await done();
    pair=structuredClone(old);
    pair.studio.inquiries[0].refs[0].page=999;
    await tap('#desk-library');await idle();
    check(!await p.locator('.question-link').count(),'out-of-bounds source drops its dependent note');
    await done();
    pair=structuredClone(old);
    const probe='<img src=x onerror="throw 1">';
    pair.studio.inquiries[0].work=probe;
    await tap('.inquiry-slip');await idle();
    check(await el('.inquiry-work').textContent()===probe && !await p.locator('.inquiry-paper img').count(),
      'a draft is plain text, including markup');
    await done();
    pair=structuredClone(old);
    await tap('#desk-library');await idle();await book(first.title);
    await tap('.browse-choice > summary');
    check(await p.locator('.browse-visits li').count()===first.reading.visits.length && !await fits(),'independent peek and recheck chronology');
    await el('.browse-choice').evaluate(node=>node.scrollIntoView({block:'center'}));
    await snap('visits');
    await tap('.browse-body summary');
    check(!writes().length,'closing advance reading asks before removing visits');
    const other=await c.newPage();
    await other.goto(base);await other.locator('#open-room').tap();await other.locator('#room-visit').tap();
    let resolveOld;
    delayed=new Promise(resolve=>{resolveOld=resolve;});
    await other.locator('.inquiry-slip').tap();
    await other.locator('#studio[aria-busy=true]').waitFor();
    await tap('.browse-body .danger');await idle();await see('.allow-browse');
    await other.waitForFunction(()=>!document.getElementById('reader').open);
    resolveOld();await other.waitForTimeout(210);
    check(!await other.locator('.inquiry-paper').count() && !await p.locator('.browse-visits').count() &&
      await el('.allow-browse').isVisible(),'two windows reject a late studio and clear the consent history');
    await other.close();
    await tap('.allow-browse');await idle();
    await tap('.reading-toggle');await idle();await tap('.browse-choice > summary');
    check(!await p.locator('.browse-visits').count() && await el('.browse-body summary').isVisible(),
      'withdrawal remains available during a pause');
    await tap('.browse-body summary');await tap('.browse-body .danger');await idle();
    check(!await p.locator('.browse-choice').count() && writes().map(r=>r.value.action+'/'+r.value.allow).join()===
      'reading_browse/false,reading_browse/true,reading_toggle/false,reading_browse/false',
      'only explicitly consented, versioned changes are sent');
    await done();
    pair=structuredClone(source.peek);
    await refresh();await tap('#desk-library');await idle();await book(first.title);await tap('.browse-choice > summary');
    check((await el('.browse-visits').textContent()).includes('第 3 页') &&
      (await el('.pair-ledger').textContent()).includes('第 1 页') &&
      !(await el('.pair-ledger').textContent()).includes('第 3 页') && !await p.locator('.question-link').count(),
      'the peek does not change either bookmark or common progress');
    await snap('peek');await done();
    pair.studio.items.find(row=>row.title===first.title).reading.browsePaused=true;
    await tap('#desk-library');await idle();await book(first.title);await tap('.browse-choice > summary');
    check(!await p.locator('.browse-visits').count() && await el('.browse-body summary').isVisible() &&
      (await el('.browse-choice').innerText()).includes('翻看已暂停'),'pausing discovery hides visits without blocking withdrawal');
    await done();
    for(const kind of ['weave','melody','nonogram']){
      pair=source[kind];
      const sample=pair.studio.inquiries.find(row=>row.id===pair.room.inquiry.id);
      await refresh();await tap('.inquiry-slip');await idle();await see('.inquiry-sample');
      await set(320,568);
      await el('.inquiry-sample').evaluate(item=>item.scrollIntoView({block:'center'}));
      check(await el('.inquiry-notation').textContent()===sample.work && !await fits() && !writes().slice(4).length,
        'narrow original text fallback for '+kind);
      if(kind==='weave'){
        check(await p.locator('.inquiry-sample .thread-palette span').evaluateAll(nodes=>nodes.map(n=>n.title).join())===
          sample.artifact.colors.join(),'uses the exact four thread colours');
      }else if(kind==='melody'){
        check(await p.locator('.inquiry-sample .melody-roll rect').count()===sample.artifact.notes.length &&
          !await p.evaluate(()=>XiyinWorkshop.playing()) && !await p.locator('.inquiry-sample .melody-first').count(),
          'the whole note score is silent, with no numbered edition controls');
      }else{
        check(!sample.artifact.rows && !await p.locator('.puzzle-answer').count() &&
          !await el('.inquiry-sample').innerText().then(text=>text.includes('对照原图')),
          'only the nonogram clues, no hidden solution');
        await el('.puzzle-cell').focus();await p.keyboard.press('Space');
        await p.keyboard.press('ArrowRight');await p.keyboard.press('Space');
        check(await p.locator('.puzzle-cell[data-fill="1"]').count()===2,'local keyboard-only puzzle trial');
      }
      await set(390,844);
      if(kind==='nonogram')await el('.inquiry-sample').evaluate(item=>item.scrollIntoView({block:'center'}));
      else await el('.inquiry-paper').evaluate(item=>item.scrollIntoView({block:'start'}));
      const focus=kind==='nonogram'?'.puzzle-cell':'.inquiry-paper h3';
      check(await el(focus).evaluate(node=>node.getBoundingClientRect().top >=
        document.querySelector('#reader header').getBoundingClientRect().bottom),
        'the sticky header clears the '+kind+' focus after rotation');
      await snap('note-'+kind);await done();
    }
    check(!writes().slice(4).length,'viewing the craft samples creates no studio events');
    pair=structuredClone(source.main);pair.room.trail={title:'短笺和项目各有自己的位置',stage:'第二稿',note:'先在此留个念头。'};
    await refresh();await see('.trail-slip');
    for(const [w,h] of [[320,568],[390,844],[568,320],[844,390],[1366,850]]){
      await set(w,h);await p.waitForTimeout(380);const miss=await fits();
      check(!miss,'two objects '+w+'×'+h+' '+miss);
      if(w===320 || w===844)await snap('pair-'+w);
    }
    pair=source.gone;
    await refresh();await see('.folio');
    check(!await p.locator('.inquiry-slip,.inquiry-paper,.trail-slip').count() &&
      !(await el('#room-interior').textContent()).includes(held.question),'revoked sources leave no old question on the desk');
    await tap('#desk-back');
    check(await el('#message').inputValue()==='还没发出去的半句话','draft survives room navigation');
    pair=structuredClone(source.main);broken=true;
    await p.reload();await tap('#open-room');await see('#room[data-painted=false]');
    await tap('#room-visit');await tap('.inquiry-slip');await idle();await see('.inquiry-paper');
    check(!await fits(),'failed illustration still has an accessible reading path');
    await done();await tap('#desk-back');await send('还在吗？');await see('#room[data-emotion=curious]');
    check(await el('#send').isVisible() && !await p.evaluate(()=>scene12.mic),'chat remains available without microphone access');
    state.role='游客';state.conversation='other-view';state.items=[];
    await p.waitForFunction(()=>document.getElementById('open-room').hidden);
    check(!await p.locator('.inquiry-slip,.inquiry-paper,.browse-choice').count() && !await el('#room').isVisible(),
      'guest view receives no prior private note, source or permission');
    if(errors.length)throw Error(errors[0]);
    return {status:'PASS',checks,screens,short,long,contact,studioWrites:writes().length};
  }catch(e){
    await p.screenshot({path:'failed.png'}).catch(()=>{});
    const art=await p.evaluate(()=>document.getElementById('window-art')?.dataset).catch(()=>null);
    throw Error(JSON.stringify({message:e.message.slice(0,450),last:checks.at(-1),art,errors:errors.slice(0,2)}));
  }finally{await c.close();}
};
const root=path.resolve(__dirname,'.stage1/twelfth-20261222/projects-ui');
const load=suffix=>Object.fromEntries(['room','studio'].map(name=>[name,
  JSON.parse(fs.readFileSync(path.join(root,name+suffix+'.json'),'utf8'))]));
const driver=browser.toString().replace('__SAMPLES__',()=>JSON.stringify({main:load(''),peek:load('-peek'),gone:load('-withdrawn'),
  melody:load('-melody'),weave:load('-weave'),nonogram:load('-nonogram')}));
inBrowser(driver,'twelfth').catch(error=>{console.error(error.stdout || error.message);process.exitCode=1;});
