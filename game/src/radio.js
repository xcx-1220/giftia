'use strict';
((G)=>{
  const {$,all,esc,icon,btn,scene,bar,sites,prefs,recordings,winter:W}=G;
  const {episodes,phases,outcomes,keys,values,phrase,outcome}=W;
  const places=Object.keys(sites);
  const make=()=>({ep:0,part:0,roll:[],matched:0,miss:0,help:false,cuts:[],gap:3});
  const active=s=>phases.includes(s.phase);
  function valid(s){
    const w=s.winter;
    if(w==null)return !active(s);
    if(!s.ending||s.day!==13||!Number.isInteger(w.ep)||w.ep<0||w.ep>6||![0,1].includes(w.part))return false;
    if(w.read!=null&&(!Array.isArray(w.read)||w.read.length>500||w.read.some(id=>typeof id!=='string'||!/^[a-z0-9.]{1,120}$/.test(id))))return false;
    if(w.part&&(s.phase!=='serial'||![1,3].includes(w.ep)))return false;
    if(s.phase==='coda'&&w.ep!==6||['serial','pairs','splice'].includes(s.phase)&&w.ep===6||
       s.phase==='pairs'&&w.ep!==1||s.phase==='splice'&&w.ep!==3)return false;
    for(let i=0;i<keys.length;i++){
      const picked=s.flags[keys[i]];
      if(picked!=null&&(!values[i].includes(picked)||i>w.ep||i===w.ep&&!['serial','splice'].includes(s.phase)))return false;
      const must=w.ep>i||i===w.ep&&(s.phase==='splice'||!!w.part&&i===3);
      if(must&&!picked)return false;
    }
    if(!Array.isArray(w.roll)||!Array.isArray(w.cuts)||!Number.isInteger(w.matched)||w.matched<0||w.matched>4||
      !Number.isInteger(w.miss)||w.miss<0||typeof w.help!=='boolean'||!Number.isInteger(w.gap)||w.gap<1||w.gap>6)return false;
    const sounds=w.ep>1||w.ep===1&&(w.part||s.phase==='pairs');
    if(sounds){
      if(w.roll.length!==4||new Set(w.roll).size!==4||w.roll.some(k=>!places.includes(k))||s.phase!=='pairs'&&w.matched!==4)return false;
    }else if(w.roll.length||w.matched||w.miss||w.help)return false;
    const editing=w.ep>3||w.ep===3&&(w.part||s.phase==='splice');
    if(editing){
      if(w.cuts.length!==5||new Set(w.cuts).size!==5||!w.cuts.includes('gap')||!w.roll.every(k=>w.cuts.includes(k)))return false;
      if(s.phase!=='splice'&&!playable(w))return false;
    }else if(w.cuts.length)return false;
    if(s.phase==='serial'){
      const q=G.lines(s).findIndex(l=>l.key===keys[w.ep]);
      if(q>=0&&(s.line>q||s.line===q&&s.reply!=null)!==!!s.flags[keys[w.ep]])return false;
    }
    return true;
  }
  const playable=w=>w.cuts[0]!=='gap'&&w.cuts[4]!=='gap';
  const stamp=s=>active(s)?(s.winter.ep===6?'冬日终章':'冬日 '+episodes[s.winter.ep][0]):s.free?'自由散步':G.days[s.day][0];
  function storyBar(s,bg){
    const places={meal:'青春广场',radio:'社团值班室',bridge:'长桥',boat:'白石桥',book:'图书馆',tea:'i 创街',lake:'明远湖畔',loom:'一教连廊',night:'晚间',farewell:'江安东门'};
    $('.datebar span').textContent=places[bg]||episodes[s.winter.ep][2];
    if(s.winter.ep===5&&bg!=='farewell'&&bg!=='bridge'){
      $('.datebar b').textContent=bg==='night'?'01.17':bg==='book'?'寒假 · 三月':'三月';
    }
  }
  const enter=()=>{G.s.winter??=make();G.go('season')};
  const leave=()=>G.go(G.s.free?'walk':'end');
  function begin(i){
    const s=G.s,w=s.winter;
    if(i>w.ep||i>=6)return;
    function run(){
      if(i<w.ep){
        s.log=s.log.filter(([day])=>day>=-i);
        keys.slice(i).forEach(key=>delete s.flags[key]);
        if(i<=1)Object.assign(w,make());
        if(i<=3){w.cuts=[];w.gap=3}
      }
      G.spring.drop(s);w.ep=i;w.part=0;
      G.go('serial');
    }
    if(i<w.ep)G.ask('重读第 '+(i+1)+' 话？后面的冬日选择、春季与值班进度会改写。秋日回信、自由散步和已收录的结局保留。','重读',run);
    else run();
  }
  function transition(){
    const w=G.s.winter;
    if(!w.part&&w.ep===1)return '听音辨景';
    if(!w.part&&w.ep===3)return '剪辑录音';
    return w.ep===5?'听见春天':'收好这一话';
  }
  // Save only complete segments. Names and input text stay out of the markers.
  const readId=(s,through)=>{
    const w=s.winter,f=s.flags;
    const bits=[w.ep,w.part,...keys.slice(0,w.ep+Number(through)).map(k=>f[k]||'')];
    if(w.ep===1&&w.part)bits.push(w.help?'h':w.miss?'m':'c');
    if(w.ep>3||w.ep===3&&w.part)bits.push(w.gap,...w.cuts);
    if(w.ep===2)bits.push(['start','last','random'].indexOf(f.bookmark)+1);
    return bits.join('.');
  };
  function skipTo(s,lines){
    if(s.phase!=='serial'||s.reply||!s.winter.read?.length)return -1;
    const question=lines.findIndex(l=>l.options);
    if(question===s.line)return -1;
    const ahead=question>s.line;
    const target=ahead?question:lines.length-1;
    return target>s.line&&s.winter.read.includes(readId(s,!ahead))?target:-1;
  }
  function next(){
    const s=G.s,w=s.winter;
    w.read??=[];
    for(const key of [readId(s,false),readId(s,true)])if(!w.read.includes(key))w.read.push(key);
    if(w.read.length>500)w.read.splice(0,w.read.length-500);
    if(!w.part&&w.ep===1){
      const list={street:['bridge','meal','play','lake'],room:['tea','book','loom','meal'],wait:['boat','play','lake','loom']};
      w.roll=list[s.flags.wl];
      for(let i=3;i>0;i--){const j=Math.floor(Math.random()*(i+1));[w.roll[i],w.roll[j]]=[w.roll[j],w.roll[i]]}
      G.go('pairs');return;
    }
    if(!w.part&&w.ep===3){
      w.cuts=w.roll.slice();w.cuts.splice(2,0,'gap');G.go('splice');return;
    }
    w.ep++;w.part=0;
    if(w.ep===6){
      G.meta.volumes[outcome(s)]=true;G.write('shelf',G.meta);G.go('coda');
    }else G.go('season');
  }
  const proceed=()=>{G.s.winter.part=1;G.go('serial')};
  const details=()=>Object.entries(outcomes).map(([id,[title,line,hint]],i)=>`<details><summary>0${i+1}　${G.meta.volumes[id]?title:'未收听　·　查看线索'}</summary><p>${G.meta.volumes[id]?line:hint}</p></details>`).join('');
  function season(){
    const s=G.s,w=s.winter;
    G.start('season','radio',null);G.unlock('radio');
    scene.innerHTML=`<section class="transcript paper">
      <div class="volume"><span>冬日篇　/　${G.endings[s.ending][0]} 之后</span><i></i><b>${w.ep} / 6</b></div>
      <h2>请在嘀声后留言</h2><p>汐音借到一部旧电话。她想和你录一段声音，留给三月回到江安的人。</p>
      <div class="episodes">${episodes.map(([day,name,place],i)=>`<button data-ep="${i}" ${i>w.ep?'disabled':''} class="${i===w.ep?'current':''}"><b>0${i+1}</b><span>${name}</span><small>${day}</small>${icon(i>w.ep?'mail':i<w.ep?'check':'play')}</button>`).join('')}</div>
      <div class="actions">${btn('back',s.free?'回到地图':'回到秋日','id="backFall"','bare')}${btn('play',w.ep===6?'重听尾声':w.ep?'继续下一话':'第一话','id="episode"','primary')}</div>
      <small>点已读章节可重选。剧中使用预录声音，不调用麦克风。</small>
    </section>`;
    all('[data-ep]').forEach(b=>b.onclick=()=>begin(+b.dataset.ep));
    $('#episode').onclick=()=>w.ep===6?G.go('coda'):begin(w.ep);
    $('#backFall').onclick=leave;
  }
  function coda(){
    const s=G.s,w=s.winter,id=outcome(s),[title,line]=outcomes[id];
    G.start('coda','farewell',null);G.unlock('farewell');G.music(null);
    scene.innerHTML=`<article class="transcript paper epilogue">
      <div class="volume"><span>冬日篇　/　余音 0${Object.keys(outcomes).indexOf(id)+1}</span><i></i><b>03.01</b></div>
      <h2>${title}</h2><p>${line}</p>
      ${deck('江安 · 现场录音')}
      <div class="soundlist">${w.cuts.map(nameOf).join('　·　')}</div>
      <div class="actions">${btn('play','听我们的剪辑','id="audition"','primary')}${btn('save','存为 WAV','id="toWave"')}</div>
      <p class="lastnote">「喂，${esc(s.name)}。是我。」</p>
      <button id="openSpring" class="broadcast">${icon('leaf')}<span><small>春季篇　·　全十二话</small>等风的人</span>${icon('arrow')}</button>
      <div class="actions">${btn('book','六话目录','id="chapterList"')}${btn('wind','自由散步','id="freeAgain"','primary')}</div>
      <small>声音文件只含四段环境声和你留下的停顿。</small>
    </article>`;
    wirePlayback(w);
    $('#chapterList').onclick=enter;
    $('#openSpring').onclick=G.spring.enter;
    $('#freeAgain').onclick=()=>{
      if(!s.free){s.free=true;s.at='bridge';s.picked=[];s.extra++}
      G.go('walk');
    };
  }
  const captions={
    bridge:'清脆的叮铃声。车从桥面另一边滑了过去。',lake:'一声高，一声低。相机来不及对准树上的小鸟。',
    tea:'杯底渐渐盛满，有一小串气泡浮起来。',book:'纸边摩擦，纸张一页一页向后翻。',
    meal:'瓷勺碰到碗沿。窗口那边在叫下一个号码。',loom:'一教的窗玻璃上，密密麻麻的小雨点。',
    play:'羽毛球碰上网线的声音，紧接着有人把它打回来。',boat:'水轻轻拍岸。小纸船被推向白色的桥墩。'
  };
  const nameOf=k=>k==='gap'?'留白':G.clipName(k);
  const deck=text=>`<div class="cassette"><div class="cassetteLabel"><span>${text}</span><span id="counter">00″</span></div>
    <div class="wheels"><i></i><div class="tapeWindow"><b></b></div><i></i></div>
    <div class="metre"><i></i></div></div>`;
  function transport(button){
    const signal=G.signal,wheels=$('.cassette'),meter=$('.metre i'),counter=$('#counter');
    let epoch=0,started=null,total=0,mark=()=>{};
    const original=button.innerHTML;
    function stop(){
      epoch++;recordings.stop();started=null;
      wheels.classList.remove('turning');button.innerHTML=original;meter.style.width='0%';counter.textContent='00″';mark(-1);
    }
    G.pauseRadio=stop;
    G.dispose(()=>{stop();G.pauseRadio=null});
    G.on(document,'visibilitychange',()=>{if(document.hidden)stop()});
    G.on($('#sound'),'click',()=>{if(!prefs.sound)stop()});
    G.loop(()=>{
      if(started==null)return;
      if(!prefs.sound||!prefs.volume){stop();return}
      const t=G.audio().currentTime-started;
      meter.style.width=G.clamp(t/total*100,0,100)+'%';counter.textContent=String(Math.floor(t)).padStart(2,'0')+'″';
      mark(t);
    });
    async function listen(source,update=()=>{}){
      const running=started!=null;
      stop();if(running)return;
      if(!prefs.sound||!prefs.volume){G.toast('游戏已静音。可以看线索，或在设置里打开声音。');return}
      const ticket=epoch;
      try{
        G.audio();
        const buffer=await source();
        if(ticket!==epoch||signal.aborted||document.hidden||!prefs.sound)return;
        mark=update;total=buffer.duration;
        started=await recordings.play(buffer,stop);
        if(started==null){stop();return}
        wheels.classList.add('turning');button.innerHTML=icon('pause')+'停止';
      }catch{if(!signal.aborted){stop();G.toast('暂时无法播放，仍可看文字线索继续。')}}
    }
    return {listen,stop};
  }
  function pairs(){
    const w=G.s.winter;
    G.start('pairs','lake',null);
    scene.innerHTML=`<section class="transcript paper matching">
      <div class="volume"><span>现场录音　/　听音辨景</span><i></i><b id="tally"></b></div>
      <h2>这是哪儿的声音？</h2>
      ${deck(phrase[G.s.flags.wl])}
      <div class="actions">${btn('play','听这段','id="hearClip"','primary')}${btn('book','看文字线索','id="caption"')}</div>
      <p id="clue" role="status"></p>
      <div class="labels">${places.map(k=>`<button data-loc="${k}">${G.item(sites[k][3])}<span>${sites[k][0]}</span></button>`).join('')}</div>
      <div id="found"></div>
      <div class="actions">${btn('heart','交给汐音','id="herTurn"','bare')}${btn('arrow','听下一段','id="nextClip"','primary')}</div>
    </section>`;
    const transportBox=transport($('#hearClip')),msg=$('#clue');
    let key='',done=false;
    const clue=()=>{msg.textContent=captions[key]};
    function progress(){
      $('#tally').textContent=w.matched+' / 4';
      $('#found').innerHTML=w.roll.map((k,i)=>`<span>${i<w.matched?nameOf(k):'·　·'}</span>`).join('');
      $('#nextClip').disabled=!done;$('#nextClip').innerHTML=icon('arrow')+(w.matched===4?'交还场记':'听下一段');
      $('#herTurn').disabled=w.matched===4;
      all('[data-loc]').forEach(b=>{
        const k=b.dataset.loc;b.disabled=done||w.roll.slice(0,w.matched).includes(k);b.classList.toggle('marked',done&&key===k);
      });
    }
    function fresh(){
      done=w.matched===4;key=w.roll[Math.min(3,w.matched)];
      if(done)msg.textContent='四段都记好了。把这张纸翻过来看看吧。';
      else if(!prefs.sound||!prefs.volume)clue();
      else msg.textContent='听一段录音，选出你和汐音当时所在的地方。';
      progress();
    }
    $('#hearClip').onclick=()=>transportBox.listen(()=>recordings.decode(key));
    $('#caption').onclick=clue;
    all('[data-loc]').forEach(b=>b.onclick=()=>{
      if(done)return;
      if(b.dataset.loc!==key){
        w.miss++;msg.textContent='「再听听？我记得……」'+captions[key];
        b.disabled=true;G.save();return;
      }
      w.matched++;done=true;msg.textContent='「是'+sites[key][0]+'。记好啦，这段叫『'+nameOf(key)+'』。」';
      progress();G.save();
    });
    $('#nextClip').onclick=()=>{transportBox.stop();if(w.matched===4)proceed();else fresh()};
    $('#herTurn').onclick=()=>{transportBox.stop();w.help=true;w.matched=4;proceed()};
    fresh();
  }
  // A real silent section between four trimmed recordings, kept independent of the piano tape.
  async function arrange(w){
    const selected=w.cuts.slice(),gap=w.gap;
    const clips=await Promise.all(selected.map(k=>k==='gap'?null:recordings.decode(k)));
    const starts=[],rate=44100;
    let t=.1;
    for(const clip of clips){starts.push(t);t+=clip?clip.duration:gap}
    const ctx=new OfflineAudioContext(2,Math.ceil((t+.18)*rate),rate);
    clips.forEach((buffer,i)=>{
      if(!buffer)return;
      const player=ctx.createBufferSource();player.buffer=buffer;player.connect(ctx.destination);player.start(starts[i]);
    });
    return {starts,buffer:await ctx.startRendering()};
  }
  function wirePlayback(w){
    const signal=G.signal,player=transport($('#audition'));
    const focus=t=>all('[data-cut]').forEach((b,i)=>b.classList.toggle('hearing',t>=0&&t>=b.from&&t<b.until));
    $('#audition').onclick=()=>player.listen(async()=>{
      const {starts,buffer}=await arrange(w);
      if(!signal.aborted)all('[data-cut]').forEach((b,i)=>{b.from=starts[i];b.until=starts[i+1]||buffer.duration});
      return buffer;
    },focus);
    $('#toWave').onclick=async e=>{
      const button=e.currentTarget;button.disabled=true;
      try{
        const {buffer}=await arrange(w);if(signal.aborted)return;
        const url=URL.createObjectURL(G.wav(buffer));
        const a=document.createElement('a');a.download='江安慢信-请在嘀声后留言.wav';a.href=url;a.click();
        setTimeout(()=>URL.revokeObjectURL(url),5000);
      }catch{if(!signal.aborted)G.toast('导出未成功，故事可以继续。')}
      finally{button.disabled=false}
    };
    return player;
  }
  function splice(){
    const s=G.s,w=s.winter;
    G.start('splice','radio',null);
    scene.innerHTML=`<section class="transcript paper cutting">
      <div class="volume"><span>节目小样　/　剪辑台</span><i></i><b>12 · 24</b></div>
      <h2>把停顿剪进去</h2>
      ${deck(phrase[s.flags.wl])}
      <p id="editorNote">点两张纸条交换位置。把留白放在两段声音中间。</p>
      <div id="timeline"></div>
      <label class="gapLine">留白<input type="range" min="1" max="6" id="pauseLength" value="${w.gap}"><b id="pauseLabel"></b></label>
      <small id="advice"></small>
      <div class="actions">${btn('play','试听','id="audition"')}${btn('save','存为 WAV','id="toWave"')}${btn('arrow','剪好了','id="acceptCut"','primary')}</div>
      <small>导出的是环境声小样。汐音会记得你留了几秒。</small>
    </section>`;
    let selected=null;
    const player=wirePlayback(w);
    function draw(){
      $('#pauseLabel').textContent=w.gap+' 秒';
      $('#timeline').innerHTML=w.cuts.map((key,i)=>`<button data-cut="${i}" class="${key==='gap'?'gap':''}" aria-pressed="${selected===i}"><small>0${i+1}</small>${key==='gap'?icon('pause'):G.item(sites[key][3])}${nameOf(key)}</button>`).join('');
      $('#advice').textContent=!playable(w)?'「把空白往中间挪一挪。要能听到它的两头。」':s.flags.wd==='answer'?(w.gap<3?'「这么短，只够换气。这版我们先不说话吧。」':'「够了。你先问。我能等一下，再慢慢回答。」'):'「闭上眼睛，会觉得从这个地方走到了下一个地方。」';
      $('#acceptCut').disabled=!playable(w);
      all('[data-cut]').forEach(b=>b.onclick=()=>{
        player.stop();const i=+b.dataset.cut;
        if(selected===null)selected=i;
        else{[w.cuts[i],w.cuts[selected]]=[w.cuts[selected],w.cuts[i]];selected=null;G.save()}
        draw();$('[data-cut="'+i+'"]').focus({preventScroll:true});
      });
    }
    $('#pauseLength').oninput=e=>{player.stop();w.gap=Number(e.target.value);draw();G.save()};
    $('#acceptCut').onclick=()=>{if(playable(w))proceed()};
    draw();
  }
  const render=phase=>({season,pairs,splice,coda})[phase]();
  Object.assign(W,{valid,skipTo,stamp,next,storyBar,enter,details,render,transition});
})(JA);
