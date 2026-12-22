// Compare a fixed scene in phase 11 and phase 12. Each pair uses the same
// archived illustration and two local, synthetic replies. No remote requests.
// node harness/verify_twelfth_cost.js [phone|desktop]
'use strict';
const {inBrowser} = require('./verify_eighth_browser');
const {gzipSync} = require('node:zlib');
const fs = require('node:fs');
const path = require('node:path');
const browser = async page => {
  const base='__ORIGIN__',sources=__FILES__,room=__ROOM__,viewports=__VIEWS__;
  const checks=[],runs=[],errors=[];
  const check=(ok,name)=>{if(!ok)throw Error(name);checks.push(name);};
  const skip=new Set(['/icons/icon-192.png','/icons/icon-512.png','/manifest.json','/favicon.ico']);
  const scene=async (version,width,height,take)=>{
    const c=await page.context().browser().newContext({viewport:{width,height},deviceScaleFactor:1,
      isMobile:width<600,hasTouch:width<600,serviceWorkers:'block'});
    await c.grantPermissions([],{origin:base});
    const state={role:'搭档',conversation:'cost-example',studioRevision:room.revision,items:[]};
    const p=await c.newPage();
    const diagnostics=await c.newCDPSession(p);
    const heap=async()=>{
      const data=await diagnostics.send('Runtime.getHeapUsage').catch(()=>null);
      if(!data)return null;
      return {used:data.usedSize,allocated:data.totalSize};
    };
    p.setDefaultTimeout(6000);
    p.on('pageerror',e=>errors.push(e.message));
    await c.route('**/*',async route=>{
      const req=route.request(),url=req.url();
      if(!url.startsWith(base+'/')){errors.push('network');return route.abort();}
      const file=url.slice(base.length);
      if(file==='/api/web/turns' && req.method()==='POST'){
        const {text,requestId}=req.postDataJSON();
        await p.waitForTimeout(285);
        state.items.push({id:requestId,kind:'turn',text,reply:'嗯？',status:'ready',
          presence:{expression:'curious',gesture:'tilt'},citations:[]});
        return route.fulfill({json:{}});
      }
      if(req.method()!=='GET'){errors.push(file);return route.abort();}
      if(file==='/api/web/state')return route.fulfill({json:state}).catch(()=>{});
      if(file==='/api/web/room')return route.fulfill({json:room});
      if(skip.has(file))return route.fulfill({status:404});
      const entry=sources[version][file];
      if(!entry){errors.push('unexpected '+file);return route.abort();}
      return route.fulfill({path:entry.path,contentType:entry.type,headers:{
        'Cache-Control':'no-store',
        'Content-Security-Policy':"default-src 'self'; script-src 'self'; style-src 'self'; media-src 'self' blob:; object-src 'none'; frame-ancestors 'none'",
      }});
    });
    await p.addInitScript(()=>{
      const get=id=>document.getElementById(id);
      const raf=window.requestAnimationFrame.bind(window);
      const stats=window.windowCost={calls:[],gaps:[],still:0};
      window.requestAnimationFrame=callback=>{
        if(callback.name!=='frame')return raf(callback);
        return raf(now=>{
          const at=performance.now();
          callback(now);
          if(stats.active)stats.calls.push(performance.now()-at);
          if(stats.paused)stats.still++;
        });
      };
      document.addEventListener('click',event=>{
        if(event.target.closest('#open-room'))stats.click=performance.now();
      },true);
      document.addEventListener('DOMContentLoaded',()=>{
        new MutationObserver(()=>{
          if(!stats.open && get('window-art').dataset.active==='true')stats.open=performance.now();
        }).observe(get('window-art'),{attributes:true,attributeFilter:['data-active']});
        new MutationObserver(()=>{
          if(!stats.ready && !get('open-room').hidden)stats.ready=performance.now();
        }).observe(get('open-room'),{attributes:true,attributeFilter:['hidden']});
      });
    });
    try{
      await p.goto(base);
      await p.locator('#open-room').waitFor();
      const closedHeap=await heap();
      await p.locator('#open-room').click();
      await p.locator('#window-art[data-active=true]').waitFor();
      // Sample the browser's own frame timestamps independently of the
      // drawing callbacks. Do not take screenshots while measuring.
      const result=await p.evaluate(async()=>{
        const t=windowCost;
        const frame=()=>new Promise(ready=>requestAnimationFrame(ready));
        const start=await frame();
        let last=start,request=0;
        t.active=true;
        while(last-start<5100){
          if(request<2 && last-start>1800+request*1050){
            document.getElementById('message').value=request++?'我还在这儿呢。':'汐音？';
            document.getElementById('composer').requestSubmit();
          }
          const now=await frame();
          t.gaps.push(now-last);
          last=now;
        }
        t.active=false;
        const round=value=>Math.round(value*100)/100;
        const p95=data=>round([...data].sort((a,b)=>a-b)[Math.ceil(data.length*.95)-1]);
        const art=document.getElementById('window-art');
        return {readyMs:round(t.ready),openToRigMs:round(t.open-t.click),spanMs:round(last-start),
          callbacks:t.calls.length,callbackTotalMs:round(t.calls.reduce((a,b)=>a+b,0)),callbackP95Ms:p95(t.calls),
          intervalP95Ms:p95(t.gaps),intervals:t.gaps.length,gapsOver50Ms:t.gaps.filter(n=>n>50).length,
          artNodes:art.querySelectorAll('*').length,pose:art.dataset.book||'previous'};
      });
      const openHeap=await heap();
      if(take)await p.locator('#room').screenshot({path:version+'-'+width+'.png'});
      await p.locator('#room-still').click();
      await p.locator('#room[data-still=true]').waitFor();
      const still=await p.evaluate(async()=>{
        windowCost.paused=true;
        await new Promise(resolve=>setTimeout(resolve,750));
        return {callbacks:windowCost.still,animations:document.getElementById('room').getAnimations({subtree:true}).length};
      });
      if(take && version==='after')await p.locator('#room').screenshot({path:'still-'+width+'.png'});
      check(result.readyMs>0 && result.openToRigMs>0 && result.callbacks>0 && !still.callbacks && !still.animations &&
        state.items.length===2 && (version==='before'||result.pose==='supported'),
        version+' '+width+' two calls, matching book, fully static');
      runs.push({version,width,height,...result,closedHeap,openHeap,still});
    }finally{await c.close();}
  };
  for(const [w,h] of viewports){
    for(const [i,version] of ['before','after','after','before'].entries())await scene(version,w,h,i<2);
  }
  const oldStudy=__STUDY__;
  let study;
  // Original programmatic geometry. Its own vector counterpart shares the
  // camera and art direction. It is a separate control, never an avatar swap.
  if(oldStudy && viewports.some(([w])=>w>600)){
    const c=await page.context().browser().newContext({viewport:{width:390,height:844},deviceScaleFactor:1,
      isMobile:true,hasTouch:true,serviceWorkers:'block'});
    try{
      await c.route('**/*',route=>route.request().url()===base+'/study'?
        route.fulfill({path:oldStudy,contentType:'text/html'}):route.abort());
      const p=await c.newPage();
      await p.goto(base+'/study');
      study=await p.evaluate(()=>runStudy(60));
      if(study?.list){
        for(const key of ['flat','solid']){
          await p.locator('#'+key).tap();await p.locator('#look').tap();await p.waitForTimeout(510);
          await p.screenshot({path:'legacy-'+key+'.png'});
          await p.locator('#look').tap();
        }
      }
    }finally{await c.close();}
  }
  if(errors.length)throw Error(errors.join(','));
  return {status:'PASS',checks,sizes:__SIZES__,runs,study};
};
const lab=path.resolve(__dirname,'.stage1/twelfth-20261222');
const previous=path.join(lab,'base/harness/web');
const files={},sizes={};
const mime={'.js':'text/javascript','.html':'text/html','.css':'text/css','.webp':'image/webp'};
for(const [direction,folder] of Object.entries({before:previous,after:path.join(__dirname,'web')})){
  const paths=files[direction]={};
  let bytes=0,gzipBytes=0;
  for(const file of fs.readdirSync(folder)){
    const type=mime[path.extname(file)];
    if(!type)continue;
    const where=path.join(folder,file);
    paths[file==='index.html'?'/':'/'+file]={path:where,type};
    if(type==='image/webp')continue;
    const data=Buffer.from(fs.readFileSync(where,'utf8').replaceAll('\r\n','\n'));
    bytes+=data.length;gzipBytes+=gzipSync(data).length;
  }
  sizes[direction]={bytes,gzipBytes};
}
const trial=[path.join(lab,'room-study.html'),path.join(lab,'../eleventh-20261221/room-study.html')].find(file=>fs.existsSync(file));
const room=JSON.parse(fs.readFileSync(path.join(lab,'projects-ui/room.json'),'utf8'));
Object.assign(room.desk,{activity:'read',label:'看书',object:'ticket',season:'spring'});
const viewports={phone:[[390,844]],desktop:[[1366,850]],both:[[390,844],[1366,850]]};
const profile=process.argv[2]||'both';
if(!Object.hasOwn(viewports,profile))throw Error('choose phone, desktop or both');
const source=browser.toString().replace('__FILES__',()=>JSON.stringify(files)).replace('__ROOM__',()=>JSON.stringify(room))
  .replace('__VIEWS__',()=>JSON.stringify(viewports[profile])).replace('__SIZES__',()=>JSON.stringify(sizes))
  .replace('__STUDY__',()=>JSON.stringify(trial||null));
inBrowser(source,'twelfth-cost-'+profile).catch(e=>{console.error(e.stdout || e.message);process.exitCode=1;});
