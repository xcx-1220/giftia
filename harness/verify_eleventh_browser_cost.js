// Compare the archived phase-10 client and this client, using the same
// isolated Edge, foreground scene and synthetic day. No live server required.
'use strict';
const {inBrowser} = require('./verify_eighth_browser');
const path = require('node:path');
const fs = require('node:fs');
const {gzipSync} = require('node:zlib');

const browser = async page => {
  const base = '__ORIGIN__';
  const sources = __SOURCES__;
  const room = __SAMPLE__;
  const skipped = new Set(['/icons/icon-192.png','/icons/icon-512.png','/manifest.json']);
  const errors = [], runs = [];
  const check=(ok,note)=>{if(!ok)throw Error(note);};
  async function measure(name,width,height) {
    const c = await page.context().browser().newContext({viewport:{width,height},
      isMobile:width<600,hasTouch:width<600,deviceScaleFactor:1,serviceWorkers:'block'});
    await c.grantPermissions([],{origin:base});
    const p=await c.newPage();
    p.setDefaultTimeout(6800);
    p.on('pageerror',e=>errors.push(e.message));
    const data = {...room};
    if(name==='before') for(const key of ['shelf','trail','keepsake','keepsakesEnabled'])delete data[key];
    let writes = 0;
    await c.route('**/*',route=>{
      const url=route.request().url();
      if (!url.startsWith(base+'/') || route.request().method()!=='GET') {
        writes++;return route.abort();
      }
      const file=url.slice(base.length);
      if (file==='/api/web/state') return route.fulfill({json:{
        role:'搭档',conversation:'cost-example',items:[],studioRevision:data.revision,
      }});
      if (file==='/api/web/room')return route.fulfill({json:data});
      if(skipped.has(file))return route.fulfill({status:404});
      const item=sources[name][file];
      if(!item) {errors.push('unexpected resource '+file);return route.abort();}
      return route.fulfill({path:item.path,contentType:item.type,headers:{
        'Cache-Control':'no-store',
        'Content-Security-Policy':"default-src 'self'; script-src 'self'; style-src 'self'; media-src 'self' blob:; object-src 'none'; frame-ancestors 'none'",
      }});
    });
    await p.addInitScript(()=>{
      const stats=window.sceneCost={draw:[],still:[],waiting:false,open:0,painted:0};
      const request=window.requestAnimationFrame.bind(window);
      window.requestAnimationFrame=callback=>{
        if(callback.name!=='frame')return request(callback);
        return request(now=>{
          const start=performance.now();
          callback(now);
          if(stats.measuring)stats.draw.push(performance.now()-start);
          if(stats.waiting)stats.still.push(performance.now()-start);
        });
      };
      document.addEventListener('click',event=>{
        if(event.target.closest('#open-room'))stats.open=performance.now();
        if(event.target.closest('#room-visit')) {
          const start=performance.now();
          request(()=>request(()=>{
            if(document.querySelector('#at-desk .folio'))stats.interior=performance.now()-start;
          }));
        }
      },true);
      document.addEventListener('DOMContentLoaded',()=>{
        new MutationObserver(()=>{
          if(!stats.painted && document.getElementById('window-art').dataset.active==='true') {
            stats.painted=performance.now();
          }
        }).observe(document.getElementById('window-art'),{attributes:true,attributeFilter:['data-active']});
        new MutationObserver(()=>{
          if(!stats.ready && !document.getElementById('open-room').hidden)stats.ready=performance.now();
        }).observe(document.getElementById('open-room'),{attributes:true,attributeFilter:['hidden']});
      });
    });
    try {
      await p.goto(base);
      await p.locator('#open-room').click();
      await p.locator('#window-art[data-active=true]').waitFor();
      // Count wall times for the animation callback only. Independent RAF
      // samples include rendering delays but are not a hardware frame meter.
      const result=await p.evaluate(async()=>{
        const t=window.sceneCost;
        const frame=()=>new Promise(ok=>requestAnimationFrame(ok));
        const start=await frame();
        let last=start;
        const gaps=[];
        t.measuring=true;
        while(last-start<4300) {
          const now=await frame();
          gaps.push(now-last);last=now;
        }
        t.measuring=false;
        const round=v=>Math.round(v*100)/100;
        const p95=data=>round([...data].sort((a,b)=>a-b)[Math.ceil(data.length*.95)-1]);
        return {readyMs:round(t.ready),openToRigMs:round(t.painted-t.open),
          intervalMs:round(last-start),animationCalls:t.draw.length,
          frameCallbackP95Ms:p95(t.draw),totalCallbackMs:round(t.draw.reduce((a,b)=>a+b,0)),
          vsyncSamples:gaps.length,vsyncP95Ms:p95(gaps),longGaps:gaps.filter(g=>g>50).length};
      });
      if(name==='after') {
        await p.locator('#room-visit').click();
        await p.waitForFunction(()=>window.sceneCost.interior>0);
        result.deskTwoFramesMs=await p.evaluate(()=>Math.round(window.sceneCost.interior*100)/100);
        await p.locator('#place-shelf').click();
        await p.locator('.shelf-folio').waitFor();
        await p.locator('#place-frame').click();
        await p.locator('.brass-plate').waitFor();
      }
      await p.locator('#room-still').click();
      await p.locator('#room[data-still=true]').waitFor();
      const rest=await p.evaluate(async()=>{
        window.sceneCost.waiting=true;
        await new Promise(ok=>setTimeout(ok,950));
        return {animationCalls:sceneCost.still.length,activeCSS:document.getElementById('room').getAnimations({subtree:true}).length};
      });
      check(!writes && result.animationCalls>0 && result.readyMs>0 && result.openToRigMs>0 &&
        !rest.animationCalls && !rest.activeCSS,'measurable run and idle release '+JSON.stringify({writes,result,rest}));
      runs.push({name,width,height,...result,rest});
    } finally {
      await c.close();
    }
  }
  for(const [width,height] of [[390,844],[1366,850]]) {
    for(const name of ['before','after','after','before'])await measure(name,width,height);
  }
  check(!errors.length,errors.join('; '));
  // The old programmatic bust and old vector figure share the same camera,
  // unlike the current painted portrait. Keep their timings separate.
  let study=null;
  const previousStudy=__STUDY__;
  if(previousStudy) {
    const c=await page.context().browser().newContext({viewport:{width:390,height:844},
      isMobile:true,hasTouch:true,deviceScaleFactor:1,serviceWorkers:'block'});
    try {
      await c.route('**/*',route=>route.request().url()===base+'/study'?
        route.fulfill({path:previousStudy,contentType:'text/html'}):route.abort());
      const p=await c.newPage();
      await p.goto(base+'/study');
      study=await p.evaluate(()=>runStudy(60));
      if(study?.list) {
        await p.locator('#solid').tap();
        await p.locator('#look').tap();
        await p.waitForTimeout(480);
        await p.screenshot({path:'legacy-bust.png'});
      }
    } finally {await c.close();}
  }
  return {status:'PASS',sizes:__SIZES__,runs,study};
};
const lab = path.resolve(__dirname,'.stage1/eleventh-20261221');
const previous = path.join(lab,'base/harness/web');
const sample = path.join(lab,'projects-ui/room.json');
if (!fs.existsSync(path.join(previous,'chat.js')) || !fs.existsSync(sample)) {
  throw Error('需要隔离目录下的第十阶段网页归档和 verify_studio_11.py --sample 样本');
}
const types={'.js':'text/javascript','.css':'text/css','.html':'text/html','.webp':'image/webp'};
const sources={},sizes={};
for (const [name,root] of Object.entries({before:previous,after:path.join(__dirname,'web')})) {
  const data = sources[name]={};
  let bytes=0,compressed=0;
  for(const file of fs.readdirSync(root)) {
    const type=types[path.extname(file)];
    if(!type)continue;
    const where=path.join(root,file);
    data[file==='index.html'?'/':'/'+file]={path:where,type};
    if(file.endsWith('.webp'))continue;
    // Line endings differ between the archive and the checkout.
    const body=Buffer.from(fs.readFileSync(where,'utf8').replaceAll('\r\n','\n'));
    bytes+=body.length;
    compressed+=gzipSync(body).length;
  }
  sizes[name]={clientTextBytes:bytes,individualGzipBytes:compressed};
}
const trial=path.join(lab,'room-study.html');
const script=browser.toString().replace('__SOURCES__',()=>JSON.stringify(sources))
  .replace('__STUDY__',()=>JSON.stringify(fs.existsSync(trial)?trial:null))
  .replace('__SIZES__',()=>JSON.stringify(sizes)).replace('__SAMPLE__',()=>fs.readFileSync(sample,'utf8'));
inBrowser(script,'eleventh-cost').catch(e=>{console.error(e.stdout||e.message);process.exitCode=1;});
