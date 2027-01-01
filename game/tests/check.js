'use strict';
// Use the same isolated Playwright CLI launcher as the other Giftia browser checks.
const path=require('node:path');
const {pathToFileURL}=require('node:url');
const {inBrowser}=require('../../harness/verify_eighth_browser');
const driver=async page=>{
  const mode='__MODE__', url='__FILE__';
  const ctx=await page.context().browser().newContext({offline:true,serviceWorkers:'block',viewport:{width:1366,height:768}});
  const p=await ctx.newPage(), errors=[],requests=[],checks=[];
  p.setDefaultTimeout(6500);
  p.on('pageerror',e=>errors.push(String(e.stack).slice(0,360)));
  p.on('request',r=>{if(/^https?:/.test(r.url()))requests.push(r.url())});
  p.on('requestfailed',r=>{if(!r.url().includes('mp3')&&!r.url().startsWith('data:'))errors.push(r.url().slice(-95))});
  const check=(ok,n)=>{if(!ok)throw Error(n);checks.push(n)};
  const click=sel=>p.locator(sel).first().click({timeout:5300});
  const wait=sel=>p.locator(sel).first().waitFor();
  const resize=(width,height)=>p.setViewportSize({width,height});
  const shot=async name=>{await p.waitForTimeout(520);await p.screenshot({path:name+'.png'})};
  const state=()=>p.evaluate(()=>{
    const s=JSON.parse(localStorage.getItem('ja.1.auto'));
    if(!JA.valid(s))throw Error('Bad save '+s.phase+' at day '+s.day);
    return s;
  });
  const next=()=>click('.textpaper:not(.picking .textpaper)');
  try{
    await p.goto(url);await wait('#newgame');
    if(mode==='spring'){
      await click('#prefs');await p.selectOption('#type','0');await click('#dismiss');
      await click('#springStart');await p.fill('#sprName','青禾');
      await p.selectOption('#sprRel','wait');await click('#sprForm button[type="submit"]');
      await wait('#sprNext');await shot('march');await resize(390,844);await shot('march-phone');
      const talk=async option=>p.evaluate(option=>{
        for(let step=0;step<100;step++){
          const s=JA.s;
          if(!JA.valid(JSON.parse(localStorage.getItem('ja.1.auto'))))throw Error('Auto save failed '+[s.phase,s.spring.ep,s.spring.part,s.line,s.reply].join('/'));
          if(!['spring','lampTalk'].includes(s.phase))return s.phase;
          const b=document.querySelector('[data-opt="'+option+'"]');
          (b||document.querySelector('.textpaper')).click();
        }
        throw Error('Spring part never ended');
      },option);
      const hints=async()=>p.evaluate(()=>{
        for(let i=0;i<99;i++){
          if(!document.querySelector('#doneTask').disabled)return;
          document.querySelector('#hintTask').click();
          if(!JA.valid(JSON.parse(localStorage.getItem('ja.1.auto'))))throw Error('Bad checkpoint while working');
        }
        throw Error('Hint loop');
      });
      await click('#club');await click('#chess');await click('#matchForm button[type="submit"]');
      await click('[data-stone="60"]');await wait('#markMatch:enabled');await click('#markMatch');
      await shot('five-phone');await click('#undoMatch');
      check((await state()).spring.games.board.moves.length===0,'Undo two plies');
      await click('#newMatch');await p.selectOption('#styleMatch','flip');await p.selectOption('#sideMatch','2');
      await p.selectOption('#powerMatch','1');await click('#matchForm button[type="submit"]');
      await wait('#markMatch:enabled');await click('[data-stone]:enabled');await wait('#markMatch:enabled');
      await click('#leaveMatch');await p.reload();await click('#resume');await click('#chess');
      await wait('#markMatch:enabled');await resize(1366,768);await shot('flip');
      check((await state()).spring.games.board.moves.length===3,'Resume after-school Reversi');
      await click('#leaveMatch');await resize(390,844);await click('[data-level="1"]');await click('#hintTask');await shot('hike-phone');
      await p.reload();await wait('#resume');await shot('spring-resume');await click('#resume');await wait('#hintTask');
      check((await state()).spring.games.open.task.moves===1,'Resume after school');
      await hints();await click('#doneTask');await wait('#closeMail');await click('#allMail');await click('[data-letter="0"]');await click('#closeMail');
      await resize(1366,768);await shot('spring-club');await click('[data-club="cord"]');
      for(let i=0;i<5;i++)await click('#nextPage');
      await click('[data-level="60"]');await hints();await click('#doneTask');
      await click('#backTerm');await wait('#sprNext');
      const shots={0:'cord',1:'pot',2:'memory',3:'hike',4:'loose',6:'jug',11:'ticket'};
      for(let i=0;i<12;i++){
        if([1,3,5,11].includes(i))await resize(390,844);else await resize(1366,768);
        await click('#sprNext');await wait('.textpaper');
        if(!i)await shot('march-talk');
        check(await talk(i%3)==='springPlay','Activity '+(i+1));
        await wait('#doneTask');
        if(!i){
          await click('[data-knot="1"]');await click('[data-knot="2"]');await click('#resetTask');
        }else if(i===1){
          await p.fill('[data-potname="1"]','太阳糖');await p.fill('[data-potname="2"]','<芽>');
          for(let n=0;n<4;n++)for(let k=0;k<3;k++)await click('[data-pot="'+k+'"]');
        }else if(i===2){
          await click('[data-card="0"]');await p.reload();await click('#resume');await wait('[data-card]');
          check((await state()).spring.work.open[0]===0,'Unmatched card saved');
        }else if(i===3){
          const trail=await p.evaluate(()=>JA.spring.describe(3).order);
          for(const v of trail.slice(1))await click('[data-way="'+v+'"]');
        }else if(i===6){
          const pours=await p.evaluate(()=>JA.spring.pours([8,0,0]));
          for(const k of pours.flat())await click('[data-jug="'+k+'"]');
        }else if(i===11){
          await p.fill('#ticketText','落地以后去吃一碗抄手。');await click('[data-ink="1"]');await click('[data-stamp="4"]');
        }
        if(shots[i])await shot('work-'+shots[i]);
        if(i===8){await click('#askTask');await click('#yes')}
        else{await hints();await click('#doneTask')}
        await wait('.textpaper');
        check(await talk((i+1)%3)===(i<11?'orchard':'springEnd'),'Spring chapter '+(i+1));
      }
      await wait('#toChapters');await shot('spring-end-phone');await resize(1366,768);await shot('spring-end');
      check((await state()).spring.records[1].names[1]==='太阳糖','Seedling names saved');
      const exp=p.waitForEvent('download');await click('#exportBook');
      await (await exp).saveAs('spring-diary.txt');
      await click('#onLantern');await wait('#onDuty');await shot('autumn2');
      await resize(390,844);await shot('autumn2-phone');
      const tap=sel=>p.locator(sel).first().evaluate(b=>b.click());
      for(let d=0;d<12;d++){
        await tap('#onDuty');await wait('.textpaper');
        check(await talk(0)==='borrow','Open library '+d);
        if(d===0){
          await shot('library-phone');await click('[data-title="8"]');await click('[data-title="10"]');
          await p.reload();await click('#resume');await wait('#checkOut');
          check((await state()).spring.room.tray.join()==='8,10,-1','Lending desk saved');
          await click('[data-title="4"]');await click('[data-project="0"]');
        }else{
          if(d===1){await resize(1366,768);await shot('library')}
          for(let k=0;k<3;k++)await tap('#findOne');
          await tap('[data-project="'+(d%3)+'"]');
        }
        await tap('#checkOut');await wait('.textpaper');
        check(await talk(d%3)==='library','Close library '+d);
      }
      await shot('last-light');await wait('#lampOut');
      check(await p.evaluate(()=>JA.spring.library.progress(JA.s.spring.room).matched===36),'36 personal recommendations');
      const logs=p.waitForEvent('download');await click('#lampOut');await (await logs).saveAs('library-diary.txt');
      await click('#patrons');await shot('patrons');await click('#dismiss');
      await click('#duties');await click('[data-duty="11"]');await click('#restartDuty');await click('#yes');
      check((await state()).spring.room.day===11,'Another Saturday');
      await talk(0);
      for(let i=0;i<3;i++)await tap('[data-title="'+i+'"]');
      await tap('[data-project="2"]');await tap('#checkOut');await talk(1);
      check(await p.evaluate(()=>JA.spring.library.closeId(JA.s)==='reading'),'Shared project tie resolution');
      await click('#toSpring');
      await click('#toChapters');await click('#sprDiary');await click('[data-review="11"]');
      check((await p.textContent('.history')).includes('一碗抄手'),'Ticket remembered');
      await click('#rewrite');await click('#yes');await wait('.textpaper');
      check((await state()).spring.records.length===11,'Chapter rewind before trip');
      check((await state()).spring.games.shelf['cord-60']<0,'Stamps kept');
      check(!errors.length&&!requests.length,'Pure offline session');
      return {status:'PASS',checks};
    }
    await shot('cover');
    await resize(390,844);await shot('cover-phone');await resize(1366,768);
    await click('#prefs');await p.selectOption('#type','0');await click('#dismiss');
    await click('#newgame');await wait('.visual');
    await shot('intro');await next();await shot('xiyin');
    await resize(390,844);await shot('xiyin-phone');await resize(1366,768);
    for(let i=0;i<4;i++)await next();
    await p.fill('#name','青禾');await click('#hello button');await next();await next();
    await shot('intro-choice');
    await click('[data-opt="0"]');
    for(let i=0;i<5;i++)await next();
    await wait('#world');await shot('map');
    check((await state()).day===1,'Meet Xiyin and reach campus');
    if(mode==='study'){
      await click('#study');await wait('#timeLeft');await click('[data-min="1"]');
      await p.fill('#task','读完这一章');
      await shot('study');
      await click('#focusGo');await p.waitForTimeout(1300);await click('#leaveDesk');await click('#study');
      check(await p.inputValue('#task')==='读完这一章','Focus intention');
      check(await p.textContent('#timeLeft')!=='01:00','Seat pauses timer');
      await resize(390,844);await click('#focusGo');await shot('study-phone');await click('#unfold');
      await p.waitForFunction(()=>document.querySelector('#timeLeft').textContent==='00:00',null,{timeout:68000});
      await shot('study-done');check((await p.textContent('#focusInfo')).includes('1 分钟'),'Finish one real minute');
      await click('#focusGo');await click('#zero');await click('#yes');await wait('#focusGo');
      check((await p.textContent('#timeLeft'))==='01:00','Restart focus');
      await click('#leaveDesk');check((await state()).day===1,'Does not spend afternoon');
      check(!requests.length&&!errors.length,'Fully local');
      return {status:'PASS',checks};
    }
    if(mode==='saves'){
      await resize(360,745);
      const dx=()=>p.locator('#world').evaluate(b=>b.getBoundingClientRect().x);
      const x=await dx();
      await p.mouse.move(307,416);await p.mouse.down();await p.mouse.move(77,415,{steps:8});await p.mouse.up();
      check((await dx())<x-155,'Pan across campus');
      await click('#menu');await click('#m3');await click('#motion');await click('#dismiss');
      await click('#pickup');await p.waitForFunction(()=>JA.s.leaves>0);check((await state()).picked.length>0,'Collect offscreen leaf');
      await click('#studio');await click('[data-clip="bridge"]');
      check(!(await state()).tape,'Voices must be earned');
      await click('#suggestMix');await shot('studio-locked');await click('#leaveStudio');
      await click('#menu');await click('#m1');
      const downloading=p.waitForEvent('download');await click('#export');
      await (await downloading).saveAs('progress.json');
      await p.setInputFiles('#file','progress.json');await click('#yes');await wait('#world');
      check((await state()).name==='青禾','Import exported file');
      const bad=await p.evaluate(()=>{
        const progress=JSON.parse(localStorage.getItem('ja.1.auto'));
        const cases=[{cover:'abc'},{leaves:-1},{saves:[null]},{phase:'desk'},{log:[null]},{at:'ignore'},
          {tape:{level:99,title:'标题',track:['lake','','','','','']}},{day:12},{day:31},{saves:[]},{name:{}}];
        return cases.every(p=>!JA.valid({...progress,...p}));
      });
      check(bad,'Reject incomplete or inconsistent saves');
      await click('#menu');await click('#m1');
      await p.locator('#file').evaluate(el=>{
        const dt=new DataTransfer();
        dt.items.add(new File(['{}'],'bad.json',{type:'application/json'}));
        el.files=dt.files;el.dispatchEvent(new Event('change'));
      });
      await wait('#toast.shown');check((await p.textContent('#toast')).includes('不完整'),'Explain invalid import');
      await click('#dismiss');await p.reload();await click('#resume');
      check((await state()).leaves>0,'Keep save after rejected import');
      check(!errors.length&&!requests.length,'No errors and offline');
      return {status:'PASS',checks};
    }
    if(mode!=='quick'){
      const tap=selector=>p.locator(selector).first().evaluate(b=>b.click());
      const flow=async(phase=0)=>{
        await p.evaluate(choice=>{
          const buttons=s=>document.querySelector(s);
          for(let i=0;i<25;i++){
            if(!buttons('.textpaper'))break;
            const b=buttons('[data-opt="'+choice+'"]')||buttons('[data-opt]')||buttons('.textpaper');
            b.click();
          }
        },phase);
      };
      if(mode==='cameras'){
        await click('#camera');await wait('#shutter:enabled');
        const ids=await p.locator('#station option').evaluateAll(items=>items.map(i=>i.value));
        for(const id of ids){
          await p.selectOption('#station',id);
          await wait('#shutter:enabled');check(!(await p.isVisible('#status')),'Loaded '+id);
          if(id==='lake'||id==='teach'||id==='white')await shot('location-'+id);
        }
        check(ids.length===21&&!errors.length&&!requests.length,'21 local panoramas');
        return {status:'PASS',checks};
      }
      const winter=mode==='winter';
      const run=winter||mode==='story'||mode==='mobile'||mode==='other'||mode==='long';
      if(run){
        const other=mode==='other',mob=mode==='mobile',slow=mode==='story';
        if(mob)await resize(390,844);
        await click('#menu');await click('#m3');await click('#motion');await click('#dismiss');
        await click('#menu');await click('#m1');await click('[data-save="1"]');await click('#dismiss');
        await click('#garden');await click('#water');if(slow)await shot('garden');await click('#dismiss');
        await click('#journal');await click('[data-tab="back"]');await click('[data-rewind="1"]');await click('#yes');
        check(!(await state()).bloom,'Rewind restores plant');
        const normal=['bridge','book','tea','meal','lake','loom','play','boat','book','tea','loom','lake'];
        const separate=['tea','meal','loom','play','bridge','boat','tea','bridge','meal','play','meal','bridge'];
        const full=['boat','boat','boat','loom','loom','loom','book','book','book','tea','tea','tea'];
        const route=mode==='long'?full:other?separate:normal;
        for(let j=0;j<12;j++){
          const id=route[j],day=j+1;
          await wait('#spots');check((await state()).day===day,'Day '+day);
          if(day<6){
            await tap('#garden');
            if((slow||mob)&&day===1)await click('[data-seed="1"]');
            await tap('#water');
            if((slow||mob)&&day===3){
              await shot(mode+'-flowers');await click('#press');await click('#makeGift');
              await click('[data-cord="2"]');await p.fill('#inscribe','这朵花在第三个下午开的');
              await shot(mode+'-bookmark');await click('#sendGift');await wait('.textpaper');
              check((await state()).phase==='giving','Gift scene');
              await p.reload();await click('#resume');await next();await next();await next();await shot(mode+'-giving');
              await flow(1);await wait('#world');
              check((await state()).flags.bookmark==='last','Remember bookmark');
              await tap('#journal');await tap('#myGift');await wait('#backGift');
            }
            await tap('#dismiss');
          }
          if(day===5)check((await state()).bloom===5,'Grew mint');
          if(day===5&&(slow||mob||mode==='long')){
            if(slow||mob)await shot(mode+'-invitation');
            await click('#packed');await wait('#basket');
            await click('[data-pack="3"]');await click('#turn');await click('[data-spotid="3"]');
            await click('[data-pack="2"]');await click('[data-spotid="10"]');
            if(slow||mob)await shot(mode+'-pack');
            await click('[data-unpack="3"]');await click('#fillBasket');
            check((await p.locator('[data-unpack]').count())===3,'Fill 3 slots');
            await click('#picnicGo');await wait('.textpaper');
            check((await state()).phase==='outing','Picnic story');
            await p.reload();await click('#resume');await next();
            if(slow||mob)await shot(mode+'-picnic');
            await flow(0);await wait('#world');check((await state()).day===5&&!!(await state()).flags.orange,'Optional shared memory');
            await click('#journal');await click('#picnicPage');
            if(slow||mob)await shot(mode+'-picnicpage');
            await click('#dismiss');check(!await p.isVisible('#packed'),'Single outing');
          }
          if(day===2){
            await tap('[data-spot]');await p.waitForFunction(()=>JSON.parse(localStorage.getItem('ja.1.auto')).leaves>0);
            check((await state()).leaves>0,'Pickup');
          }
          await tap('#spots');await tap('[data-go="'+id+'"]');await wait('#join');await tap('#join');await flow();
          if(id!=='lake')await wait('#helpme');
          const first=route.indexOf(id)===j;
          if((slow||mob)&&first)await shot(mode+'-'+id);
          if((winter||other||mob||(!first&&mode!=='long'))&&id!=='lake'){
            await tap('#helpme');await tap('#yes');
          }else if(id==='bridge'){
            await click('#begin');
            await p.waitForFunction(()=>{
              const q=document.querySelector('.catchfield');
              if(!q)return true;
              const leaf=[...q.querySelectorAll('.fall>div')].find(el=>parseFloat(el.style.top)<92);
              if(leaf){const b=leaf.getBoundingClientRect();
                q.dispatchEvent(new PointerEvent('pointermove',{clientX:b.x+b.width/2,clientY:b.y+b.height/2,bubbles:true}))}
              return false;
            },null,{timeout:24000,polling:35});
          }else if(id==='book'){
            await tap('[data-page="3"]');await tap('[data-page="3"]');
            for(let k=0;k<4;k++)await tap('[data-page="'+k+'"]');
            await tap('#bind');
          }else if(id==='meal'){
            for(const k of [2,1,3])await tap('[data-dish="'+k+'"]');
            await tap('#tray');
          }else if(id==='tea'){
            if(day>5)await tap('[data-extra="3"]');
            await tap('#brew');
            await p.waitForFunction(()=>{
              const strip=document.querySelector('.strip');
              const m=strip.querySelector('i'),zone=strip.querySelector('div');
              return parseFloat(m.style.left)>parseFloat(zone.style.left)+4;
            });
            await tap('#brew');
          }else if(id==='loom'){
            if(first)for(const k of [1,3,5,6,7,8,9,10,11,12,13,14,16,17,18,22])await tap('[data-bit="'+k+'"]');
            else await p.evaluate(()=>{for(let i=0;i<25;i++)document.querySelector('#stitch').click()});
            await tap('#finish');
          }else if(id==='play'){
            await tap('#hit');
            await p.waitForFunction(()=>{
              const el=document.querySelector('#hit');if(!el)return true;
              if(el.matches('.now')||el.textContent==='再发一球')el.click();
              return false;
            },null,{timeout:23000,polling:35});
          }else if(id==='boat'){
            await tap('[data-river="0"]');
            await p.evaluate(()=>{for(let i=0;i<16;i++)document.querySelector('#canal').click()});
            await tap('#float');
          }else if(id==='lake'){
            await wait('#shutter:enabled');await tap('#center');
            await p.locator('#zoom').evaluate(b=>{b.value='44';b.dispatchEvent(new Event('input'))});
            if(slow&&first)await shot('aligned');
            await tap('#shutter');await tap('#keep');
          }
          await wait('.textpaper');
          check((await state()).phase==='after','Completed '+id);
          if(slow&&first)check((await state()).result.good,'Success '+id);
          if(day===6){await next();await next();await tap('[data-opt="0"]');await next();if(slow||mob)await shot(mode+'-rain')}
          await flow(other?2:0);await wait('#tomorrow');
          if((slow||mob)&&day===1)await shot(mode+'-page');
          if(slow&&day===9){
            await tap('#journal');await shot('story-journal');await tap('[data-tab="photos"]');await tap('[data-view]');
            await wait('#download');await p.waitForFunction(()=>document.querySelector('#status').hidden);await click('#leave');await tap('#dismiss');
          }
          await tap('#tomorrow');
        }
        await wait('#seal');if(mob||slow)await shot(mode+'-seal');
        if(slow||mob){
          await click('#musicRoom');await wait('#listen');
          check(await p.locator('#library .waiting').count()===0,'All eight sounds');
          await click('#suggestMix');await p.fill('#piece','雨天的明远湖');
          await click('[data-slotid="5"]');await click('[data-clip="loom"]');
          await click('[data-slotid="2"]');await click('#erase');
          await click('#listen');await p.waitForFunction(()=>document.querySelector('#listen').textContent==='停止');
          await shot(mode+'-studio');
          await click('#showKeys');check(!await p.isVisible('.studio'),'Full artwork');
          await click('#showKeys');await click('#listen');
          if(slow){
            const download=p.waitForEvent('download');
            await click('#wave');await (await download).saveAs('studio.wav');
          }
          await click('#leaveStudio');await p.reload();await click('#resume');
          await wait('#seal');
          const tape=(await state()).tape;
          check(tape.title==='雨天的明远湖'&&tape.track[5]==='loom'&&!tape.track[2],'Tape on reload');
        }
        const wanted=other?['wait','inside']:['date','zine','pals','letter','duet'];
        const len=mode==='long'||mob||winter?1:wanted.length;
        for(let i=0;i<len;i++){
          if(i>0){await tap('#retry');await tap('#yes');await wait('#seal')}
          await tap('[data-pick="1"]');await p.fill('#note','记得带上那本绿皮书。');await tap('#seal');
          for(let k=0;k<18 && !(await p.isVisible('[data-opt]'));k++)await tap('.textpaper');
          await wait('[data-opt]');
          if(!i&&(mob||slow))await shot(mode+'-winter');
          if(slow||mob)check(await p.locator('[data-opt="4"]').isVisible(),'Fifth option');
          await click('[data-opt="'+i+'"]');
          if(i===4){await p.waitForTimeout(460);await tap('.textpaper');await tap('.textpaper');await shot('duet')}
          await flow();
          await wait('#free');
          check((await state()).ending===wanted[i],'Ending '+wanted[i]);
          if(i===0&&(mob||slow))await shot(mode+'-end');
          await click('#letter');
          if(i===0&&(slow||mob)){
            await shot(mode+'-reply');
            check((await p.textContent('.replyletter')).includes('这朵花在第三个下午开的'),'Gift mentioned in letter');
            if(slow){
              const letter=p.waitForEvent('download');
              await click('#takeLetter');await (await letter).saveAs('letter.txt');
            }
          }
          await click('#foldLetter');
          if(i===4)await shot('duet-end');
        }
        if(winter){
          const readThrough=async (option=0,stop=false)=>p.evaluate(({option,stop})=>{
            for(let i=0;i<90;i++){
              const s=JA.s;
              if(!JA.valid(JSON.parse(localStorage.getItem('ja.1.auto'))))throw Error('Invalid save at '+[s.phase,s.winter.ep,s.line,s.reply].join('/'));
              if(s.phase!=='serial')return s.phase;
              const b=document.querySelector('[data-opt="'+option+'"]');
              if(b&&stop)return 'choice';
              (b||document.querySelector('.textpaper')).click();
            }
            throw Error('chapter never ended');
          },{option,stop});
          const book=async()=>{await wait('#episode');await tap('#episode')};
          const goBack=async i=>{await click('#chapterList');await tap('[data-ep="'+i+'"]');await tap('#yes')};
          const hear=async()=>{
            await click('#audition');await p.waitForFunction(()=>!!document.querySelector('.turning'));
            await click('#audition');check(!(await p.isVisible('.turning')),'Transport stop');
          };
          await click('#winter');await wait('#episode');await shot('episodes');
          await resize(390,844);await shot('episodes-phone');await click('#episode');
          await readThrough(0,true);await shot('radio-phone');
          await resize(1366,768);await shot('radio-choice');
          await click('[data-opt="0"]');await p.reload();await click('#resume');
          check(!!(await state()).reply,'Resume reply on episode 1');
          check(await readThrough()==='season','Episode 1');await book();
          check(await readThrough()==='pairs','Sound game opens');
          await click('#hearClip');await p.waitForFunction(()=>!!document.querySelector('.turning'));
          await click('#caption');await shot('pairs');
          const roll=(await state()).winter.roll;
          await click('[data-loc="'+roll[1]+'"]');
          await click('[data-loc="'+roll[0]+'"]');
          await p.reload();await click('#resume');await resize(390,844);await shot('pairs-phone');
          check((await state()).winter.matched===1,'Keep matching progress');
          for(const loc of roll.slice(1)){await click('#caption');await click('[data-loc="'+loc+'"]');await click('#nextClip')}
          check(await readThrough(2)==='season','Episode 2');await book();
          check(await readThrough(2)==='season','Episode 3');await book();
          check(await readThrough(1)==='splice','Episode 4');
          await click('[data-cut="2"]');await click('[data-cut="0"]');
          check(await p.isDisabled('#acceptCut'),'Silent lead rejected');
          await click('[data-cut="0"]');await click('[data-cut="1"]');
          await p.locator('#pauseLength').evaluate(b=>{b.value=4;b.dispatchEvent(new Event('input'))});
          await p.reload();await click('#resume');await wait('#timeline');
          check((await state()).winter.cuts[1]==='gap'&&(await state()).winter.gap===4,'Arrangement persisted');
          await shot('splice-phone');await resize(1366,768);await shot('splice');await hear();
          const wave=p.waitForEvent('download');await click('#toWave');await (await wave).saveAs('broadcast.wav');
          await click('#acceptCut');check(await readThrough()==='season','Episode 4 resumes');
          await book();check(await readThrough()==='season','Episode 5');
          await book();await readThrough(0,true);await shot('farewell');
          check(await readThrough()==='coda','Episode 6');
          await wait('#chapterList');await shot('coda');await hear();
          await resize(390,844);await shot('coda-phone');await resize(1366,768);
          for(const i of [1,2]){
            await goBack(4);await click('#skipRead');
            check(await p.isVisible('[data-opt]'),'Skip stops at choice');
            await click('[data-opt="'+i+'"]');await next();
            check(!await p.isVisible('#skipRead'),'Never skip unseen branch');
            await readThrough(i);await book();await readThrough(i);
            check(await p.isVisible('#chapterList'),'New ending '+i);
          }
          await goBack(3);await readThrough(1);
          await p.locator('#pauseLength').evaluate(b=>{b.value=1;b.dispatchEvent(new Event('input'))});
          await tap('#acceptCut');await readThrough();await book();await readThrough();await book();await readThrough();
          const volumes=await p.evaluate(()=>Object.keys(JA.meta.volumes).sort().join());
          check(volumes==='field,home,live,voices','All four winter endings');
          check(await p.evaluate(()=>!JA.valid({...JA.s,winter:{...JA.s.winter,cuts:[null]}})),'Check winter imports');
          await click('#openSpring');await wait('#sprNext');
          check(!(await state()).spring.start&&(await state()).winter.ep===6,'Continue from the December broadcast');
          await click('#returnWinter');await wait('#freeAgain');
          await click('#freeAgain');await click('#journal');await click('#winterBook');
          await tap('[data-ep="0"]');await tap('#yes');await readThrough(1);await book();await readThrough();
          await click('#herTurn');await readThrough();await click('#backFall');await wait('#world');
          check((await state()).free&&(await state()).winter.ep===2,'Free walk keeps progress');
          await click('#journal');await click('[data-tab="back"]');await tap('[data-rewind="13"]');await click('#yes');
          check(!(await state()).winter&&(await state()).phase==='seal','Reset season with letter rewind');
          await click('#menu');await click('#m4');await click('#endtab');await shot('all-ends');
          check(await p.locator('.ends details').count()===21,'Full ending gallery');
          check(!errors.length&&!requests.length,'Offline winter');
          return {status:'PASS',checks:checks.length,volumes};
        }
        await click('#free');await wait('#world');await tap('#spots');await tap('[data-go="book"]');await wait('#join');
        await tap('#join');await flow();await tap('#helpme');await tap('#yes');await flow();await tap('#tomorrow');
        check((await state()).pages.length===13,'Postscript day');
        await tap('#menu');await tap('#m1');await tap('[data-slot="1"]');await tap('#yes');
        check((await state()).pages.length===0,'Manual load');
        check(!errors.length&&!requests.length,'No external requests or exceptions');
        return {status:'PASS',checks:checks.length,ends:wanted.slice(0,len)};
      }
    }
    await click('[data-id="bridge"]');await wait('#join');await shot('arrival');await click('#join');
    for(let i=0;i<3;i++)await next();
    await wait('#begin');await shot('leaves');
    await click('#return');await click('#yes');
    await click('#camera');await wait('#shutter:enabled');await shot('camera');
    await click('#inFrame');await wait('#shutter:enabled');
    for(let i=0;i<4;i++)await click('#gesture');
    await click('#side');await click('#distance');await wait('#shutter:enabled');
    await shot('portrait');
    await click('#shutter');await wait('#keep');await shot('print');await click('#keep');
    await p.reload();await click('#resume');
    await wait('#world');check((await state()).photos.length===1,'Photo survives reload');
    await click('#journal');await click('[data-tab="photos"]');await click('[data-view]');
    await wait('#download:enabled');await shot('saved-photo');
    const savePhoto=p.waitForEvent('download');await click('#download');
    await (await savePhoto).saveAs('snapshot.jpg');
    await click('#leave');await click('#dismiss');
    check((await state()).photos[0].model===4,'Portrait saved');
    await resize(390,844);await shot('map-phone');await click('#spots');await shot('sites-phone');
    check(!errors.length&&!requests.length,'Offline with no errors');
    return {status:'PASS',checks};
  }catch(e){
    await shot('issue-'+mode).catch(()=>{});
    return {status:'FAIL',url:p.url(),error:String(e).slice(0,500),detail:errors.slice(0,3),requests:requests.length,checks};
  }finally{await ctx.close()}
};
const mode=process.argv[2]||'quick';
const url=pathToFileURL(path.resolve(__dirname,'../index.html')).href;
const serialized=driver.toString().replace("'__FILE__'",JSON.stringify(url)).replace("'__MODE__'",JSON.stringify(mode));
inBrowser(serialized,'slowletter').catch(e=>{console.error(e.stdout||e.message);process.exitCode=1});
