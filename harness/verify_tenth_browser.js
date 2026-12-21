// node harness/verify_tenth_browser.js
// A disposable, isolated story, test WAV and a public audition. Reuse the loopback-only
// shell server, Edge CLI launcher and production CSP. Never connect to a live account.
'use strict';
const fs = require('node:fs');
const path = require('node:path');
const {inBrowser} = require('./verify_eighth_browser');

// A known attack and release, so the test can catch lip movements ahead of sound.
function cue() {
  const dir = path.resolve(__dirname,'../output/playwright/tenth');
  fs.mkdirSync(dir,{recursive:true});
  const rate = 24000, size = rate*2;
  const wave = Buffer.alloc(44+size*2);
  wave.write('RIFF'); wave.writeUInt32LE(wave.length-8,4);
  wave.write('WAVEfmt ',8); wave.writeUInt32LE(16,16);
  wave.writeUInt16LE(1,20);wave.writeUInt16LE(1,22);
  wave.writeUInt32LE(rate,24);wave.writeUInt32LE(rate*2,28);
  wave.writeUInt16LE(2,32);wave.writeUInt16LE(16,34);
  wave.write('data',36);wave.writeUInt32LE(size*2,40);
  for (let i=rate/2; i<rate*1.5; i++) wave.writeInt16LE(Math.round(3800*Math.sin(i*2*Math.PI*440/rate)),44+i*2);
  fs.writeFileSync(path.join(dir,'cue.wav'),wave);
}

