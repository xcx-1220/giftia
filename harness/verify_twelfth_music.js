// node harness/verify_twelfth_music.js
// Real-time Web Audio in Edge, routed only to an unplayed MediaStream.
// All songs and revisions come from the fictional workshop regression cases.
'use strict';
const {inBrowser} = require('./verify_eighth_browser');
const path = require('node:path');
const fs = require('node:fs');
const browser = async page => {
  const base='__ORIGIN__', pair=__REPRISE__;
  const checks=[],errors=[],writes=[];
  const check=(condition,name)=>{if(!condition)throw Error(name);checks.push(name);};
  const state={role:'搭档',conversation:'local-audition',items:[],studioRevision:pair.studio.revision};
  const song=pair.studio.projects.find(project=>project.kind==='melody' && project.state==='finished' &&
    project.steps.some(step=>step.artifact && step.version===3));
  const c=await page.context().browser().newContext({viewport:{width:390,height:844},
    isMobile:true,hasTouch:true,deviceScaleFactor:1,serviceWorkers:'block'});
  await c.grantPermissions([],{origin:base});
  await c.route('**/*',route=>{
    const req=route.request(),url=req.url();
    if(!url.startsWith(base+'/') || req.method()!=='GET'){writes.push(req.method());return route.abort();}
    if(!url.startsWith(base+'/api/web/'))return route.continue();
    const name=url.slice(base.length+9);
    const json=({state,room:pair.room,studio:pair.studio,books:{books:[]}})[name];
    if(!json) {errors.push(name);return route.abort();}
    return route.fulfill({json}).catch(()=>{});
  });
  const p=await c.newPage();
  p.setDefaultTimeout(5200);
  p.on('pageerror',e=>errors.push(e.message));
  await p.addInitScript(()=>{
    const test=window.song12={tones:[],ended:0,graphs:0};
    const connect=AudioNode.prototype.connect;
    AudioNode.prototype.connect=function(output,...args){
      if(output===this.context.destination){
        test.graphs++;
        test.ctx=this.context;
        test.sink=this.context.createMediaStreamDestination();
        output=test.sink;
      }
      return connect.call(this,output,...args);
    };
    const make=AudioContext.prototype.createOscillator;
    AudioContext.prototype.createOscillator=function(){
      const oscillator=make.call(this),start=oscillator.start.bind(oscillator);
      oscillator.start=when=>{test.tones.push(when);start(when);};
      oscillator.addEventListener('ended',()=>test.ended++);
      return oscillator;
    };
  });
  const tap=q=>p.locator(q).first().tap();
  const visible=q=>p.locator(q).first().waitFor();
  const active=()=>p.evaluate(()=>XiyinWorkshop.playing());
  const offer=()=>p.locator('.melody-offer').count();
  const finished=()=>p.waitForFunction(()=>!XiyinWorkshop.playing(),null,{timeout:29500});
  const open=async version=>{
    await tap('#more');await tap('#visit-desk');await tap('#desk-library');
    await visible('#studio:not([aria-busy]):not([hidden])');
    const link=p.locator('.project-link').filter({hasText:song.title}).first();
    if(!await link.isVisible())await tap('details:has(.project-more)>summary');
    await link.tap();await visible('.work-gallery');
    await tap('.work-tabs button:nth-child('+version+')');
  };
  const expected=version=>'《'+song.title+'》第'+'一二三'[version-1]+'稿';
  const begin=async selector=>{
    await p.evaluate(()=>{song12.tones=[];song12.ended=0;});
    await tap(selector);await visible(selector+'[aria-pressed=true]');
    await p.waitForFunction(()=>song12.tones.length>0);
  };
  const complete=async (version,half)=>{
    await begin(half?'.melody-first':'.melody-play');
    await p.waitForTimeout(640);
    check(!await offer() && await active(),'no claim at the start, version '+version);
    await finished();await visible('.melody-offer button');
    let pos=0;
    const notes=song.steps.find(row=>row.version===version && row.artifact).artifact.notes;
    const count=notes.filter(([pitch,ticks,gain])=>{
      const include=!half || pos<64;pos+=ticks;return include && pitch && gain;
    }).length;
    check(await p.evaluate(n=>song12.ended===n && song12.tones.length===n &&
      song12.ctx.state==='closed' && document.getElementById('reader').scrollWidth<=innerWidth,count),
      'all real oscillators ended and context released, version '+version);
    check(!writes.length && !(await p.locator('#message').inputValue()).includes(expected(version)),
      'neither telemetry nor draft before the optional action, version '+version);
  };
  try{
    await p.goto(base);await visible('#message');
    const existing='刚才想到一件事。';
    const draft=p.locator('#message');
    await draft.fill(existing);await open(1);
    check(!await active() && !await offer(),'looking at the score does nothing');
    await begin('.melody-first');await p.waitForTimeout(440);await tap('.melody-first');await finished();
    check(!await offer(),'stopped opening offers nothing');
    await begin('.melody-play');
    await p.evaluate(()=>song12.ctx.suspend());await finished();
    check(!await offer(),'a suspended audio clock cannot pass the end');
    await begin('.melody-play');await tap('.work-tabs button:nth-child(2)');await finished();
    check(!await offer(),'a different edition cancels playback');
    await tap('.work-tabs button:nth-child(1)');
    await complete(1,true);
    await p.locator('.melody-offer').evaluate(el=>el.scrollIntoView({block:'center'}));
    await p.screenshot({path:'first-bars.png'});
    await tap('.melody-offer button');
    const quoted=existing+'\n我刚听过'+expected(1)+'的前四小节。';
    check(await draft.inputValue()===quoted && await draft.evaluate(el=>document.activeElement===el) &&
      !await p.locator('dialog[open]').count() && !writes.length,'four bars append to the existing draft without sending');
    pair.room.revision=pair.studio.revision=state.studioRevision='new-source';
    await p.waitForFunction(text=>document.getElementById('message').value===text,existing);
    check(await draft.inputValue()===existing,'revision change retracts only the unedited suggestion');
    await draft.fill('');await open(2);
    await complete(2,false);await tap('.melody-offer button');
    const full='我刚听完了'+expected(2)+'整首。';
    check(await draft.inputValue()===full && !writes.length,'whole second draft, exact title and version, no automatic send');
    await draft.fill(full+'我喜欢最后两句。');
    pair.room.revision=pair.studio.revision=state.studioRevision='another-source';
    await p.waitForTimeout(1090);
    check(await draft.inputValue()===full+'我喜欢最后两句。','a personal edit belongs to the partner');
    await open(3);
    await p.locator('.work-gallery .melody-first').first().evaluate(button=>button.click());
    await finished();await p.waitForTimeout(1050);
    check(!await offer(),'an untrusted programmatic click cannot create the offer');
    await tap('.work-gallery .reprise-link');
    await begin('.work-gallery .melody-excerpt');await finished();await p.waitForTimeout(1050);
    check(!await offer(),'a single comparison bar cannot be described as an entire opening');
    await tap('.work-tabs button:last-of-type');
    await begin('.melody-first');
    pair.room.revision=pair.studio.revision=state.studioRevision='withdrawn';
    pair.studio.projects=pair.studio.projects.filter(p=>p.id!==song.id);
    await finished();
    check(!await offer() && !await p.locator('.work-gallery').count(),'withdrawal releases the audio and the old score');
    if(writes.length || errors.length)throw Error('unexpected requests or script error');
    return {status:'PASS',checks,posts:writes.length,graphs:await p.evaluate(()=>song12.graphs)};
  }catch(e){
    await p.screenshot({path:'failed.png'}).catch(()=>{});
    const graph=await p.evaluate(()=>({state:song12.ctx?.state,tones:song12.tones.length,ended:song12.ended,
      playing:XiyinWorkshop?.playing(),draft:document.getElementById('message').value})).catch(()=>null);
    throw Error(JSON.stringify({message:e.message.slice(0,370),last:checks.at(-1),errors,graph,writes}));
  }finally{await c.close();}
};
const root=path.resolve(__dirname,'.stage1/eleventh-20261221/projects-ui');
const pair=Object.fromEntries(['studio','room'].map(name=>[name,
  JSON.parse(fs.readFileSync(path.join(root,name+'-reprise.json'),'utf8'))]));
inBrowser(browser.toString().replace('__REPRISE__',()=>JSON.stringify(pair)),'twelfth-music')
  .catch(error=>{console.error(error.stdout || error.message);process.exitCode=1;});
