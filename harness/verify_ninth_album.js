// Check the published album, or an explicitly supplied local copy, in a disconnected Edge context.
'use strict';
const path = require('node:path');
const {pathToFileURL} = require('node:url');
const {inBrowser} = require('./verify_eighth_browser');

const browser = async page => {
  const ctx=await page.context().browser().newContext({
    serviceWorkers:'block',offline:true,viewport:{width:1280,height:926},deviceScaleFactor:1,
  });
  const p=await ctx.newPage(), errors=[], network=[];
  p.setDefaultTimeout(8500);
  p.on('pageerror',e=>errors.push(String(e)));
  p.on('request',r=>{if (/^https?:/.test(r.url()))network.push(r.method());});
  const check=(ok,label)=>{if(!ok)throw Error(label);};
  const click=sel=>p.locator(sel).first().click();
  const shot=name=>p.screenshot({path:'album-'+name+'.png'});
  try {
    await p.goto('__LOCAL_FILE__');
    await p.waitForSelector('.melody-play');
    check(await p.locator('#title').innerText()==='等第一拍回来','Featured timeline');
    check(await p.locator('.melody-roll').count()>=2,'Two drafts');
    await shot('desktop');
    await click('.melody-play');
    await p.waitForFunction(()=>document.querySelector('.melody-progress').value>0);
    await click('#tabs button');
    check(!await p.locator('.melody-play[aria-pressed=true]').count(),'Stopped when switching drafts');
    await click('.origin');
    check(await p.locator('.puzzle-cell').count()>=25,'Genuine source puzzle');
    await click('.puzzle-cell');
    check(await p.locator('.puzzle-cell[data-fill="1"]').count()===1,'Try a cell');
    await click('.puzzle-tools button:last-child');
    check(!await p.locator('.puzzle-cell[data-fill="1"]').count(),'Undo a cell');
    await click('#return button');
    check(await p.locator('#title').innerText()==='等第一拍回来','Back to the right notebook');
    await p.setViewportSize({width:390,height:844});await p.evaluate(()=>window.scrollTo(0,0));
    await shot('phone');
    await click('#filter button:nth-child(3)');
    if(await p.locator('.work-draft').count()===1&&await p.locator('#tabs button').count()>1)
      await click('#tabs button:last-child');
    await shot('weave');
    await p.setViewportSize({width:320,height:640});
    await click('#filter button:last-child');await shot('puzzle');
    await click('#filter button');
    const coverage=await p.evaluate(()=>{
      const q=s=>document.querySelector(s),all=s=>Array.from(document.querySelectorAll(s));
      const stats={entries:0,drafts:0,links:0,missing:0,overflow:0};
      for(let a=0;a<5;a++){
        all('#arms button')[a].click();
        const count=q('#mobile').options.length;
        for(let i=0;i<count;i++){
          q('#mobile').selectedIndex=i;
          q('#mobile').dispatchEvent(new Event('change'));
          stats.entries++;stats.links+=all('.origin').length;
          const n=all('#tabs button').length;
          for(let j=0;j<(n===1?1:n-1);j++){
            all('#tabs button')[j].click();
            if(!q('.work-draft .melody-roll, .work-draft .woven-cloth, .work-draft .number-weave'))stats.missing++;
            if(document.documentElement.scrollWidth>innerWidth+1)stats.overflow++;
            stats.drafts++;
          }
        }
      }
      return stats;
    });
    check(coverage.entries===115&&coverage.drafts===217&&coverage.links===167&&
      !coverage.missing&&!coverage.overflow,JSON.stringify(coverage));
    check(!network.length&&!errors.length,'Unexpected browser activity');
    return {status:'PASS',coverage,external:network.length,errors:errors.length};
  } catch(err){
    await shot('issue').catch(()=>{});
    throw Error(JSON.stringify({error:String(err).slice(0,250),errors:errors.slice(0,4)}));
  } finally {await ctx.close();}
};

const url=pathToFileURL(process.argv[2] ? path.resolve(process.argv[2]) :
  path.resolve(__dirname,'../docs/samples/ninth/album.html'));
const driver=browser.toString().replace("'__LOCAL_FILE__'",JSON.stringify(url.href));
inBrowser(driver,'ninth-album').catch(e=>{console.error(e.stdout||e.message);process.exitCode=1;});