const browser = async page => {
  const base = '__ORIGIN__';
  const c = await page.context().browser().newContext({viewport:{width:390,height:844},
    deviceScaleFactor:1,serviceWorkers:'block'});
  await c.grantPermissions([],{origin:base});
  const p = await c.newPage();
  p.setDefaultTimeout(6300);
  const errors = [], checks = [], calls = [], screens = [];
  const check = (ok,note) => { if (!ok) throw Error(note); checks.push(note); };
  const button = name => p.getByRole('button',{name,exact:true}).first();
  const locate = sel => p.locator(sel).first();
  const see = sel => locate(sel).waitFor();
  const click = sel => locate(sel).click();
  const shown = sel => locate(sel).isVisible();
  const text = sel => locate(sel).innerText();
  const wait = fn => p.waitForFunction(fn);
  const idle = () => see('#studio:not([aria-busy]):not([hidden])');
  const closeReader = () => button('关闭书架').click();
  const position = (sel,block='start') => locate(sel).evaluate((e,value) => e.scrollIntoView({block:value}),block);
  const snap = async (name,portrait=false) => {
    await p.mouse.move(1,1);
    if (portrait) await locate('#room').screenshot({path:name+'.png'});
    else await p.screenshot({path:name+'.png'});
    screens.push(name);
  };
  const size = (width,height) => p.setViewportSize({width,height});
  const openStudio = async () => { await click('#open-books'); await click('#private-studio'); await idle(); };
  const back = () => button('‹ 回到书房').click();
  const visit = async (type,title) => {await p.locator('.'+type).filter({hasText:title}).first().click();await idle();};
  const update = async name => { await button(name).click(); await idle(); };
  const expand = title => p.locator('summary').filter({hasText:title}).first().click();
  const requests = route => calls.filter(c => c.path === route);
  const edits = () => requests('studio').filter(c => !!c.value);
  const stops = () => requests('voice').filter(c => c.value.stop);
  const reads = () => requests('voice').filter(c => !c.value.stop && !c.value.preview);
  const until = async (test,detail) => {
    const start = Date.now();
    while(!test() && Date.now()-start < 2600) await p.waitForTimeout(34);
    check(test(),detail);
  };
  const state = {role:'搭档',conversation:'tenth-example',items:[],voiceEnabled:true,voiceCandidate:true,
    voiceFifth:true,voiceSixth:true,voiceSeventh:true,speechInput:true,historyRevision:'first',studioRevision:'s1'};
  let version=1, conflict=false, slowVoice=false, delayedStudio=false;
  let micText = '你继续吧。', toneOnly=false, profile, reply, sample='xiyin-qianxia.wav';
  const bump = () => {state.studioRevision='s'+(++version);};
  const ref = () => ({version:String(version),revision:state.studioRevision});
  const stamp = n => '2026-12-'+(10+n)+'T11:00:00+08:00';
  const topics = ['这句会在哪里停？','你换过读法吗？','前面有相像的地方吗？'].map((label,i)=>({
    label,key:['pause','turn','echo'][i],
  }));
  function book(id,title,pages,read,partner) {
    return {id,title,pages:pages.length,text:pages.join(''),status:'在写',state:'active',approved:false,author:false,
      read,readPages:pages.slice(0,read),saved:'',steps:pages.slice(0,read).map((line,i)=>({
        kind:'read',page:i+1,at:stamp(i),quote:line.slice(0,13),note:'这次记下了第 '+(i+1)+' 页的一句。'})),
      reading:{pages,partner,together:0,enabled:true,canMark:true,canToggle:true,canTalk:!!(read&&partner),
        canAuthor:pages.join('').length<=3600,topics,talks:[],returns:[]}};
  }
  const novel = book('a','海边的修表铺',[
    '台风走后，车站的钟慢了四分半。她抱着修好的钟往回走，一路碰到三拨等车的人。',
    '他递过一张去海边的旧车票，站台的名字已经叫不出。她把背面空着的地方留给一行字。没有写日期。',
    '她把那四分半留了下来。钟摆照旧走着，小站的末班车却多等了一会儿。',
    '未读的试验页。她提笔又放下，明天还会有人来。'+'又过了一日，列车经过斜坡，夕阳落在铁轨上。'.repeat(34),
    ...Array.from({length:5},(_,i)=>('车站的第 '+(i+1)+' 个清晨。新的小站牌到了，路过的渔船朝它按了一声汽笛。\n').repeat(21)),
  ],4,2);
  const note = (page,key,via='room') => ({page,at:stamp(page),key,via,
    label:topics.find(t=>t.key===key).label,note:'我会在那句最后多停一会儿。读到下一句，才知道她留了什么。',
    quote:novel.reading.pages[page-1].split('。')[0]+'。'});
  novel.reading.talks=[note(2,'turn','chat')];
  novel.reading.returns=[{page:2,at:stamp(6),quote:'没有写日期。',note:'这回我先看了票的背面。'}];
  novel.reading.together=2;
  novel.path = {page:4,label:'等她再读',quote:'后文的线索',reading:'先留一会儿。',question:'还会见面吗？',
    state:'open',checks:[],next:'下次再读。'};
  const brief = book('b','一只木匙',['陶匠把搪瓷杯放在窗台上。那只蓝色小鸟每天都来，先碰一下杯沿，再去够里面的水。'],1,0);
  const books = [brief,novel];
  let compact = true;
  const weave = variant => ({type:'weave',colors:['#1e414a','#84b7ab','#f9e9c2','#d4725a'],
    rows:Array.from({length:14},(_,y)=>Array.from({length:14},(_,x)=>{
      const a = Math.min(x,13-x), b=Math.min(y,13-y);
      return a===b ? variant && a===4 ? '3' : '0' : (a*b+1+variant)%3;
    }).join(''))});
  const melody = variant => ({type:'melody',bpm:108,
    notes:Array.from({length:8},(_,m)=>[0,4,7,variant&&m>3?5:12].map((pitch,i)=>[60+pitch+m%3,4,65-i*8])).flat()});
  function puzzle(variant) {
    const rows=['00100','01110',variant?'11011':'11111','00100','01100'];
    const clue = row => (row.match(/1+/g)||[]).map(s=>s.length);
    return {type:'nonogram',rows,across:rows.map(clue),down:rows.map((_,x)=>clue(rows.map(r=>r[x]).join('')))};
  }
  const works = [
    ['weave','织纹','杯垫上的波纹',weave],['melody','小曲','慢四分半',melody],['nonogram','数织','小伞',puzzle],
  ];
  const projects = works.map(([kind,kindLabel,title,piece])=>({
    id:kind,kind,kindLabel,title,state:'active',status:'进行中',updated:stamp(3),created:stamp(1),
    canPause:true,kept:1,pinned:0,aim:'让开头的细节在最后再出现一次。',taste:'比起对称，我更想留下那一点意外。',
    steps:[1,2].map(n=>({kind:'make',at:stamp(n),version:n,note:'留下这一稿，再等等看。',label:'第 '+n+' 稿',
      artifact:piece(n-1),metric:kind==='melody'?'8 小节。':kind==='weave'?'14 × 14 格。':'5 × 5 格。'})),
    duet:{canStart:true,canWithdraw:false,branch:null,choices:[1,2].map(version=>({version,
      spots:Array.from({length:kind==='melody'?8:kind==='weave'?14:5},(_,i)=>({
        index:i+1, label:'第 '+(i+1)+(kind==='melody'?' 小节':' 行')+' · '+(kind==='weave'?'保留这一行的暖色':'留下这一处'),
      }))}))},
  }));
  const studio = {limit:12,canRead:true,canWrite:true,projectsEnabled:true,projectsPaused:false,hobbiesEnabled:true,
    hobbiesPaused:false,reflection:'active',choices:[],model:'示例模型'};
  function view() {
    if (studio.archiveUnavailable) return {...ref(),archiveUnavailable:true,items:[],projects:[]};
    return {...ref(), ...studio,items:books.map(b=>{
      const r=b.reading;
      return {...b,reading:{...r,canMark:r.enabled,canTalk:r.enabled&&Math.min(b.read,r.partner)>0,
        talks:r.enabled?r.talks:[],returns:r.enabled?r.returns:[],together:r.enabled?r.talks.at(-1)?.page||0:0}};
    }),projects:studio.hobbiesEnabled ? projects.map(p=>p.state!=='paused'?p:
      {...p,duet:{canStart:false,canWithdraw:p.duet.canWithdraw,branch:null,choices:[]}}) : []};
  }
  const desk = {season:'winter',outfit:'tide',object:'cloth',activity:'read',label:'翻过一页'};
  function room() {
    if (studio.archiveUnavailable) return {...ref(),hour:17,phase:'傍晚',desk:{...desk,object:'none'},
      bookmark:null,draft:null,project:null};
    const current = projects[0], branch = current.duet.branch, gift = branch?.keepsake;
    const variant = gift ? 'gift' : branch?.steps?.[0]?.artifact ? 'joint' : '';
    const artifact = gift?.artifact || branch?.steps?.[0]?.artifact || current.steps[1].artifact;
    return {...ref(),hour:17,phase:'傍晚',energy:.71,desk,draft:null,
      bookmark:{id:novel.id,step:3,title:novel.title,hint:'第 4 页'},
      project:current.state==='paused'||!studio.hobbiesEnabled ? null :
        {id:current.id,title:current.title,number:2,kind:current.kind,artifact,variant,pinned:false,
          hint:gift?'留给你的心意':variant?'两人合稿':'进行中'}};
  }
  function choose(p,gift) {
    const b = p.duet.branch;
    const trial=weave(2);
    trial.rows[b.spot-1]=p.steps[b.version-1].artifact.rows[b.spot-1];
    b.state='chosen';b.next='';b.status='想好了';b.favorite='original';b.favoriteVersion=b.version;
    b.steps=[{kind:'make',at:stamp(6),label:'一起试的一次',note:'这一行没动，我把靠边的几行换了颜色。',artifact:trial},
      {kind:'decide',at:stamp(7),label:'隔天再看',note:'试了几种颜色，我还是喜欢之前那一稿。'}];
    if (gift) {
      b.keepsake={title:'给你的杯垫',at:stamp(9),note:'把我们都舍不得改的那一行留在中间了。',artifact:trial};
      b.steps.push({...b.keepsake,kind:'give',label:'留给你的心意'});
    }
    bump();
  }
  function change(v) {
    if (v.version!==String(version)) throw Error('missing studio version');
    const b=books.find(b=>b.id===v.id), r=b?.reading, p=projects.find(p=>p.id===v.id);
    const keys = names => {
      if(Object.keys(v).sort().join()!==('action version id '+names).trim().split(' ').sort().join())throw Error('wrong fields '+v.action);
    };
    switch (v.action) {
      case 'reading_mark':
        keys('page');if(!r.enabled||r.partner===v.page)throw Error('unauthorised mark');
        r.partner=v.page;r.talks=r.talks.filter(row=>row.page<=r.partner);break;
      case 'reading_toggle':keys('allow');r.enabled=v.allow;break;
      case 'reading_talk':
        keys('page topic');
        if (!r.enabled || v.page>Math.min(r.partner,b.read) || r.talks.some(t=>t.page===v.page))throw Error('spoiler');
        r.talks.push(note(v.page,v.topic));break;
      case 'reading_forget':keys('page');r.talks=r.talks.filter(t=>t.page!==v.page);break;
      case 'add':
        if (v.consent!==true || Array.from(v.text).length!==60000 || v.title!=='新材料')throw Error('bad long text');
        books.push(book('c',v.title,v.text.match(/.{1,1000}/gu),0,0));break;
      case 'remove':keys('');books.splice(books.indexOf(b),1);break;
      case 'project_duet':
        keys('number spot consent');
        if (!p.duet.canStart || v.consent!==true)throw Error('no cooperation consent');
        p.duet.canStart=false;p.duet.canWithdraw=true;
        p.duet.branch={at:stamp(3),until:'2027-01-12',version:v.number,spot:v.spot,label:p.duet.choices[v.number-1].spots[v.spot-1].label,
          state:'waiting',status:'等下次试试',next:'等有空再试。',steps:[],favorite:'',favoriteVersion:0,keepsake:null};
        break;
      case 'project_withdraw':
        keys('');if (!p.duet.canWithdraw)throw Error('already withdrawn');
        p.duet.canStart=true;p.duet.canWithdraw=false;p.duet.branch=null;break;
      case 'project_pause':case 'project_resume': {
        keys('');const paused=v.action==='project_pause';
        Object.assign(p,{state:paused?'paused':'active',status:paused?'暂停':'进行中',canPause:!paused,canResume:paused});break;
      }
      case 'project_hobbies':studio.hobbiesEnabled=v.allow;break;
      default:throw Error('unexpected studio action '+v.action);
    }
    bump();
  }


  p.on('pageerror',e=>errors.push(e.message));
  p.on('console',m=>{if(m.type()==='error' && !m.text().includes('Failed to load resource')) errors.push(m.text());});
  await c.route('**/*',async route=>{
    const req=route.request(),url=req.url();
    if (!url.startsWith(base+'/')) {errors.push('request left loopback');return route.abort();}
    const u=url.slice(base.length).split('?')[0];
    if (!u.startsWith('/api/web/'))return route.continue();
    const path=u.slice(9),method=req.method(),headers=req.headers();
    const value=method==='POST' && path!=='listen'?req.postDataJSON():null;
    if(path!=='state' && headers['x-conversation']!=='tenth-example') errors.push('wrong account '+path);
    calls.push({path,value,warm:headers['x-voice-prepare'],format:headers['x-studio-format']});
    const ok = json=>route.fulfill({json}).catch(()=>{});
    if(path==='state')return ok(state);
    if(path==='books')return ok({books:[]});
    if(path==='room')return ok(room());
    if(path==='studio') {
      if(conflict && value) return route.fulfill({status:409,json:{error:'书房有新进展。'}});
      if(value) change(value);
      const data = view();
      if (compact && headers['x-studio-format']==='pages-v1') {
        data.format = 'pages-v1';
        data.items = data.items.map(({text,readPages,...item})=>item);
      }
      if(delayedStudio)await p.waitForTimeout(950);
      return ok(data);
    }
    if(path==='turns'){
      state.items.push({kind:'turn',id:value.requestId,text:value.text,status:'ready',citations:[],reply,presence:profile});
      return ok({});
    }
    if(path==='mic-ready')return ok({});
    if(path==='listen')return ok({text:micText,uncertain:false});
    if(path==='voice') {
      if(value.stop)return ok({});
      if(slowVoice && value.part===1) {
        await p.waitForTimeout(1050);
        return route.fulfill({status:409,json:{error:'停止'}}).catch(()=>{});
      }
      const file=toneOnly?'cue.wav':'../../../docs/samples/'+sample;
      return route.fulfill({path:file,contentType:'audio/wav',
        headers:{'X-Voice-More':!toneOnly && value.part===0?'1':'0','X-Voice-Pause-Ms':'175'}}).catch(()=>{});
    }
    errors.push('unexpected API '+path);
    return route.fulfill({status:404,json:{}});
  });

  // No hardware microphone or audible output. Decode the actual WAV using a media
  // element connected to a disposable stream; record only controls and timestamps.
  await p.addInitScript(()=>{
    const w = window.tenth = {played:[],ended:[],moves:[],mouth:[],notes:[],asked:0,tracks:[]};
    const battery = w.battery = Object.assign(new EventTarget(),{level:.71,charging:false});
    Object.defineProperty(navigator,'getBattery',{value:async()=>battery});
    const sinks = new WeakMap();
    const add = AudioNode.prototype.connect;
    AudioNode.prototype.connect = function(target,...args) {
      if (target===this.context.destination) {
        if(!sinks.has(this.context))sinks.set(this.context,this.context.createMediaStreamDestination());
        target=sinks.get(this.context);
      }
      return add.call(this,target,...args);
    };
    const oscillator = AudioContext.prototype.createOscillator;
    AudioContext.prototype.createOscillator = function(){
      const source=oscillator.call(this), start=source.start.bind(source);
      source.start=at=>{if (at!==undefined) w.notes.push([source.frequency.value,at]); start(at);};
      return source;
    };
    const Native=window.Audio;
    window.Audio=function() {
      const sound=new Native();
      w.sink ||= new AudioContext();
      w.sink.createMediaElementSource(sound).connect(w.sink.destination);
      sound.addEventListener('playing',()=>{
        w.audio=sound;
        w.played.push({at:performance.now(),volume:sound.volume,rate:sound.playbackRate,pitch:sound.preservesPitch});
      });
      sound.addEventListener('ended',()=>w.ended.push(performance.now()));
      return sound;
    };
    Object.defineProperty(navigator.mediaDevices,'getUserMedia',{value:async()=>{
      w.asked++;
      w.input ||= new AudioContext(); await w.input.resume();
      w.out=w.input.createMediaStreamDestination();
      w.tracks.push(...w.out.stream.getTracks());
      return w.out.stream;
    }});
    w.interject=()=>{
      const sine=w.input.createOscillator(),volume=w.input.createGain();
      volume.gain.value=.22;
      sine.connect(volume).connect(w.out);
      sine.start();sine.stop(w.input.currentTime+.27);
    };
    document.addEventListener('DOMContentLoaded',()=>{
      const ids=new Set(['ear-rig','head-rig','neck-rig','brow-rig','collar-rig','clasp-rig','ribbon-rig',
        'pupils','left-joint','right-joint','left-brace','right-brace','lock-east-tip','lock-west-tip',
        'lock-west','lock-east','page-edge','strand-left','flyaway-east']);
      const art=document.getElementById('window-art');
      const observer = new MutationObserver(records=>{
        for (const {target,attributeName} of records) {
          if(target===art && attributeName==='data-speaking')w.mouth.push([w.audio?.currentTime||0,art.dataset.speaking]);
          if (ids.has(target.id) && ['d','transform'].includes(attributeName)) {
            w.moves.push([target.id,Math.round(performance.now()),target.getAttribute(attributeName)]);
          }
        }
      });
      observer.observe(art,{attributes:true,subtree:true});
    });
    w.count=id=>new Set(w.moves.filter(e=>e[0]===id).map(e=>e[2])).size;
  });
  const visible = value => p.evaluate(value=>{
    Object.defineProperty(document,'hidden',{value,configurable:true});
    document.dispatchEvent(new Event('visibilitychange'));
  },!value);
  const fits = () => p.evaluate(()=>{
    const doc=document.documentElement;
    const reader=document.getElementById('reader');
    if (doc.scrollHeight>innerHeight+1 || doc.scrollWidth>innerWidth+1) return false;
    if (reader.open) return reader.scrollWidth<=reader.clientWidth+1 && reader.getBoundingClientRect().bottom<=innerHeight+1;
    const art = document.getElementById('window-art').getBoundingClientRect();
    const face = [art.x+.689*art.width,art.y+.325*art.height];
    const area = document.getElementById('room').getBoundingClientRect();
    const compose = document.getElementById('composer').getBoundingClientRect();
    return area.height>0 && compose.bottom<=innerHeight+1 && face[0] > area.x && face[0]<area.right &&
      face[1]>area.top && face[1]<area.bottom &&
      [...document.querySelectorAll('#room button')].every(el=>{
        const r=el.getBoundingClientRect();
        return !r.width || (r.right<=area.right+1 && r.bottom<=area.bottom+1 &&
          (face[0]<r.left || face[0]>r.right || face[1]<r.top || face[1]>r.bottom));
      });
  });
  const still = () => p.evaluate(()=>document.getElementById('window-art').dataset.active==='false' &&
    document.getElementById('window-art').dataset.speaking==='false' &&
    !document.getElementById('room').getAnimations({subtree:true}).length);
  const start = () => see('#window-art[data-active=true]');
  const tell = async (line,answer,expression='calm',gesture='still') => {
    profile = {expression,gesture,rate:.96,pitch:1,pauseMs:400}; reply=answer;
    await p.locator('#message').fill(line);await click('#send');
    await see('#room[data-emotion='+expression+']');
    await wait(()=>!document.getElementById('send').disabled);
  };
  const chooseVoice = name=>locate('#voice-choice').selectOption('xiyin-zh'+name);
  const openVoice = () => click('#open-presence');
  const closeVoice = () => button('关闭声音与表情设置').click();
  const playing = '#speech-dock[data-playing=true]:not([hidden])';
  const ended = () => wait(()=>document.getElementById('speech-dock').hidden);
  const pick = spot => locate('.duet-choice:visible').selectOption(String(spot));
  const choosePage = n => locate('.pair-jump').selectOption(String(n));
  const roomSample = variant => see('#book-keepsake[data-variant='+variant+']');
  let movement, timing, gap;
  try {
    await p.goto(base);await see('#open-room');
    check(!await locate('#window-painting').getAttribute('href') && !requests('studio').length,'nothing private loaded before entering');
    await size(1366,850);await click('#open-room');await start();
    await wait(()=>tenth.count('page-edge')>3 && document.getElementById('page-edge').getBBox().y<759);
    await snap('turn',true);
    await wait(()=>document.getElementById('page-rig').getAttribute('opacity')==='0');
    await wait(()=>tenth.count('collar-rig')>5);
    movement=await p.evaluate(()=>Object.fromEntries(['head-rig','neck-rig','brow-rig','ear-rig','pupils','collar-rig',
      'lock-west','lock-west-tip','lock-east','lock-east-tip','left-brace','right-brace',
      'left-joint','right-joint','flyaway-east','page-edge'].map(k=>[k,tenth.count(k)])));
    check(Object.values(movement).every(c=>c>2),'independent head, hair, breath, brace, turn and fingertip motion');
    check(await p.evaluate(()=>document.getElementById('collar-rig').getAttribute('transform')===
      document.getElementById('clasp-rig').getAttribute('transform') &&
      !document.getElementById('window-painting').hasAttribute('transform')),'original art stays fixed and collar carries bow');
    check(await p.evaluate(()=>!tenth.asked&&!tenth.played.length&&!tenth.notes.length),'no recording or playback on entry');
    for(const [w,h] of [[320,568],[390,844],[420,900],[820,1050],[1366,850]]) {
      await size(w,h);check(await fits(),'visible face and composer '+w);await snap('room-'+w);
    }
    await tell('那就没必要改了吗？','让我再看一眼结尾。','thoughtful','tilt');
    await p.waitForTimeout(630);
    const thoughtful=await locate('#head-rig').getAttribute('transform');
    await tell('那行还是删了吧。','这一行，我想留着。','firm','blink');
    await see('#room[data-look=steady]');await p.waitForTimeout(610);
    check(thoughtful!==await locate('#head-rig').getAttribute('transform'),'a firm reply interrupts a thoughtful pose without losing the active page');
    await tell('汐音？','嗯？','curious','tilt');
    await p.waitForTimeout(540);await snap('curious',true);
    await tell('这几行，我特别喜欢。','那我就……先不把它收起来了。','shy','aside');
    await p.waitForTimeout(670);await snap('shy',true);
    const glance=await locate('#pupils').getAttribute('transform');
    await p.waitForTimeout(560);
    check(!!glance&&glance!==await locate('#pupils').getAttribute('transform'),'one short return glance');
    await snap('return-glance',true);
    await tell('我今天想安静地待一会儿。','好。','quiet','settle');
    await p.waitForTimeout(1010);await snap('quiet',true);
    await see('#room[data-look=read]'); await p.waitForTimeout(960);
    await snap('settled',true);
    check(await p.evaluate(n=>tenth.count('page-edge')===n,movement['page-edge']) && !edits().length,
      'reply returns to the same page without manufacturing progress');
    await p.evaluate(()=>{tenth.battery.level=.18;tenth.battery.dispatchEvent(new Event('levelchange'));});
    check(await still(),'battery disables motion');
    await p.evaluate(()=>{tenth.battery.charging=true;tenth.battery.dispatchEvent(new Event('chargingchange'));});
    await start();
    await p.emulateMedia({reducedMotion:'reduce'});await see('#room[data-still=true]');
    check(await still(),'system motion preference');
    await p.emulateMedia({reducedMotion:'no-preference'});await start();
    await click('#room-still');
    const frozen = await p.evaluate(()=>tenth.moves.length);
    await p.waitForTimeout(340);
    check(await still() && await p.evaluate(()=>tenth.moves.length)===frozen,'manual static has no outstanding joints');
    await click('#room-still');await start();
    await size(390,844);
    await snap('chat-390');


    // A long page is visible only after a deliberate selection. Reading it is
    // local; each of the three indicators changes by its own explicit operation.
    await click('#room-bookmark');await idle();
    check(!await shown('.later-notes .study-card') && !await shown('.reading-trail') &&
      !await shown('.source-page[open]') && !(await text('#studio')).includes('未读的试验页'),
      'a room bookmark does not open the unread ending');
    await closeReader(); await openStudio();
    await snap('library');
    await button('翻到共读书目 ↓').click();await visit('study-book',novel.title);
    check(await shown('.reading-pair') && (await text('.pair-ledger')).includes('第 4 页') &&
      !await p.getByText('原创短篇',{exact:false}).count(),'long form has independent markers and no model grant');
    await snap('bookmarks');
    await click('.open-reading');await see('.reading-sheet');
    check(await locate('.pair-jump').inputValue()==='3' && !await shown('.exchange-topics') &&
      (await text('.sheet-body')).includes('四分半'),'continue at the next page without a write');
    await snap('page-390');
    await choosePage(9);
    check((await text('.sheet-body')).includes('第 5 个清晨') && !edits().length &&
      !await shown('.exchange-topics'),'jumping ahead does not unlock discussion or move the bookmark');
    await size(320,568);check(await fits(),'long page at 320');await snap('long-320');
    await size(390,844);await choosePage(3);
    await update('我读到这里');await see('.exchange-topics');
    check(edits().length===1 && edits()[0].value.page===3 && novel.read===4,'explicit mark touches only my progress');
    check(requests('studio').every(r=>r.format==='pages-v1') && calls.every(r=>r.path==='studio'||!r.format),
      'compact pages negotiated on studio reads and writes only');
    await snap('choose-topic');
    await click('[data-topic=echo]');await idle();await see('.exchange-note');
    check(edits().at(-1).value.topic==='echo' && !await shown('.exchange-topics'),'one discussion on this page');
    await snap('exchange');
    await choosePage(2);await expand('后来汐音又翻到这里');
    check((await text('.exchange')).includes('背面') && (await text('.exchange')).includes('在聊天里'),
      'an actual later return and a prior discussion have distinct origins');
    await snap('return-to-page');
    await choosePage(3);await expand('撤回这页交流');await update('确认撤回交流');
    check(!await shown('.exchange-note') && await shown('.exchange-topics') &&
      novel.reading.talks.length===1,'withdraw only the selected discussion');
    await click('[data-topic=turn]');await idle();
    await choosePage(2);const prior=edits().length;
    await button('回退书签').click();
    check(edits().length===prior && (await text('.undo-panel')).includes('第 3 页'),'rollback needs confirmation');
    await update('确认回退书签');
    check(novel.reading.partner===2 && novel.reading.talks.length===1,'rollback drops later discussions');
    await button('‹ 回到这篇').click();await update('暂停共读');
    check(!novel.reading.enabled && novel.reading.talks.length===1 && !await shown('.reading-pair .undo-panel'),
      'pause retains earlier discussions without exposing the clear control');
    await click('.open-reading');await choosePage(2);
    check(!await p.locator('.exchange-note,.mark-reading,.exchange-topics').count() &&
      !(await text('#studio')).includes('在聊天里'),'no stale exchange or write after pause');
    await button('‹ 回到这篇').click();await update('恢复共读');await button('上次聊到第 2 页').click();
    check(await shown('.exchange-note'),'can revisit an actual discussion after resume');
    await button('‹ 回到这篇').click();await expand('清空我的书签');await update('确认清空书签');
    check(!novel.reading.partner && !novel.reading.talks.length && novel.read===4 &&
      !(await text('#studio')).includes('后文的线索'),'clear bookmark preserves her own place');
    await back();await visit('study-book',brief.title);await expand('原创短篇');
    check(await button('允许用 示例模型 写这篇').isVisible() && !edits().some(r=>r.value.action==='author'),
      'model writing for short material is a separate opt-in');
    await back();await button('＋ 放入新材料').click();
    const title = locate('[aria-label="材料标题"]'), story=locate('[aria-label="材料正文"]');
    await title.fill('   ');check(!await title.evaluate(el=>el.validity.valid),'no all-whitespace title');
    await title.fill('新材料');await story.fill('字'.repeat(60001));
    check(!await story.evaluate(el=>el.validity.valid) && (await story.inputValue()).length===60001,'no silent truncation at paste');
    await story.fill('山'.repeat(59999)+'𠮷');
    check(await story.evaluate(el=>el.validity.valid) && !(await locate('.studio-new input[type=checkbox]').isChecked()),
      'supplementary characters count once, no pre-checked consent');
    await locate('.studio-new input[type=checkbox]').check();await update('交给汐音');
    await click('.open-reading');await choosePage(60);
    check((await text('.sheet-body')).endsWith('𠮷') && await fits(),'sixty-thousand-character material reaches final page intact');
    await button('‹ 回到这篇').click();await expand('移除这篇材料');await update('确认从书房删除');
    check(!await p.getByText('新材料',{exact:true}).count(),'removal clears all pages');

    await size(320,568);await visit('project-link','杯垫上的波纹');
    await click('.duet-start');await pick(4);
    const consent = locate('.duet-invite:visible input');
    const sendChoice = button('留下选择');
    check(await sendChoice.evaluate(el=>el.getBoundingClientRect().bottom<=innerHeight+1),'opening a long draft keeps the invitation action on screen');
    check(await sendChoice.isDisabled() && await shown('.woven-cloth .spot-marker'),'selected row is highlighted, no implied consent');
    await consent.check();await pick(7);
    check(!await consent.isChecked() && await sendChoice.isDisabled(),'changing the location resets consent');
    await consent.check();
    await button('初稿').click();await button('第二稿').click();
    check(!await shown('.duet-invite') && !await shown('.woven-cloth .spot-marker'),'changing draft clears the old invitation');
    await click('.duet-start');await pick(7);
    check(!await consent.isChecked() && await sendChoice.isDisabled(),'coming back requires a new agreement');
    await consent.check();
    check(await fits(),'selected row on narrow phone');await snap('selection-320');
    await size(390,844);await position('.duet-invite','center');await snap('selection');
    await update('留下选择');await see('.duet-story');
    check(edits().at(-1).value.spot===7 && edits().at(-1).value.number===2 && !await shown('.duet-start') &&
      !await shown('.duet-samples') && (await text('.duet-story')).includes('2027.01.12'),'waiting branch references the actual selected draft');
    await snap('waiting');
    await closeReader();
    choose(projects[0],false);await roomSample('joint');await click('#room-project');await idle();
    check(await p.locator('.duet-samples .work-draft').count()===2 && (await text('.duet-pick')).includes('第二稿') &&
      !await shown('.duet-letter'),'joint trial and her different preference');
    await position('.duet-story');await snap('chosen');
    await closeReader();choose(projects[0],true);await roomSample('gift');
    check((await text('#room-project')).includes('留给你的心意') && !await p.locator('.keepsake').count(),
      'only a small reference in the room');
    await snap('gift-at-window');
    await click('#room-project');await idle();await see('.duet-letter[open] .woven-cloth');
    check((await text('.keepsake')).includes('给你的杯垫') && await p.evaluate(()=>!tenth.notes.length),
      'an explicit visit opens a keepsake and starts no audio');
    await position('.duet-letter');await snap('keepsake');
    await size(320,568);check(await fits(),'keepsake at 320');
    await p.emulateMedia({colorScheme:'dark'});await position('.duet-story');await snap('compare-dark-320');
    await size(420,900);await position('.duet-story');await snap('compare-dark-420');
    await update('暂停这个项目');
    check(!await p.locator('.duet-letter,.duet-samples,.duet-pick').count() && !(await text('#studio')).includes('给你的杯垫') &&
      !await shown('#room-project'),'paused project leaves no shared artifacts');
    await expand('撤回这次共创');await update('确认撤回共创');
    check(!projects[0].duet.branch && await shown('.work-draft') && !(await text('#studio')).includes('撤回这次共创'),
      'withdraw while paused removes the branch only');
    await update('继续这个项目');await back();
    await p.emulateMedia({colorScheme:'light'});await size(390,844);
    await visit('project-link','慢四分半');await click('.duet-start');await pick(3);
    await position('.work-gallery');await snap('measure');
    check(await shown('.melody-roll .spot-marker') && await p.evaluate(()=>!tenth.notes.length),
      'choosing a measure does not trigger sound');
    await button('试听这节').click();await wait(()=>tenth.notes.length>0);
    check(await p.evaluate(()=>tenth.notes.length===4 && Math.abs(tenth.notes[0][0]-293.665)<.01),
      'the third measure schedules only its own four notes');
    await pick(5);
    check(await p.evaluate(()=>!XiyinWorkshop.playing()),'changing measure stops the old preview');
    await consent.check();await update('留下选择');
    check(projects[1].duet.branch.spot===5,'melody can retain a different measure');
    await closeReader();
    const duet=projects[1].duet.branch;
    const tune=melody(1);
    tune.notes[0][0]=69;
    Object.assign(duet,{state:'tried',status:'试过一次',next:'',steps:[{kind:'make',label:'一起试的一稿',
      at:stamp(6),artifact:tune,note:'我把开头的第一个音换掉了。'}]});
    bump();await openStudio();await visit('project-link','慢四分半');
    const measure=locate('.duet-focus select');
    check(await measure.inputValue()==='5' && await measure.locator('option').count()===2,'selected bar and changed bar both available');
    await measure.selectOption('1');
    const comparison=p.locator('.duet-samples .melody-excerpt');
    await comparison.first().click();await wait(()=>tenth.notes.length===8);
    await comparison.last().click();await wait(()=>tenth.notes.length===12);
    check(await p.evaluate(()=>Math.abs(tenth.notes[4][0]-261.626)<.01 && Math.abs(tenth.notes[8][0]-440)<.01) &&
      await comparison.first().getAttribute('aria-pressed')==='false','direct audition compares C4 and A4 without playing both at once');
    await measure.selectOption('5');
    check(await p.evaluate(()=>!XiyinWorkshop.playing()) && await p.locator('.duet-samples .spot-marker[x="256"]').count()===2,
      'changing the compared bar stops sound and updates both markers');
    await back();await visit('project-link','小伞');await click('.duet-start');await pick(4);
    check(await p.locator('.puzzle-cell.spot-row').count()===5 && !await p.locator('.puzzle-answer').count(),
      'a nonogram location never reveals the solution');
    await position('.work-gallery');await snap('puzzle');
    conflict=true;await consent.check();await update('留下选择');
    await button('重新打开书房').waitFor();conflict=false;
    check(!await p.locator('.duet-choice,.work-draft,.puzzle-cell,.exchange-note').count(),'revision conflict drops all stale controls');
    await update('重新打开书房');await click('#hobbies-toggle');await idle();
    check(!await p.locator('.duet-caption,.project-link,.work-draft').count() &&
      !await p.locator('#book-keepsake > *').count(),'pausing practice clears both list and room sample');
    await click('#hobbies-toggle');await idle();
    await visit('study-book',novel.title);await click('.open-reading');
    await visible(false);
    check(await still() && !await shown('.reading-sheet'),'background locks private pages');
    bump();await visible(true);await wait(()=>!document.getElementById('reader').open);
    check(!await p.locator('#studio').textContent(),'unrelated desk revision still invalidates the old page');
    const beforeRepair=edits().length;
    studio.archiveUnavailable=true;
    await openStudio();await see('#studio [role=alert]');
    await wait(()=>document.getElementById('room-project').hidden && document.getElementById('room-bookmark').hidden);
    check(await p.locator('#studio button').count()===1 && (await text('#studio')).includes('已停止写入') &&
      !await p.locator('.studio-new,.reading-pair,.work-gallery,#book-keepsake > *').count(),
      'an unverifiable archive never looks like an empty writable shelf');
    await snap('read-only');
    studio.archiveUnavailable=false;
    await update('重新打开书房');
    check(await shown('.study-book') && edits().length===beforeRepair,'reopening only retries the read');
    await p.evaluate(()=>{tenth.together=window.XiyinTogether;window.XiyinTogether=undefined;});
    await visit('study-book',novel.title);await expand('翻看原文');
    check(await locate('#studio > .study-panel[open] > .study-text').textContent()===novel.text,
      'plain text fallback keeps every original paragraph and page break');
    check((await p.locator('.source-page .study-text').allTextContents()).reverse().join('')===novel.readPages.join(''),
      'source links retain only her read pages');
    await p.evaluate(()=>{window.XiyinTogether=tenth.together;});
    compact=false;
    await update('刷新进度');await click('.open-reading');await choosePage(2);
    check(await locate('.sheet-body').textContent()===novel.reading.pages[1] && edits().length===beforeRepair,
      'a server ignoring the new header still renders complete pages without rewriting progress');
    compact=true;
    await closeReader();


    // Candidate order, the saved local choice, physical playback time and cancellation.
    await openVoice();
    const menu=locate('#voice-choice');
    const names=await menu.locator('option').allTextContents();
    check(['潮声','涟漪','汐语','轻澜','浅夏'].every((name,i)=>names[i].includes(name)) &&
      await menu.inputValue()==='xiyin-zh' && !await locate('#auto-speak').isChecked(),'R3 default and five independent voices');
    await chooseVoice('-r6');await closeVoice();await p.reload();await see('#open-room');
    await openVoice();check(await menu.inputValue()==='xiyin-zh-r6','R6 preference survives a newer candidate');
    await closeVoice();await click('#open-room');await start();await openVoice();await chooseVoice('-r7');
    await snap('voice-seventh');
    await click('#voice-preview');await wait(()=>tenth.played.length===1);
    const audition=await p.evaluate(()=>tenth.played[0]);
    check(requests('voice')[0].value.voice==='r7' && requests('voice')[0].value.preview &&
      !requests('voice')[0].value.playback && Math.abs(audition.volume-.84)<.005 && audition.pitch,'R7 audition, gain and pitch preservation');
    await click('#voice-preview');
    check(!stops().length,'an audition has no server playback handle');
    await closeVoice();
    toneOnly=true;
    await p.evaluate(()=>{tenth.mouth=[];});
    await click('.read-reply');await see(playing);
    await wait(()=>tenth.audio.currentTime>.22);
    check(await p.evaluate(()=>!tenth.mouth.some(m=>m[1]==='true')),'mouth stays closed through leading silence');
    await see('#window-art[data-speaking=true]');await wait(()=>tenth.audio.currentTime>1.68);
    timing=await p.evaluate(()=>tenth.mouth.map(([t,v])=>[Math.round(t*1000),v]));
    check(timing.find(m=>m[1]==='true')?.[0]>=500 && timing.at(-1)?.[1]==='false' && timing.at(-1)[0]>=1500,
      'causal motion follows the known half-second attack and closes after release');
    await ended();toneOnly=false;
    await openVoice();await locate('#auto-speak').check();await closeVoice();
    await tell('我还在呢。','好，那我把这一小段说完。','tender','nod');await see(playing);
    await see('#window-art[data-speaking=true]');await snap('speaking');
    const handle=reads()[1].value.playback;
    await until(()=>reads().length>=3,'one part prefetched');
    check(reads().length===3 && reads().slice(1).map(r=>r.value.part).join()==='0,1' &&
      reads().slice(1).every(r=>r.value.voice==='r7' && !r.value.text && r.value.playback===handle) &&
      /^[a-f0-9]{32}$/.test(handle) && requests('turns').at(-1).warm==='r7','R7 warm header and common handle, no free text');
    await p.evaluate(()=>{tenth.audio.muted=true;});
    await see('#window-art[data-speaking=false]');
    check(await p.evaluate(()=>!tenth.audio.paused && Math.abs(tenth.audio.playbackRate-.9748)<.005),'muting releases lips without resetting speed');
    await p.evaluate(()=>{tenth.audio.muted=false;});await see('#window-art[data-speaking=true]');
    await wait(()=>tenth.played.length>=4);
    gap=await p.evaluate(()=>Math.round(tenth.played[3].at-tenth.ended[1]));
    check(gap>=105 && gap<570,'server punctuation gap without extra playback fade');
    await ended();
    check(!stops().length && await shown('#room[data-emotion=tender]') &&
      await locate('#window-art').getAttribute('data-speaking')==='false','natural end lingers briefly, lips close immediately');
    await see('#room[data-look=read]');
    slowVoice=true;await locate('.read-reply').click();await see(playing);
    await until(()=>reads().length>=5,'replay prefetch');
    const previous=reads().at(-1).value.playback;
    await openVoice();await chooseVoice('-r6');await closeVoice();
    await until(()=>stops().at(-1)?.value.stop===previous,'switching voices cancels only the old handle');
    check(stops().at(-1).value.voice==='r7' && previous!==handle && await p.evaluate(()=>tenth.audio.paused),
      'switching voice preserves the old job version for stop');
    slowVoice=false;
    await openVoice();await chooseVoice('-r7');await closeVoice();
    await click('#open-mic');
    check(await p.evaluate(()=>tenth.asked===0),'mic remains off when entering settings');
    await click('#mic-turn-opt');await see('#mic-dock[data-live=true]');
    check(requests('mic-ready').some(c=>c.warm==='r7'),'explicit turn prepares selected voice');
    await locate('.read-reply').click();await see(playing);
    const before=stops().length;
    await p.evaluate(()=>tenth.interject());await see('#mic-resume');
    await wait(()=>tenth.audio.paused && document.getElementById('window-art').dataset.speaking==='false');
    await see(playing);
    check(stops().length===before,'brief continuation preserves synthesis');
    micText='停一下。';await see('#mic-dock[data-live=true]');
    await p.evaluate(()=>tenth.interject());await ended();
    await until(()=>stops().length===before+1,'spoken stop ends R7 and pending part');
    await click('#mic-end');
    await click('.read-reply');await see(playing);await openVoice();await click('#speech-enabled');await closeVoice();
    await until(()=>stops().length===before+2,'voice switch-off cancels synthesis');
    check(!await shown('.read-reply') && await p.evaluate(()=>tenth.audio.paused && tenth.tracks.every(t=>t.readyState==='ended')),
      'voice off leaves neither audio nor recording active');
    await p.reload();await see('#open-room');await openVoice();
    check(!await locate('#speech-enabled').isChecked() && !await shown('#voice-choice'),'off preference persists');
    await click('#speech-enabled');
    check(await menu.inputValue()==='xiyin-zh-r7' && !await locate('#auto-speak').isChecked(),'manual R7 saved, automatic playback opt-in reset');
    await closeVoice();await click('#open-room');await start();
    await click('.read-reply');await see(playing);
    state.voiceSeventh=false;await ended();await openVoice();
    check(await menu.inputValue()==='xiyin-zh' && !await menu.locator('[value="xiyin-zh-r7"]').count() &&
      !await locate('#auto-speak').isChecked(),'candidate withdrawal stops without automatic fallback');
    await locate('[name=presence-mode][value=text]').check();
    check(await still() && !await shown('#voice-controls'),'text mode stops visual and vocal output');
    await locate('[name=presence-mode][value=gentle]').check();await closeVoice();await start();

    // A role change with a live synthetic input, an unsent text and a private
    // manuscript in separate turns must leave all three surfaces empty.
    const leave = async () => {
      state.role='访客';state.conversation='new-view';state.items=[];
      await wait(()=>document.getElementById('open-room').hidden);
    };
    const returnAsPartner = async () => {state.role='搭档';state.conversation='tenth-example';await see('#open-room');};
    await locate('#message').fill('没有发出的私密话');await click('#open-mic');
    await click('#mic-turn-opt');await see('#mic-dock[data-live=true]');await leave();
    check(await p.evaluate(()=>tenth.tracks.length && tenth.tracks.every(track=>track.readyState==='ended')) &&
      !await shown('#mic-dock') && !await locate('#message').inputValue() && await still(),
      'role switch ends live microphone, clears unsent draft and motion');
    await returnAsPartner();await openStudio();await button('＋ 放入新材料').click();
    await title.fill('不应保留的原文');await story.fill('未提交的材料。'.repeat(8));
    await button('返回').click();await button('继续填写').click();
    check((await story.inputValue()).includes('未提交'),'unsent text remains only within the same open reader');
    await leave();
    check(!await p.locator('#reader[open],.studio-new,.reading-sheet,.project-link').count() &&
      !await locate('#studio').textContent() && await p.evaluate(()=>!JSON.stringify([localStorage,sessionStorage])
        .match(/未提交|没[有]发出|修表铺|杯垫|小伞/)),'unsaved material and catalog cleared without browser persistence');
    await returnAsPartner();delayedStudio=true;
    await click('#open-books');await click('#private-studio');await see('#studio[aria-busy]');
    await leave();await p.waitForTimeout(1100);
    check(!await locate('#studio').textContent() && !await shown('#room') && !await shown('#reader'),
      'late studio response cannot reappear for a visitor');
    check(!errors.length,'no page or CSP errors: '+errors.join('/'));
    return {status:'PASS',checks:checks.length,screens,movement,timing,gapMs:gap,edits:edits().length};
  } catch (error) {
    await p.screenshot({path:'failure.png'}).catch(()=>{});
    throw Error(JSON.stringify({last:checks.at(-1),message:error.message.slice(0,680),errors:errors.slice(0,2)}));
  } finally {await c.close();}
};

cue();
inBrowser(browser,'tenth').catch(error=>{console.error(error.stdout || error.message);process.exitCode=1;});
