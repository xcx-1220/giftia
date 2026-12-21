// Optional visual check against the exact synthetic studio snapshots exported by
// harness/verify_living.py --sample. Does not create or send studio mutations.
'use strict';
const {inBrowser} = require('./verify_eighth_browser');
const {existsSync} = require('node:fs');
const path = require('node:path');

const browser = async page => {
  const base='__ORIGIN__';
  const screens=[],checks=[],errors=[];
  const verify=(ok,note)=>{if(!ok)throw Error(note);checks.push(note);};
  async function review(mobile) {
    const c=await page.context().browser().newContext({
      viewport:mobile?{width:390,height:844}:{width:1366,height:850},
      isMobile:mobile,hasTouch:mobile,deviceScaleFactor:mobile?2:1,
      serviceWorkers:'block',timezoneId:'Asia/Shanghai',
    });
    await c.grantPermissions([],{origin:base});
    const p=await c.newPage();
    p.setDefaultTimeout(6500);
    p.on('pageerror',e=>errors.push(e.message));
    p.on('console',m=>{if(m.type()==='error' && !m.text().includes('Failed to load resource')) errors.push(m.text());});
    let suffix='-gift';
    await c.route('**/*',route=>{
      const req=route.request(),url=req.url();
      if (!url.startsWith(base+'/') || req.method()!=='GET') {
        errors.push('unexpected write or external call');return route.abort();
      }
      if (!url.startsWith(base+'/api/web/'))return route.continue();
      const name=url.split('/').pop();
      if (name==='state')return route.fulfill({json:{role:'搭档',conversation:'tenth-fixture',items:[]}});
      if (name==='books')return route.fulfill({json:{books:[]}});
      if (!['room','studio'].includes(name)) {errors.push('unexpected call '+name);return route.abort();}
      return route.fulfill({path:'../../../harness/.stage1/tenth-20261221/projects-ui/'+name+suffix+'.json',
        contentType:'application/json'});
    });
    const first=sel=>p.locator(sel).first();
    const press=locator=>mobile?locator.tap():locator.click();
    const click=sel=>press(first(sel));
    const see=sel=>first(sel).waitFor();
    const button=name=>press(p.getByRole('button',{name,exact:true}).first());
    const position=(sel,block='start')=>first(sel).evaluate((e,b)=>e.scrollIntoView({block:b}),block);
    const viewport=(width,height)=>p.setViewportSize({width,height});
    const snap=async name=>{
      const label='life-'+name+(mobile?'':'-desktop');
      const fits=await p.evaluate(()=>{
        const screen=document.documentElement,r=document.getElementById('reader');
        if(screen.scrollWidth>innerWidth+1 || screen.scrollHeight>innerHeight+1)return false;
        if(!r.open)return document.getElementById('composer').getBoundingClientRect().bottom<=innerHeight+1;
        if(r.scrollWidth>r.clientWidth+1 || r.getBoundingClientRect().bottom>innerHeight+1)return false;
        return [...r.querySelectorAll('button')].every(b=>{
          const box=b.getBoundingClientRect();
          return !box.width || box.left>=-1 && box.right<=innerWidth+1 && b.scrollWidth<=b.clientWidth+2;
        });
      });
      verify(fits,label+' does not overflow');
      if(!mobile)await p.mouse.move(1,1);
      else await p.waitForTimeout(210); // Let the touch highlight fade.
      await p.screenshot({path:label+'.png'});
      screens.push(label);
    };
    const visitProject=async title=>{
      const link=p.locator('.project-link').filter({hasText:title}).first();
      if(!await link.isVisible())await click('details:has(.project-more) > summary');
      await press(link);await see('.work-gallery');
    };
    const go=async part=>{
      suffix=part;
      await p.goto(base);await click('#open-room');await see('#room[data-painted=true] #window-art[data-active=true]');
      await see('#room-project');
    };
    try {
      await p.clock.setFixedTime(new Date('2027-04-18T15:22:00+08:00'));
      await go('-gift');
      await see('#book-keepsake[data-variant=gift]');
      await p.waitForFunction(()=>document.getElementById('head-rig').getAttribute('transform')?.includes('6.5)'));
      await snap('window');
      if(!mobile) {
        await click('#room-focus');await snap('companion');await click('#room-leave');
      }
      await click('#room-project');await see('.duet-letter[open] .woven-cloth');
      verify(await p.locator('.duet-samples').count()===1 && await p.locator('.duet-letter .work-draft').count()===1,
        'the gift stays separate from the one actual joint version');
      await position('.duet-letter');await snap('keepsake');
      verify(!await p.evaluate(()=>XiyinWorkshop.playing()),'gift view never starts music');
      await position('.duet-story');await snap('woven');
      await click('.duet-changes');
      verify(await p.locator('.duet-samples .changed-thread').count()===8 &&
        await p.locator('.duet-samples .changed-thread[cy="5"]').count()===0,'four changed colours per sample; the retained row stays intact');
      await position('.duet-changes');await snap('colors');
      await click('.duet-changes');
      verify(!await p.locator('.changed-thread').count(),'hiding changed colours restores the two unmarked swatches');
      if(mobile) {
        await p.emulateMedia({colorScheme:'dark'});await viewport(320,568);
        await position('.duet-samples','center');await snap('woven-320');
        await viewport(390,844);await p.emulateMedia({colorScheme:'light'});
      }
      await button('关闭书架');
      await go('');
      await click('#room-bookmark');await see('.reading-pair');
      await first('#reader').evaluate(e=>e.scrollTop=0);
      verify((await first('.study-title').innerText()).includes('风从铅字盒里来'),'long-form title from actual bookmark');
      await snap('progress');
      await button('上次聊到第 2 页');await see('.exchange-note');
      await position('.exchange','center');await snap('talk');
      await first('.pair-jump').selectOption('1');await snap('read');
      await first('.pair-jump').selectOption('3');await see('.exchange-topics');await position('.exchange','center');
      await snap('talk-angles');
      await first('.pair-jump').selectOption('5');
      verify(!await first('.exchange-topics').isVisible() && await first('.mark-reading').isVisible(),
        'unread page does not offer discussion');
      if(mobile) {
        await viewport(320,568);await snap('read-320');
        await viewport(740,360);await snap('read-landscape');
        verify(await first('.sheet-body').evaluate(e=> {
          const bottom=e.closest('dialog').getBoundingClientRect().bottom;
          return (bottom-e.getBoundingClientRect().top)/parseFloat(getComputedStyle(e).lineHeight)>=5;
        }),'short landscape page shows at least five lines of the text');
        await viewport(390,844);
      }
      await button('‹ 回到这篇');await button('‹ 回到书房');await snap('index');
      await visitProject('松绿的镜面');
      verify(await first('.duet-letter').isVisible() && !await p.locator('.duet-letter[open],.keepsake .work-draft').count() &&
        await p.locator('.duet-samples .woven-cloth').count()===2,'ordinary project view leaves the additional piece folded');
      await button('‹ 回到书房');
      await visitProject('两行音符以后');await see('.duet-story');
      await position('.duet-story');await snap('duo');
      const measures = first('.duet-focus select');
      verify(await measures.inputValue()==='3' && (await measures.locator('option').allTextContents()).join().includes('改过的第 5 小节'),
        'original third bar retained, fifth changed');
      await measures.selectOption('5');
      verify(await p.locator('.duet-samples .spot-marker[x="256"]').count()===2 &&
        !await p.evaluate(()=>XiyinWorkshop.playing()),'fifth bar selected for both performances without autoplay');
      await position('.duet-focus','start');await snap('bars');
      await measures.selectOption('3');
      if (!mobile) {
        verify(await first('.duet-samples').evaluate(e=> {
          const [a,b]=[...e.children].map(c=>c.getBoundingClientRect());
          return Math.abs(a.top-b.top)<1 && a.right<b.left;
        }),'desktop places the two scores side by side');
        await position('.duet-samples');await snap('comparison');
      }
      verify((await first('.duet-pick').innerText()).includes('初稿'),'different aesthetic choice has its own provenance');
      await click('details:has(.duet-favorite) summary');await see('.duet-favorite .melody-roll');
      await position('.duet-favorite','center');await snap('favorite');
      verify(await p.locator('.duet-story .melody-excerpt:visible').count()===3 &&
        !await p.evaluate(()=>XiyinWorkshop.playing()),'the selected, shared and favourite bars can be auditioned separately');
      if(mobile) {
        await viewport(320,568);await position('.duet-samples','start');await snap('duo-320');
        await viewport(390,844);
      }
      await button('‹ 回到书房');await visitProject('从第五列猜');
      await click('.duet-changes');
      verify(await p.locator('.puzzle-clue.changed-clue').count()===4 && !await p.locator('.puzzle-cell.changed-clue').count(),
        'only the two changed clues are highlighted, not their answers');
      await position('.duet-changes','start');await snap('puzzle');
      verify(!await p.locator('.puzzle-answer').count() && await p.locator('.duet-story .puzzle-clue.spot-row').count()===2,
        'real nonogram stays playable without the answer');
      await button('关闭书架');
      if(mobile) {
        await go('-pending');await click('#room-project');await see('.duet-story');
        await position('.duet-story');await snap('pending');
        verify(!await p.locator('.duet-letter,.duet-samples').count(),'no fabricated result in pending branch');
      }
    } catch(e) {
      await p.screenshot({path:'life-failure.png'}).catch(()=>{});
      throw Error(JSON.stringify({message:e.message.slice(0,620),last:checks.at(-1),errors:errors.slice(0,2)}));
    } finally {await c.close();}
  }
  await review(true);await review(false);
  verify(!errors.length,'no errors under CSP: '+errors.join('/'));
  return {status:'PASS',checks:checks.length,screens};
};
if(!existsSync(path.join(__dirname,'.stage1/tenth-20261221/projects-ui/studio.json'))) {
  throw Error('先从项目目录运行 python -B harness/verify_living.py --sample，生成隔离书房快照。');
}
inBrowser(browser,'tenth').catch(error=>{console.error(error.stdout || error.message);process.exitCode=1;});
