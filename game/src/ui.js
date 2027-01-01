'use strict';
((G)=>{
  const $=selector=>document.querySelector(selector), all=selector=>[...document.querySelectorAll(selector)];
  const esc=text=>String(text??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
  const clamp=(v,l,h)=>Math.max(l,Math.min(v,h));
  const icons={
    arrow:'M3 12h17m-6-6 6 6-6 6',back:'M21 12H4m6 6-6-6 6-6',close:'M5 5l14 14M19 5 5 19',
    book:'M12 6C8 3 4 4 2 5v14c3-2 7-2 10 0 3-2 7-2 10 0V5c-3-1-7-2-10 1Zm0 0v13',
    mail:'M4 5h16q2 0 2 2v10q0 2-2 2H4q-2 0-2-2V7q0-2 2-2ZM2 7l10 7L22 7',
    pen:'m4 15-1 6 6-1L21 8l-5-5ZM13 6l5 5M4 15l5 5',
    menu:'M4 6h16M4 12h16M4 18h16',
    bag:'M3 8h18v11q0 2-2 2H5q-2 0-2-2ZM8 9V6a4 4 0 0 1 8 0v3M4 12q8 4 16 0M12 13v3',
    pin:'M19 10c0 5-7 12-7 12S5 15 5 10a7 7 0 1 1 14 0Zm-4 0a3 3 0 1 1-6 0 3 3 0 1 1 6 0Z',
    save:'M3 3h14l4 4v14H3ZM7 3v6h9V3M7 21v-8h10v8',
    music:'M8 18a3 2.5 0 1 1-6 0 3 2.5 0 1 1 6 0Zm0 0V6l13-3v12m-13-5 13-3m0 8a3 2.5 0 1 1-6 0 3 2.5 0 1 1 6 0Z',
    mute:'M9 8v10a3 2.5 0 1 1-6 0 3 2.5 0 0 1 6 0M9 5l11-2v10M15 16a3 3 0 0 0 5 1M3 3l18 18',
    fullscreen:'M3 9V3h6m6 0h6v6m0 6v6h-6m-6 0H3v-6',
    leaf:'M5 21Q4 11 16 7M6 17Q0 8 12 5q6-1 8-3 2 19-14 15',
    cup:'M3 9h14v5a7 6 0 0 1-14 0ZM17 10h2a3 3 0 1 1-2 6M3 22h16M7 2v3m5-3v3',
    plant:'M12 15V8m0 3Q2 12 3 3q9-1 9 8Zm0 3Q12 5 21 6q0 8-9 8ZM5 15h14l-2 7H7Z',
    camera:'M3 6h4l2-3h6l2 3h4a1 1 0 0 1 1 1v12q0 1-1 1H3q-1 0-1-1V7q0-1 1-1Zm13 7a4 4 0 1 0-8 0 4 4 0 0 0 8 0ZM19 9h.1',
    log:'M4 6v12m4-12h12M8 12h12M8 18h8',
    map:'M2 6l7-3 6 3 7-3v15l-7 3-6-3-7 3ZM9 3v15M15 6v15',
    next:'M6 9l6 6 6-6',pause:'M8 5v14m8-14v14',play:'M6 4l13 8-13 8Z',
    sun:'M17 12a5 5 0 1 0-10 0 5 5 0 1 0 10 0ZM12 2v2m0 16v2M2 12h2m16 0h2M5 5l1 1m12 12 1 1M5 19l1-1M18 6l1-1',
    check:'m4 12 5 5L20 6',undo:'M4 4v7h7M4 11a8 8 0 1 1 0 5',
    gear:'M3 6h6m4 0h8M3 12h11m4 0h3M3 18h3m4 0h11M9 4v4m8 2v4m-9 2v4',
    star:'M12 2c2 7 3 8 10 10-7 2-8 3-10 10-2-7-3-8-10-10 7-2 8-3 10-10Z',
    help:'M21 12a9 9 0 1 0-18 0 9 9 0 1 0 18 0Zm-12-3a3 3 0 1 1 4 3q-1 0-1 2m0 3v.1',
    home:'M2 11l10-9 10 9M5 9v12h14V9M10 21v-7h4v7',
    wind:'M3 8h9a3 3 0 1 0-3-3M3 12h16a3 3 0 1 0-3-3M4 16h9a3 3 0 1 1-3 3',
    rain:'M5 14a5 5 0 0 1 2-10 7 7 0 0 1 12 4 4 4 0 0 1 0 8M9 14l-2 4m7-4-3 7m6-3-1 3',
    heart:'M12 21 3 12C-2 5 7-1 12 7c5-8 14-2 9 5Z'
  };
  const icon=k=>`<svg class="ic" viewBox="0 0 24 24" aria-hidden="true"><path d="${icons[k]||icons.star}"/></svg>`;
  const item=(i,file='things')=>`<i class="item ${file}" style="background-position:${(i%3)*50}% ${Math.floor(i/3)*50}%" aria-hidden="true"></i>`;
  const btn=(k,label,attr='',cls='light')=>`<button class="btn ${cls}" ${attr}>${k?icon(k):''}${label}</button>`;
  const disc=(k,label,id)=>`<button class="disc" id="${id}" aria-label="${label}" title="${label}">${icon(k)}</button>`;
  const box=$('#sheet'),scene=$('#scene'),bar=$('#bar'),screen=$('#screen');
  let alarm;
  function toast(msg){
    const el=$('#toast');
    (box.open?box:document.body).append(el);el.textContent=msg;
    clearTimeout(alarm);el.classList.add('shown');alarm=setTimeout(()=>el.classList.remove('shown'),2500);
  }
  function show(html,code='',close=true){
    G.pauseRadio?.();
    document.body.append($('#toast'));
    box.className=code;
    box.innerHTML=(close?disc('close','合上','dismiss'):'')+html;
    if(!box.open)box.showModal();
    if(close)$('#dismiss').onclick=hide;
    box.scrollTop=0;
  }
  function hide(){
    document.body.append($('#toast'));box.close();box.innerHTML='';
  }
  box.onclick=e=>{if(e.target===box && !box.getBoundingClientRect().toJSON) return;
    if(e.target===box){const b=box.getBoundingClientRect(); if(e.clientX<b.left||e.clientX>b.right||e.clientY<b.top||e.clientY>b.bottom)hide()}};
  box.addEventListener('cancel',e=>{e.preventDefault();hide()});
  const ask=(message,ok,cb)=>{show(`<h2>${message}</h2><div class="actions">${btn('','取消','id="no"')}${btn('',ok,'id="yes"','primary')}</div>`,'small');$('#no').onclick=hide;$('#yes').onclick=()=>{hide();cb()}};
  function read(key,fallback){
    if(G.online)return G.online.read(key,fallback);
    try {return JSON.parse(localStorage.getItem('ja.1.'+key))??fallback}catch{return fallback}
  }
  function write(key,value){
    if(G.online)return G.online.write(key,value);
    try{localStorage.setItem('ja.1.'+key,JSON.stringify(value));return true}catch{toast('浏览器未能保存。请通过存档菜单导出备份。');return false}
  }
  const prefs=read('prefs',{sound:true,volume:55,motion:!matchMedia('(prefers-reduced-motion: reduce)').matches,slow:1,assist:false});
  function change(){write('prefs',prefs);screen.classList.toggle('still',!prefs.motion);music();G.syncTape?.()}
  const amb={theme:new Audio('audio/theme.mp3'),night:new Audio('audio/night.mp3'),winter:new Audio('audio/winter.mp3'),spring:new Audio('audio/spring.mp3')};
  let selected='theme',woke=false,ctx;
  for(const a of Object.values(amb)){a.loop=true;a.volume=0;a.preload=a===amb.winter||G.online&&a!==amb.theme?'none':'auto'}
  function music(id=selected){
    selected=id;
    if(!woke||!id)return;
    const a=amb[id];
    if(prefs.sound && !document.hidden && a.paused)a.play().catch(()=>{});
  }
  document.addEventListener('visibilitychange',()=>{if(document.hidden)Object.values(amb).forEach(a=>a.pause());else music()});
  setInterval(()=>{for(const [id,a] of Object.entries(amb)){
    const edge=Number.isFinite(a.duration)?clamp(Math.min(a.currentTime,a.duration-a.currentTime)/1.15,.008,1):1;
    const target=(id===selected&&prefs.sound&&!document.hidden ? (id==='theme'?0.006:0.009)*prefs.volume*edge:0);
    a.volume=clamp(a.volume+clamp(target-a.volume,-0.04,0.03),0,1);
    if(!a.paused && a.volume===0 && target===0)a.pause();
  }},60);
  // Short noise envelopes simulate paper, racket and shutter sounds.
  function fx(what='paper'){
    if(!prefs.sound || !ctx || !woke || selected===null)return;
    const [len,freq,vol]=({paper:[.06,620,.055],tap:[.07,1150,.08],hit:[.14,2300,.22],drop:[.24,520,.19],photo:[.14,4200,.18],leaf:[.19,860,.12]})[what]||[.06,820,.05];
    const b=ctx.createBuffer(1,Math.round(ctx.sampleRate*len),ctx.sampleRate),a=b.getChannelData(0);
    for(let i=0;i<a.length;i++){const p=i/a.length;a[i]=(Math.random()*2-1)*(1-p)**2*(what==='photo'&&p>.23&&p<.43?0:1)}
    const src=ctx.createBufferSource(),bp=ctx.createBiquadFilter(),g=ctx.createGain();src.buffer=b;bp.type='bandpass';bp.frequency.value=freq;bp.Q.value=what==='drop'?8:1;
    g.gain.value=prefs.volume*vol/55;src.connect(bp).connect(g).connect(ctx.destination);src.start();
  }
  function wake(){if(!woke){woke=true;music()}
    if(!ctx && window.AudioContext && prefs.sound)try{ctx=new AudioContext()}catch{}
    if(ctx?.state==='suspended')ctx.resume().catch(()=>{});
  }
  G.audio=()=>{wake();return ctx};
  document.addEventListener('pointerdown',wake,{capture:true});
  document.addEventListener('keydown',wake,{capture:true});
  document.addEventListener('click',e=>{if(e.target.closest?.('button'))fx('paper')},true);
  function soundButton(){
    const b=$('#sound');if(!b)return;
    b.innerHTML=icon(prefs.sound?'music':'mute');
    b.title=prefs.sound?'静音':'开启声音';b.setAttribute('aria-label',b.title);
    b.onclick=()=>{prefs.sound=!prefs.sound;change();soundButton()};
  }
  function fullButton(){
    const b=$('#full');
    if(b)b.onclick=async()=>{try{document.fullscreenElement?await document.exitFullscreen():await document.documentElement.requestFullscreen()}catch{toast('可以试试浏览器的全屏快捷键 F11')}};
  }
  let signal;
  function on(el,event,fn,opts={}){
    el.addEventListener(event,fn,{...opts,signal});
  }
  function loop(fn){
    let last=performance.now(),id;
    function step(now){
      const dt=Math.min(.05,(now-last)/1000);last=now;
      if(!box.open&&!document.hidden&&!G.online?.blocked)fn(dt,now);
      if(!prev.aborted)id=requestAnimationFrame(step);
    }
    const prev=signal;
    id=requestAnimationFrame(step);
    prev.addEventListener('abort',()=>cancelAnimationFrame(id),{once:true});
  }
  let controller;
  G.closeSession=()=>{controller?.abort();G.storyMix?.(null);music(null);G.air=null;scene.replaceChildren();bar.replaceChildren()};
  const bgParts={lake:['water',0],boat:['water',1],meal:['west',0],tea:['west',1],book:['east',0],loom:['east',1],play:['dusk',0],night:['dusk',1]};
  const scenic=key=>{
    const [file,part]=bgParts[key]||[key,null];
    return `<div class="scenic ${part==null?'':'pair p'+part}" style="--art:url('${new URL('art/'+file+'.png',document.baseURI).href}')"><div></div></div>`;
  };
  function start(kind,bg,air='sun'){
    hide();
    controller?.abort();controller=new AbortController();signal=controller.signal;
    G.dispose=fn=>signal.addEventListener('abort',fn,{once:true});
    G.signal=signal;G.key=null;G.back=null;G.air=air;
    screen.dataset.mode=kind;screen.dataset.bg=bg;
    scene.classList.remove('arrived','fifth');$('#toast').classList.remove('shown');
    G.online?.refresh();
    const back=$('#scenery');
    if(back.dataset.art!==bg){back.innerHTML=scenic(bg);back.dataset.art=bg}
    scene.innerHTML='';bar.innerHTML='';bar.hidden=false;screen.classList.remove('clean');
    const duet=G.s?.ending==='duet'&&(kind==='end'||kind==='story'&&G.s.phase==='epilogue');
    const serial=G.s&&G.winter.phases.includes(G.s.phase),spring=G.s&&G.spring.active(G.s);
    const duty=spring&&G.spring.library.active(G.s);
    music(duet||['studio','study','pairs','splice'].includes(kind)?null:duty?(bg==='lantern'||bg==='night'?'night':'theme'):spring||kind==='title'?'spring':serial?'winter':['night','rain','date','winter'].includes(bg)||kind==='end'?'night':'theme');
    G.storyMix?.(duet?G.s:null);
    if(!G.s)return;
    const s=G.s,d=G.days[s.day];
    const ep=serial&&G.winter.episodes[s.winter.ep];
    const label=spring?(kind==='club'?'课后时光':kind==='orchard'?'等风的人':G.spring.caption(s)):serial?(kind==='season'?'请在嘀声后留言':ep?.[1]||'春天来电'):s.free?'自由散步':kind==='walk'?d[1]:['before','after','game'].includes(s.phase)?G.sites[s.place][0]:d[1];
    const ico=({'阵雨':'rain','微风':'wind'})[d[3]]||'sun';
    bar.innerHTML=`<div class="datebar">${icon(serial?'music':s.free?'wind':ico)}<b>${duty?(G.spring.library.shifts[s.spring.room.day]?.[0]||'晚班') :spring?(['orchard','club'].includes(kind)?'春季篇':G.spring.chapters[s.spring.ep]?.[0]||'09.08'):serial?(kind==='season'?'冬日篇':ep?.[0]||'03.01'):s.free?'江安':d[0]}</b><span>${label}</span></div>
      <div class="hud">${kind==='story'?disc('log','回看对话','history'):''}${disc('book','手账','journal')}${disc('music','声音','sound')}${disc('menu','菜单与存档','menu')}</div>`;
    soundButton();
    $('#journal').onclick=()=>G.journal();
    $('#menu').onclick=()=>G.menu();
    if($('#history'))$('#history').onclick=()=>G.history();
  }
  const portrait=i=>`<div class="portrait ${i>=3?'alt':''}" style="--col:${i%3}"><div></div></div>`;
  const air=$('#air'),c=air.getContext('2d');
  const leaves=Array.from({length:37},()=>({x:Math.random(),y:Math.random(),size:1+Math.random()*4,v:Math.random(),t:Math.random()*7}));
  let prev=0;
  function animate(now){
    requestAnimationFrame(animate);if(now-prev<33)return;
    const dt=Math.min(80,now-prev)*.001;prev=now;
    const w=air.clientWidth,h=air.clientHeight;
    if(w!==air.width||h!==air.height){air.width=w;air.height=h}
    c.clearRect(0,0,w,h);
    if(!prefs.motion||!G.air||box.open)return;
    const rain=G.air==='rain',night=G.air==='night',wind=G.air==='wind';
    for(let i=0;i<leaves.length;i++){
      const it=leaves[i];it.t+=dt*(it.v+1);
      it.x+=dt*((rain?-.09:wind?.05:.012)+.01*Math.sin(it.t));
      it.y+=dt*(rain?.72:night?-.025:(it.v+.35)*.035);
      if(it.x>1.02)it.x=-.02;if(it.x<-.02)it.x=1.02;
      if(it.y>1.04)it.y=-.04;if(it.y<-.04)it.y=1.04;
      c.save();c.translate(w*it.x,h*it.y);
      if(rain){
        c.strokeStyle='#dbedff80';c.lineWidth=1;c.beginPath();c.moveTo(0,0);c.lineTo(-4,19);c.stroke();
      }else if(i<(wind?11:5)&&!night){
        c.rotate(Math.sin(it.t)*1.9);c.scale(it.size*Math.cos(it.t),it.size);
        c.fillStyle=i%2?'#f5b238c4':'#ffda72cc';
        c.beginPath();c.moveTo(0,1);c.quadraticCurveTo(-4,-1,-2,-2);c.lineTo(-.5,-2.5);c.lineTo(0,-1.5);c.lineTo(.3,-2.5);c.quadraticCurveTo(5,-2,0,1);c.fill();
      }else{
        c.globalAlpha=(.52+.41*Math.sin(it.t*2))*(night?1:.76);c.fillStyle='#fff4b1';
        c.beginPath();c.arc(0,0,it.size*.53,0,Math.PI*2);c.fill();
      }
      c.restore();
    }
  }
  screen.classList.toggle('still',!prefs.motion);requestAnimationFrame(animate);
  Object.assign(G,{$,all,esc,clamp,icon,item,btn,disc,box,scene,screen,bar,on,loop,start,show,hide,ask,toast,read,write,prefs,change,fx,music,portrait,scenic,soundButton,fullButton});
})(JA);
