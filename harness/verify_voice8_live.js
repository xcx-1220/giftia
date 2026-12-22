// Called by verify_voice8_live.py. The shell and voice fixture use two local, ephemeral ports.
// A disposable browser context routes Web Audio only to an unmonitored MediaStream.
'use strict';

const {inBrowser} = require('./verify_eighth_browser');
const [version,bridge,mode='conversation'] = process.argv.slice(2);
if (!['conversation','interruptions'].includes(mode) || !/^r[789]$/.test(version) || !/^http:\/\/127\.0\.0\.1:\d{1,5}\/[a-f0-9]{32}\/$/.test(bridge)) {
  throw Error('Expected a local synthetic voice fixture');
}
const browser = async page => {
  const origin = '__ORIGIN__', fixture = '__BRIDGE__', voice = '__VERSION__';
  const cutting = '__MODE__' === 'interruptions';
  const c = await page.context().browser().newContext({
    viewport:{width:390,height:844},deviceScaleFactor:1,serviceWorkers:'block',
  });
  await c.grantPermissions([],{origin});
  const p = await c.newPage(), errors = [], clocks = [];
  const state = {role:'搭档',conversation:'synthetic-voice-rehearsal',items:[],historyRevision:'first',
    voiceEnabled:true,voiceSeventh:true,voiceEighth:true,voiceNinth:voice==='r9',speechInput:false};
  p.setDefaultTimeout(18000);
  p.on('pageerror',e=>errors.push(e.message));
  await c.addInitScript(()=>{
    const probe = window.probe = {rows:[],permission:0,threshold:.004};
    Object.defineProperty(navigator.mediaDevices,'getUserMedia',{value:async()=>{
      probe.permission++;
      throw Error('No microphone in this fixture');
    }});
    const sinks = new WeakMap(), nativeConnect = AudioNode.prototype.connect;
    AudioNode.prototype.connect = function(output,...rest) {
      if (output===this.context.destination) {
        if (!sinks.has(this.context)) sinks.set(this.context,this.context.createMediaStreamDestination());
        output=sinks.get(this.context);
      }
      return nativeConnect.call(this,output,...rest);
    };
    document.addEventListener('click',event=>{
      if(event.target.closest('#end-speech'))probe.rows.at(-1).stopClickMs=performance.now();
      if(event.target.closest('.read-reply'))probe.rows.at(-1).readClickMs=performance.now();
    },true);
    const Native=window.Audio;
    window.Audio=function(){
      const a = new Native(), row = probe.rows.at(-1);
      const ctx = probe.context ||= new AudioContext({latencyHint:'interactive'});
      const meter=ctx.createAnalyser();
      meter.fftSize=256;
      const raw=new Float32Array(meter.fftSize);
      probe.sink ||= ctx.createMediaStreamDestination();
      ctx.createMediaElementSource(a).connect(meter).connect(probe.sink);
      const cut=()=>document.getElementById('end-speech').click();
      const pulse=setInterval(()=>{
        meter.getFloatTimeDomainData(raw);
        if(raw.some(x=>Math.abs(x)>probe.threshold)) {
          const now=performance.now();
          if(!row.firstSignalMs && row.cut==='opening')setTimeout(cut,45);
          row.firstSignalMs??=now;
          row.lastSignalMs=now;
          const segment=row.segments.at(-1);
          if(segment) {
            segment.first??=now;
            segment.last=now;
          }
        }
      },5);
      const pause=a.pause.bind(a);
      a.pause=()=>{
        const running=!a.paused;
        pause();
        if((running || row.stopClickMs) && a.paused)row.pauseMs??=performance.now();
        setTimeout(()=>clearInterval(pulse),180);
      };
      a.addEventListener('playing',()=>{
        row.playingMs??=performance.now();
        row.played++;
        row.volume=a.volume;
        row.rate=a.playbackRate;
        row.segments.push({start:performance.now(),seconds:a.duration});
        if(row.played===1 && row.cut==='fixed')setTimeout(cut,520);
        if(row.played===1 && row.cut==='middle')setTimeout(cut,Math.round(500*a.duration/a.playbackRate));
      });
      a.addEventListener('ended',()=>{
        row.endedMs=performance.now();
        row.segments.at(-1).end=row.endedMs;
        if(row.played===1 && row.cut==='join')setTimeout(cut,8);
      });
      return a;
    };
  });
  const request = (route,data) => c.request.post(fixture+route,{data,timeout:30000});
  await c.route('**/*',async route=>{
    const req=route.request(), url=req.url();
    if(!url.startsWith(origin+'/')) {errors.push('off loopback');return route.abort();}
    if(!url.startsWith(origin+'/api/web/'))return route.continue();
    const name=url.slice(origin.length+9);
    if(name==='state')return route.fulfill({json:state});
    if(name==='books')return route.fulfill({json:{books:[]}});
    if(name==='room')return route.fulfill({json:{phase:'夜晚',version:'1',hour:22,energy:.6,
        desk:{season:'winter',outfit:'night',activity:'rest',label:'歇一会儿',object:'none'}}});
    if(name==='voice' && req.method()==='POST' && req.headers()['x-conversation']===state.conversation){
      const value=req.postDataJSON();
      if(value.prepare)return route.fulfill({json:{}});
      const response=await request('voice',value);
      if(![200,409,429].includes(response.status()))errors.push('voice '+response.status());
      await route.fulfill({response}).catch(()=>{});
      return;
    }
    errors.push(name);
    return route.abort();
  });
  async function mark(){
    for(let i=0;i<5;i++){
      const begin=await p.evaluate(()=>performance.now());
      const response=await request('clock',{});
      const end=await p.evaluate(()=>performance.now());
      const sample=await response.json();
      clocks.push({span:end-begin,shift:sample.ms-(begin+end)/2});
    }
  }
  try{
    await p.goto(origin);
    await p.locator('#open-presence').click();
    await p.locator('#voice-choice').selectOption('xiyin-zh-'+voice);
    await p.getByRole('button',{name:'关闭声音与表情设置',exact:true}).click();
    await mark();
    const cuts=cutting?['opening',null,'middle',null,'join',null]:[null,null,null,null,null,null,'fixed',null,null];
    for(let i=0;i<cuts.length;i++) {
      const response=await request('next',{index:i});
      if(!response.ok())throw Error('Input replay failed at '+i);
      const item=await response.json();
      state.items.push(item);
      state.historyRevision='r'+i;
      await p.evaluate(async ({i,cut})=>{
        const row = {turn:i+1,played:0,cut,segments:[]};
        probe.rows.push(row);
        await refresh();
        row.textReadyMs=performance.now();
      },{i,cut:cuts[i]});
      await p.locator('.read-reply[data-read="'+item.id+'"]').click();
      await p.waitForFunction(()=>probe.rows.at(-1).played || !activeSpeech,null,{timeout:30000});
      await p.waitForFunction(()=>!activeSpeech,null,{timeout:90000});
      if(cuts[i])await p.waitForTimeout(330);
      const row=await p.evaluate(()=>probe.rows.at(-1));
      if(!row.played || !row.firstSignalMs || (cuts[i]?!row.pauseMs:!row.endedMs)) {
        throw Error('Missing digital signal or unfinished read '+JSON.stringify(row));
      }
    }
    await mark();
    if(errors.length)throw Error(errors.slice(0,3).join(', '));
    const result=await p.evaluate(()=>({rows:probe.rows,permission:probe.permission,threshold:probe.threshold}));
    return {status:'PASS',clocks,...result};
  }catch(e){
    const info=await p.evaluate(()=>[probe?.rows?.at(-1),probe?.context?.state,probe?.permission]).catch(()=>[]);
    throw Error(JSON.stringify({message:e.message.slice(0,320),info,errors:errors.slice(0,4)}));
  }finally{await c.close();}
};

const driver=browser.toString().replace('__BRIDGE__',bridge).replace('__VERSION__',version).replace('__MODE__',mode);
inBrowser(driver,'voice12-'+version+'-'+mode).catch(e=>{console.error(e.stdout || e.message);process.exitCode=1;});
