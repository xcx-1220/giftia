// node harness/verify_body12_load.js [eleven|twelve|still] [portrait|landscape] [--quick]
// Same real-time room events, private loopback context and foreground observer
// in all three runs. No speech, microphone, account, stored messages or writes.
'use strict';
const fs = require('node:fs');
const path = require('node:path');
const {gzipSync} = require('node:zlib');
const {inBrowser} = require('./verify_eighth_browser');

const [mode='twelve',view='portrait',test] = process.argv.slice(2);
if (!['eleven','twelve','still'].includes(mode) || !['portrait','landscape'].includes(view) ||
    test && test!=='--quick') throw Error('choose eleven|twelve|still and portrait|landscape');
const lab = path.resolve(__dirname,'.stage1/twelfth-20261222');
const folder = mode==='eleven' ? path.join(lab,'base/harness/web') : path.join(__dirname,'web');
const room = JSON.parse(fs.readFileSync(path.join(lab,'projects-ui/room.json'),'utf8'));
Object.assign(room.desk,{activity:'read',label:'看书',object:'ticket',season:'spring'});
const mime = {'.js':'text/javascript','.html':'text/html','.css':'text/css','.webp':'image/webp'};
const files = {};
for (const file of fs.readdirSync(folder)) {
  const type = mime[path.extname(file)];
  if (!type) continue;
  const source = path.join(folder,file), image = type==='image/webp';
  const data = fs.readFileSync(source);
  const compressed = image ? data.length : gzipSync(data.toString('utf8').replaceAll('\r\n','\n')).length;
  files[file==='index.html'?'/':'/'+file] = {source,type,bytes:data.length,compressed};
}
const config = {mode,view,cycles:test?1:9,cpuSlowdown:3,dpr:2,
  viewport:view==='portrait'?{width:390,height:844}:{width:844,height:390}};

