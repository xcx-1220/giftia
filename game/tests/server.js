'use strict';
// Local fixture only. The port is chosen by verify_campus.py, no access to the deployed server.
const {inBrowser}=require('../../harness/verify_eighth_browser');
const port=Number(process.argv[2]);
if(!Number.isInteger(port)||port<1||port>65535)throw Error('Missing fixture port');
const driver=async page=>{
  const base='http://127.0.0.1:__PORT__';
  const ctx=await page.context().browser().newContext({serviceWorkers:'block',viewport:{width:1366,height:768}});
  const p=await ctx.newPage(),checks=[],errors=[];
  p.setDefaultTimeout(8500);
  const check=(ok,name)=>{if(!ok)throw Error(name);checks.push(name)};
  const click=sel=>p.locator(sel).first().click();
  const wait=sel=>p.locator(sel).first().waitFor();
  const shot=async name=>{await p.waitForTimeout(500);await p.screenshot({path:name+'.png'})};
  const synced=async tab=>tab.waitForFunction(()=>document.getElementById('syncMark')?.textContent==='已存到服务器');
  p.on('pageerror',e=>errors.push(String(e.stack).slice(0,240)));
  p.on('console',line=>{if(/Content Security|Refused to/i.test(line.text()))errors.push(line.text().slice(0,160))});
  await ctx.route('**/*',route=>route.request().url().startsWith(base+'/')?route.continue():route.abort());
  try{
    await p.goto(base);await p.fill('#token','demo-principal-0850');await click('#enter');
    await wait('#identity:not(:empty)');await click('#more');await wait('#visit-campus');
    await shot('menu');await click('#visit-campus');await wait('#newgame');await shot('home');
    check(p.url()===base+'/campus/','Entry through partner menu');
    await click('#yardTitle');await wait('#yNext');
    check(await p.evaluate(()=>JA.s.day===0&&JA.valid(JA.s)&&!JA.online.linked),'Direct title launch on a new save, no automatic sharing');
    await click('#yardBack');await wait('.textpaper');await synced(p);
    await click('#menu');await click('#m6');await wait('#newgame');
    await click('#syncMark');await click('#shareGame');
    await p.waitForFunction(()=>document.querySelector('#shareGame')?.textContent==='关闭互通');
    check((await p.textContent('.serverpanel')).includes('读书'),'Scoped topic recommendation');await shot('sharing');
    await click('#backChat');await wait('#identity:not(:empty)');await click('#more');await click('#campus-diary');
    await click('#campus-choose');await wait('.campus-line');
    await p.setViewportSize({width:390,height:844});await shot('choose-note');
    await p.selectOption('#campus-place','tea');
    await p.locator('.campus-line').filter({hasText:'茉莉花茶'}).first().click();
    await click('#campus-diary-sheet article .primary');await wait('#campus-pin');
    check((await p.textContent('#campus-pin')).includes('加桂花'),'Pinned own chat phrase from App');
    await shot('app-note');await click('#diary-enter');await wait('#newgame');await shot('mobile-game');
    await p.setViewportSize({width:1366,height:768});await click('#prefs');await p.selectOption('#type','0');await click('#motion');await click('#dismiss');
    await click('#resume');await wait('.textpaper');
    const flow=()=>p.evaluate(()=>{
      for(let j=0;j<80;j++){
        if(!document.querySelector('.textpaper')||document.querySelector('#name'))break;
        (document.querySelector('[data-opt]')||document.querySelector('.textpaper')).click();
      }
    });
    await flow();await p.fill('#name','青禾');await click('#hello button');await flow();
    await wait('.fromDesk');await shot('campus');await click('.fromDesk');await wait('.arrivalbody .deskQuote');
    await p.setViewportSize({width:390,height:844});await shot('mobile-invite');
    await p.setViewportSize({width:1366,height:768});
    check((await p.textContent('.deskQuote')).includes('加桂花'),'Invitation at the chosen campus location');
    await shot('arrive');await click('#join');await flow();await wait('#brew');
    check(await p.isVisible('[data-tea="1"].chosen')&&await p.isVisible('[data-extra="1"].chosen'),'Tea and osmanthus from ordinary chat');
    await shot('tea');await click('#brew');await click('#brew');await flow();await wait('#tomorrow');await synced(p);
    await click('#tomorrow');await wait('#world');await synced(p);
    await click('#menu');await click('#campusSync');await click('#sharedPages');await wait('[data-letter]');
    await shot('journal');await click('[data-letter]');await p.fill('#campusWords','还记得那杯茶加了什么吗？');
    await click('#sendLetter');
    await p.waitForFunction(()=>document.querySelector('#campusReply')?.textContent.includes('桂花'));
    check((await p.textContent('#campusReply')).includes('茉莉花茶'),'In-game ordinary model response');
    await shot('model');await click('#backShare');await click('#backChat');await wait('#identity:not(:empty)');
    await p.waitForFunction(()=>document.body.innerText.includes('桂花'));
    check((await p.textContent('body')).includes('还记得那杯茶加了什么吗'),'Same conversation in App');
    await click('#more');await click('#campus-diary');await wait('#campus-pin');
    await p.setViewportSize({width:390,height:844});await shot('app-pages');
    await click('#campus-pin button');await wait('.campus-pages article');
    check(!await p.isVisible('#campus-pin'),'Invitation removed in App');
    await click('.campus-pages article button');
    check((await p.inputValue('#message')).includes('泡茶'),'Card opens an unsent draft');
    await p.fill('#message','');await p.setViewportSize({width:1366,height:768});
    await click('#more');await click('#visit-campus');await click('#resume');await wait('#world');
    await click('#spots');await click('[data-go="book"]');await click('#join');await flow();await wait('#helpme');
    check(await p.isVisible('.bookboard'),'History suggests library activity');
    await click('#helpme');await click('#yes');await flow();await wait('#tomorrow');await synced(p);
    await click('#tomorrow');await wait('#world');await synced(p);await p.reload();
    await click('#resume');await wait('#world');
    check(await p.evaluate(()=>JA.s.pages[1].id==='book'&&JA.s.day===3&&!JSON.stringify(JA.s).includes('下次想和你')&&JA.s.name==='青禾'),'Cross-reload cloud save');
    check(await p.evaluate(()=>!Object.keys(localStorage).some(k=>k.startsWith('ja.1.'))),'No online save in browser storage');
    await click('#camera');await click('#inFrame');await wait('#shutter:enabled');await click('#shutter');await click('#keep');await synced(p);
    await click('#menu');await click('#campusSync');
    check((await p.textContent('.serverpanel')).includes('装订短篇')&&(await p.textContent('.serverpanel')).includes('校园照片'),'Selected activity report');
    await shot('summary');await click('#dismiss');await click('#menu');await click('#satOpen');
    await click('[data-satpick="1"]');await click('#satNext');await click('[data-cook="3"]');await synced(p);await p.reload();
    await click('#resume');await click('#menu');await click('#satOpen');await wait('[data-goods]');
    await p.setViewportSize({width:390,height:844});await shot('kitchen');
    check(await p.evaluate(()=>JA.s.weekend.phase===3&&JA.valid(JA.s)),'Weekend kitchen resume');
    const end=await p.evaluate(()=>{
      const press=k=>document.querySelector(k).click();
      for(let d=0;d<8;d++){
        if(d){press('[data-satpick="'+(d%2)+'"]');press('#satNext');press('[data-cook="'+((d+3)%9)+'"]')}
        const ingredients=document.querySelector('.saturday details').textContent.replace('看她写的采购单','').split(' ');
        for(const v of ingredients)[...document.querySelectorAll('[data-goods]')].find(b=>b.textContent===v).click();
        press('#satNext');for(let i=0;i<4;i++)press('[data-step="'+i+'"]');
        press('#satNext');if(!JA.valid(JA.s))throw Error('Weekend save '+d);
      }
      return document.querySelector('.saturday h2').textContent;
    });
    await synced(p);await shot('week-end');
    check(end==='两条鱼的湖'&&await p.evaluate(()=>JA.online.cards.filter(x=>x.title.startsWith('共享厨房')).length===8&&!JA.online.cards.some(x=>x.kind==='plot')),'Eight weekend meals and private choices');
    await p.setViewportSize({width:1366,height:768});await click('#dismiss');await click('#menu');await click('#campusSync');await click('#shareGame');
    await p.waitForFunction(()=>document.querySelector('#shareGame')?.textContent==='同意并开启互通');
    await click('#dismiss');check(!await p.isVisible('.fromDesk'),'Disable sharing');
    await synced(p);
    const other=await ctx.newPage();
    await other.goto(base+'/campus/');await other.click('#resume');await other.waitForSelector('#world');
    check(await other.evaluate(()=>JA.s.photos.length===1),'Second window loads current photos');
    await other.click('#garden');await other.click('#water');await synced(other);
    await p.locator('#garden').evaluate(b=>b.click());await p.locator('#water').evaluate(b=>b.click());
    await wait('#downloadDraft');await shot('conflict');
    check(await p.isVisible('#useNew'),'Reject concurrent overwrite');
    await click('#useNew');await wait('#resume');await click('#resume');await wait('#world');
    await other.close();
    // Continue a restored server save through both arcs. Only recorded, fixed activities may cross over.
    const tap=selector=>p.locator(selector).first().evaluate(b=>b.click());
    for(const id of ['bridge','tea','meal','loom','boat','play','meal','book','bridge','tea']){
      await tap('#spots');await tap('[data-go="'+id+'"]');await wait('#join');await tap('#join');await flow();
      await tap('#helpme');await tap('#yes');await flow();await tap('#tomorrow');
    }
    await p.fill('#note','这封信和结局不要进入游戏摘要');
    await tap('#seal');await flow();await tap('#winter');await tap('#episode');await flow();
    await tap('#episode');await flow();await tap('#herTurn');await flow();
    await tap('#episode');await flow();await tap('#episode');await flow();
    await wait('#timeline');await tap('[data-cut="1"]');await tap('[data-cut="2"]');await synced(p);
    await p.reload();await click('#resume');await wait('#timeline');
    check(await p.evaluate(()=>JA.s.winter.cuts[1]==='gap'&&JA.valid(JA.s)),'Resume winter editing on server');
    await click('#acceptCut');await flow();await tap('#episode');await flow();await tap('#episode');await flow();
    await wait('#chapterList');await synced(p);await click('#menu');await click('#campusSync');
    await click('#shareGame');await p.waitForFunction(()=>document.querySelector('#shareGame')?.textContent==='关闭互通');
    const recap=await p.evaluate(()=>JA.online.activity.join(' '));
    check(recap.includes('环境声')&&!/青禾|这封信|晚一点回去|无人的江安/.test(recap),'No personal text or ending in winter report');
    await shot('winter-summary');await click('#dismiss');await click('#openSpring');
    for(let i=0;i<12;i++){
      await tap('#sprNext');await flow();
      if(i===1)await p.fill('[data-potname="1"]','芋泥');
      if(i===11){await p.fill('#ticketText','梅子汽水');await tap('#doneTask')}
      else{await tap('#askTask');await tap('#yes')}
      await flow();
    }
    await tap('#onLantern');await tap('#onDuty');await flow();
    for(let i=0;i<3;i++)await tap('#findOne');
    await tap('[data-project="2"]');await tap('#checkOut');await flow();await wait('#onDuty');await synced(p);
    await p.reload();await click('#resume');await wait('#onDuty');
    check(await p.evaluate(()=>JA.s.spring.room.day===1&&JA.s.spring.records[11].note==='梅子汽水'&&JA.valid(JA.s)),'Resume full inherited save on server');
    const labels=await p.evaluate(()=>JA.online.activity.join(' '));
    check(labels.includes('育苗')&&labels.includes('图书室')&&labels.includes('给小满选了《水岸来客》')&&labels.includes('听音角')&&
      !/梅子汽水|芋泥|青禾|下次想和你|这封信/.test(labels),'Canonical reader and book only, no custom text after spring and the first evening shift');
    await tap('#toSpring');await tap('#toChapters');await tap('#returnWinter');await synced(p);
    await click('#menu');await click('#campusSync');await shot('spring-summary');await click('#shareStory');await click('#yes');
    await p.waitForFunction(()=>JA.online.story===true);
    const story=await p.evaluate(()=>JA.online.cards.filter(c=>c.kind==='plot').map(c=>c.title));
    check(story.length===23&&story.includes('周六不用打卡 · 第八个周六')&&story.includes('借我半扇窗 · 决定'),'Additional consent for three endings and twelve spring decisions');
    await click('#shareStory');await click('#yes');await p.waitForFunction(()=>!JA.online.story);
    check(await p.evaluate(()=>JA.online.cards.every(c=>c.kind!=='plot')&&JA.online.linked),'Withdraw story without losing activities');
    await click('#dismiss');await click('#menu');await click('#yardOpen');await wait('#yNext');await shot('yard-story');
    const turn=()=>p.evaluate(()=>{
      while(document.querySelector('#yNext'))document.querySelector('#yNext').click();
    });
    await turn();await click('[data-answer="0"]');await turn();await wait('#yChatSeed');
    await click('#yChatSeed');await click('[data-bed="0"]');
    check(await p.evaluate(()=>JA.s.yard.beds[0].k===6&&!JSON.stringify(JA.s).includes('下次想和你种')),'Chat selects a sunflower without copying chat');
    for(const [i,k] of [1,4,0,2,7].entries()){
      await tap('[data-seed="'+k+'"]');await tap('[data-bed="'+(i+1)+'"]');
    }
    await tap('[data-help="2"]');await synced(p);await p.waitForFunction(()=>!document.querySelector('#toast.shown'));await shot('yard');
    await p.setViewportSize({width:390,height:844});await shot('yard-mobile');
    check(await p.evaluate(()=>document.querySelector('#yScroll').scrollWidth<=document.querySelector('#yScroll').clientWidth),'Phone garden fits');
    await click('#yRain');await click('[data-drop="0"]');await shot('rain');await synced(p);await p.reload();await click('#resume');await wait('#yRain');
    check(await p.evaluate(()=>JA.s.yard.grid[0]==='1'&&JA.valid(JA.s)),'Resume a partially drawn rain map');
    await click('#yRain');
    await p.evaluate(()=>{for(let i=0;i<55&&document.querySelector('#yHint');i++)document.querySelector('#yHint').click()});
    await click('#dismiss');
    const rest=async()=>{await tap('#yNight');await tap('#yRest')};
    await rest();await tap('[data-help="0"]');await rest();await rest();await tap('[data-help="1"]');
    await click('#yMake');await click('[data-make="4"]');await click('[data-piece="0"]');await click('[data-piece="1"]');
    await shot('yard-puzzle');await synced(p);const cut=await p.evaluate(()=>JA.s.yard.work.tiles.join());
    await p.reload();await click('#resume');await click('#yMake');await wait('#yPiece');
    check(await p.evaluate(c=>JA.s.yard.work.tiles.join()===c&&JA.valid(JA.s),cut),'Reload and finish the same collage');
    await p.evaluate(()=>{for(let i=0;i<10&&document.querySelector('#yPiece');i++)document.querySelector('#yPiece').click()});
    await click('#yGive');await shot('yard-craft');await click('#dismiss');await synced(p);
    check(await p.evaluate(()=>JA.online.cards.filter(c=>c.kind==='yard').length===1&&JA.online.cards.some(c=>c.detail.includes('汐音收下了拼贴画窗边香囊')&&c.detail.includes('向日葵')&&c.detail.includes('1张雨图'))&&!JA.online.story),'One growing weekly page, story remains private');
    // Exercise the whole owner path with one continuing fixture, from the chat suggestion to the shared gift.
    await click('#menu');await click('#campusSync');await click('#talkToXiyin');
    await p.fill('#campusWords','还记得花圃第一周的拼贴画留在谁那里吗？');await click('#sendLetter');
    await p.waitForFunction(()=>document.querySelector('#campusReply')?.textContent.includes('窗边香囊'));
    check((await p.textContent('#campusReply')).includes('向日葵'),'Chat sees the harvested week and who kept the picture');
    await shot('yard-talk');await click('#backShare');await click('#backChat');await wait('#identity:not(:empty)');
    await p.waitForFunction(()=>document.body.innerText.includes('窗边香囊'));
    check((await p.textContent('body')).includes('拼贴画留在谁那里'),'Garden exchange is in ordinary App conversation');
    await click('#more');await click('#campus-diary');await wait('.campus-pages article');
    await p.locator('.campus-pages article').filter({hasText:'花圃第一周'}).first().waitFor();
    check((await p.textContent('.campus-pages')).includes('汐音收下了拼贴画窗边香囊'),'The App diary shows the same gift');
    await shot('yard-app');await click('#diary-enter');await wait('#resume');await click('#resume');await wait('#yNight');
    check(await p.evaluate(()=>JA.s.yard.day===3&&JA.s.yard.gave===true&&JA.s.yard.gift===4),'Return to the same day after visiting the App');
    await p.setViewportSize({width:1366,height:768});
    await p.evaluate(()=>{
      const press=s=>{const b=document.querySelector(s);if(!b)throw Error('Missing '+s+' d='+JA.s.yard.day);b.click()};
      for(let j=0;j<81;j++){
        for(let k=0;k<15&&!JA.yard.inField(JA.s.yard);k++)press(document.querySelector('#yNext')?'#yNext':'[data-answer="0"]');
        press('#yNight');press('#yRest');
        if(!JA.valid(JA.s))throw Error('Invalid save '+j);
      }
    });
    await wait('.yAfter');await synced(p);await shot('yard-end');
    await click('#yDiary');await click('.yardSheet details:has(.yGallery) summary');await wait('.yGallery');await click('#dismiss');
    await click('#menu');await click('#campusSync');await click('#shareStory');await click('#yes');
    await p.waitForFunction(()=>JA.online.cards.some(c=>c.kind==='plot'&&c.title==='两座窗台'));
    check(await p.evaluate(()=>JA.online.cards.filter(c=>c.date.startsWith('花圃')&&c.kind==='plot').length===13),'Twelve decisions and final letter with story consent');
    await click('#shareStory');await click('#yes');await p.waitForFunction(()=>!JA.online.story);
    check(await p.evaluate(()=>JA.online.cards.some(c=>c.kind==='yard')&&JA.online.cards.every(c=>c.kind!=='plot')),'Withdraw garden story but retain gardening');
    await click('#shareGame');
    await p.waitForFunction(()=>document.querySelector('#shareGame')?.textContent==='同意并开启互通');
    await click('#dismiss');await click('#yardBack');await click('#freeAgain');await wait('#world');await synced(p);
    await p.evaluate(()=>fetch('/api/web/logout',{method:'POST',headers:{'Content-Type':'application/json'},body:'{}'}));
    await click('#menu');await click('#campusSync');await click('#shareGame');
    await p.waitForFunction(()=>document.querySelector('#identityGate')?.textContent.includes('重新登录'));
    check(!await p.isVisible('#world'),'Lock on logout');
    check(!errors.length,'No script or security policy errors');
    return {status:'PASS',checks};
  }catch(e){
    await shot('issue').catch(()=>{});
    return {status:'FAIL',error:String(e).slice(0,340),checks,errors:errors.slice(0,4),path:p.url().replace(base,'')};
  }finally{await ctx.close()}
};
inBrowser(driver.toString().replace('__PORT__',String(port)),'campus-online').catch(e=>{console.error(e.stdout||e.message);process.exitCode=1});