const browser = async page => {
  const base='__ORIGIN__', {files,config,room}=__INPUT__;
  const {mode,viewport,dpr,cycles,cpuSlowdown}=config;
  const still=mode==='still';
  const browser=page.context().browser();
  const c=await browser.newContext({viewport,deviceScaleFactor:dpr,isMobile:true,hasTouch:true,serviceWorkers:'block'});
  const errors=[], requests=[], reads={state:0,room:0};
  const state={role:'搭档',conversation:'body12-load',items:[],studioRevision:room.revision};
  const check=(ok,note)=>{if (!ok) throw Error(note);};
  const round=n=>Math.round(n*100)/100;
  try {
    await c.grantPermissions([],{origin:base});
    const p=await c.newPage();
    p.setDefaultTimeout(9500);
    p.on('pageerror',e=>errors.push(e.message));
    await c.route('**/*',async route=>{
      const req=route.request(),url=req.url();
      if (!url.startsWith(base+'/') || req.method()!=='GET') {
        errors.push('external request or write');
        return route.abort();
      }
      const key=url.slice(base.length);
      if (key==='/api/web/state' || key==='/api/web/room') {
        const name=key.split('/').pop();
        reads[name]++;
        return route.fulfill({json:name==='state'?state:room}).catch(()=>{});
      }
      if (['/favicon.ico','/manifest.json','/icons/icon-192.png','/icons/icon-512.png'].includes(key))
        return route.fulfill({status:404});
      const entry=files[key];
      if (!entry) { errors.push(key); return route.abort(); }
      requests.push(key);
      return route.fulfill({path:entry.source,contentType:entry.type,headers:{
        'Cache-Control':'no-store',
        'Content-Security-Policy':"default-src 'self'; script-src 'self'; style-src 'self'; media-src 'self' blob:; object-src 'none'; frame-ancestors 'none'"
      }});
    });
    const client=await c.newCDPSession(p);
    await client.send('Emulation.setCPUThrottlingRate',{rate:cpuSlowdown});
    await client.send('Performance.enable');
    const counters=async()=>{
      const {metrics}=await client.send('Performance.getMetrics');
      const metric=Object.fromEntries(metrics.map(x=>[x.name,x.value]));
      const {usedSize,totalSize}=await client.send('Runtime.getHeapUsage');
      return {time:metric.Timestamp,task:metric.TaskDuration,script:metric.ScriptDuration,
        style:metric.RecalcStyleDuration,layout:metric.LayoutDuration,
        heap:{used:usedSize,allocated:totalSize,nodes:metric.Nodes,listeners:metric.JSEventListeners}};
    };
    await p.addInitScript(still=>{
      if (location.hostname!=='127.0.0.1') return;
      if (still) localStorage.setItem('xiyin-room-still','1');
      // Reproducible breathing, blinking and gaze paths. Browser scheduling
      // remains real. Do not use the host battery status in the comparison.
      let seed=1222;
      Math.random=()=>((seed=Math.imul(seed,1664525)+1013904223>>>0)/4294967296);
      Object.defineProperty(navigator,'getBattery',{value:async()=>Object.assign(new EventTarget(),{level:.8,charging:false})});
      const t=window.body12={calls:[],total:0};
      const raf=window.requestAnimationFrame.bind(window);
      window.requestAnimationFrame=callback=>callback.name!=='frame'?raf(callback):raf(now=>{
        const start=performance.now();
        callback(now);
        t.total++;
        if (t.active) t.calls.push(performance.now()-start);
      });
      document.addEventListener('click',e=>{
        if (e.target.closest('#open-room')) t.click=performance.now();
      },true);
      document.addEventListener('DOMContentLoaded',()=>{
        const get=id=>document.getElementById(id);
        new MutationObserver(()=>{
          if (!t.ready && !get('open-room').hidden) t.ready=performance.now();
        }).observe(get('open-room'),{attributes:true,attributeFilter:['hidden']});
        new MutationObserver(()=>{
          if (!t.painted && get('room').dataset.painted==='true') t.painted=performance.now();
          if (!t.open && get('window-art').dataset.active==='true') t.open=performance.now();
        }).observe(get('room'),{attributes:true,subtree:true,attributeFilter:['data-painted','data-active']});
      });
    },still);
    await p.goto(base);
    await p.locator('#open-room').tap();
    await p.locator('#room[data-painted=true][data-look=read]').waitFor();
    await p.locator(still?'#room[data-still=true]':'#window-art[data-active=true]').waitFor();
    const start=await counters(),samples=[start.heap];
    const blocks=[];
    // Keep the sample arrays bounded. Read heap counters between cycles,
    // and wait through six ordinary 15 s room refresh periods.
    for (let i=0;i<cycles;i++) {
      const block=await p.evaluate(async()=>{
        const t=body12,art=document.getElementById('window-art'),room=document.getElementById('room');
        const raf=()=>new Promise(done=>requestAnimationFrame(done));
        const from=await raf(),gaps=[],moves=[];
        let now=from;
        t.calls.length=0;
        t.active=true;
        // Reuse the page's response pathway without appending or polling
        // a growing chat history. Reverse the lift with a second call.
        const events=[
          [2000,()=>XiyinRoom.thinking()],
          [2350,()=>XiyinRoom.respond({expression:'curious',gesture:'tilt'},true)],
          [4800,()=>XiyinRoom.silent()],
          [5090,()=>XiyinRoom.thinking()],
          [5430,()=>XiyinRoom.respond({expression:'tender',gesture:'nod'},false)],
          [7340,()=>XiyinRoom.silent()]
        ];
        let next=0;
        while (now-from<10000) {
          while (next<events.length && now-from>=events[next][0]) events[next++][1]();
          const current=await raf();
          gaps.push(current-now);
          now=current;
          const pose=art.dataset.book || 'previous';
          if (moves.at(-1)?.[0]!==pose) moves.push([pose,Math.round(now-from)]);
        }
        t.active=false;
        const round=n=>Math.round(n*100)/100;
        const stats=list=>{
          const sorted=[...list].sort((a,b)=>a-b);
          const pct=q=>sorted.length?round(sorted[Math.ceil(sorted.length*q)-1]):null;
          return {count:sorted.length,p95:pct(.95),p99:pct(.99),max:pct(1)};
        };
        return {spanMs:round(now-from),events:next,moves,look:room.dataset.look,
          artNodes:art.querySelectorAll('*').length,animations:room.getAnimations({subtree:true}).length,
          callbackMs:{...stats(t.calls),sum:round(t.calls.reduce((a,b)=>a+b,0))},
          intervalMs:{...stats(gaps),over50:gaps.filter(v=>v>50).length,over100:gaps.filter(v=>v>100).length}};
      });
      blocks.push(block);
      samples.push((await counters()).heap);
      check(block.events===6 && block.look==='read' && block.intervalMs.count>0,'incomplete replay '+i);
      check(still ? !block.callbackMs.count && !block.animations : block.callbackMs.count>0,'animation state '+i);
      if (mode==='twelve') check(block.moves.filter(([s])=>s==='supported').length===2 &&
        block.moves.at(-1)[0]==='upright','incomplete lowering or return '+JSON.stringify(block.moves));
    }
    const end=await counters();
    const elapsed=k=>round(1000*(end[k]-start[k]));
    const load=await p.evaluate(()=>{
      const t=body12,round=n=>Math.round(n*100)/100;
      return {readyMs:round(t.ready),clickToPaintMs:round(t.painted-t.click),
        clickToMotionMs:t.open?round(t.open-t.click):null};
    });
    check(load.readyMs>0 && load.clickToPaintMs>=0 && (still?!load.clickToMotionMs:load.clickToMotionMs>=0),'missing load event');
    // An ordinary static switch must also stop a previously active scene.
    if (!still) await p.locator('#room-still').tap();
    await p.locator('#room[data-still=true]').waitFor();
    const quiet=await p.evaluate(async()=>{
      const before=body12.total,start=performance.now();
      await new Promise(resolve=>setTimeout(resolve,3000));
      return {spanMs:Math.round(performance.now()-start),callbacks:body12.total-before,
        animations:document.getElementById('room').getAnimations({subtree:true}).length};
    });
    check(!quiet.callbacks && !quiet.animations,'static switch failed');
    check(!errors.length && reads.room>0,errors.join(',') || 'no room');
    const sum=fn=>round(blocks.reduce((n,row)=>n+fn(row),0));
    const bytes=field=>requests.reduce((n,key)=>n+files[key][field],0);
    return {status:'PASS',edge:browser.version(),...config,load,requests,assetBytes:bytes('bytes'),
      estimatedCompressedBytes:bytes('compressed'),reads,spanMs:elapsed('time'),taskMs:elapsed('task'),
      scriptMs:elapsed('script'),styleMs:elapsed('style'),layoutMs:elapsed('layout'),
      callbackMs:sum(x=>x.callbackMs.sum),callbacks:sum(x=>x.callbackMs.count),
      intervals:sum(x=>x.intervalMs.count),over50:sum(x=>x.intervalMs.over50),over100:sum(x=>x.intervalMs.over100),
      peakUsedBytes:Math.max(...samples.map(x=>x.used)),samples,blocks,quiet};
  } finally { await c.close(); }
};
const driver=browser.toString().replace('__INPUT__',()=>JSON.stringify({files,config,room}));
inBrowser(driver,'body12-'+mode+'-'+view).catch(e=>{console.error(e.stdout || e.message);process.exitCode=1;});
