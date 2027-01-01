'use strict';
((G)=>{
  const {$,all,esc,btn,icon,item,screen,scene,bar,box,prefs,sites,days,endings,go}=G;
  let auto=false;
  function story(){
    const s=G.s,lines=G.lines(s);
    const line=s.reply?{pose:s.phase==='chapter'&&s.day===6?-1:0,text:s.reply}:lines[s.line];
    const bg=lines.slice(0,s.line+1).reverse().find(l=>l.bg)?.bg||s.place;
    const illustrated=['rain','winter','piano','date','picnic','gift','radio','farewell','april','seedling','platform','quiet','lantern'].includes(bg)||s.phase==='serial'&&['date','quiet'].includes(bg);
    let pose=illustrated?-1:line.pose;
    if(!illustrated&&pose<0&&s.line>0)pose=lines.slice(0,s.line).reverse().find(l=>l.pose>=0)?.pose??-1;
    const speaker=line.speaker==='你'?s.name:line.speaker==='旁白'?'':line.name?'你':line.speaker||'汐音';
    const noContinue=line.options||line.name;
    const skip=s.phase==='spring'?G.spring.skipTo(s,lines):G.winter.skipTo(s,lines);
    if(noContinue)auto=false;
    if(s.line===0&&['intro','before','serial','spring','lampTalk'].includes(s.phase))auto=false;
    const air=bg==='rain'?'rain':['night','winter','date'].includes(bg)?'night':['book','tea','radio'].includes(bg)||['serial','spring','lampTalk'].includes(s.phase)?null:'sun';
    const same=screen.dataset.mode==='story'&&screen.dataset.bg===bg;
    G.start('story',bg,air);G.unlock(bg);
    if(s.phase==='spring')bar.querySelector('.datebar span').textContent=G.spring.caption(s);
    else if(s.phase==='serial')G.winter.storyBar(s,bg);
    else if(s.phase==='giving')bar.querySelector('.datebar span').textContent='靠窗的书架';
    else if(bg==='picnic')bar.querySelector('.datebar span').textContent='湖边野餐';
    else if(bg==='rain')bar.querySelector('.datebar span').textContent='一教避雨';
    else if(bg==='night'||bg==='date')bar.querySelector('.datebar span').textContent='明远湖畔';
    else if(bg==='piano')bar.querySelector('.datebar span').textContent='练琴房';
    if(line.options?.length===5)scene.classList.add('fifth');
    else scene.classList.remove('fifth');
    scene.innerHTML=`<div class="visual ${pose===-1?'empty':''} ${same?'present':''}">${pose>=0?G.portrait(pose):''}</div>
      <div class="say ${noContinue?'picking':''} ${line.options?.length>2?'long':''}">
      <section class="textpaper ${speaker?'':'narrative'}" ${noContinue?'':'role="button" tabindex="0" aria-label="下一句"'}>${speaker?`<div class="who">${esc(speaker)}</div>`:''}
        <div id="words" aria-live="polite"></div>
        ${line.name?`<form id="hello"><input id="name" maxlength="12" placeholder="你希望她怎么叫你？" aria-label="你的称呼" autocomplete="off" required>${btn('','告诉她','type="submit"','primary')}</form>`:''}
        ${noContinue?'':`<div class="keepgoing">${s.line===lines.length-1?nextText(s.phase):'继续'} ${icon('next')}</div>`}
      </section>
      ${line.options?`<div class="choices">${line.options.map(([label],i)=>`<button data-opt="${i}"><b>${i+1}</b>${esc(label)}${icon('arrow')}</button>`).join('')}</div>`:''}
      </div><div class="storyctl">${skip>=0?`<button id="skipRead">${icon('play')}跳过已读</button>`:''}<button id="clean">${icon('fullscreen')}赏景</button>${noContinue?'':`<button id="auto">${icon(auto?'pause':'play')}${auto?'暂停':'自动'}</button>`}</div>`;
    let elapsed=0,finished=false,visible=0;
    const speed=prefs.slow===2?54:29,words=$('#words'),text=line.text;
    const showLine=()=>{words.textContent=text;finished=true};
    if(!prefs.slow||!prefs.motion||noContinue)showLine();
    const logDay=s.phase==='lampTalk'?-19-s.spring.room.day:s.phase==='spring'?-7-s.spring.ep:s.phase==='serial'?-1-s.winter.ep:s.day;
    function log(){s.log.push([logDay,speaker||'旁白',text])}
    function advance(){
      if(screen.classList.contains('clean')){screen.classList.remove('clean');return}
      if(noContinue||box.open)return;
      if(!finished){showLine();elapsed=0;return}
      log();s.reply=null;
      G.fx();G.advance();
    }
    if(!finished||auto)G.loop(dt=>{
      elapsed+=dt;
      if(!finished){
        const end=Math.min(text.length,1+Math.floor(elapsed*speed));
        if(end!==visible){words.textContent=text.slice(0,end);visible=end}
        if(end===text.length){finished=true;elapsed=0}
      }else if(auto&&!noContinue&&elapsed>Math.max(1.6,text.length/9))advance();
    });
    const toggle=()=>{auto=false;screen.classList.toggle('clean');if($('#auto'))$('#auto').innerHTML=icon('play')+'自动'};
    $('.visual').onclick=advance;$('.textpaper').onclick=advance;
    $('#clean').onclick=toggle;
    if(skip>=0)$('#skipRead').onclick=()=>{
      auto=false;
      while(s.line<skip){
        const l=lines[s.line++];
        s.log.push([logDay,l.speaker==='你'?s.name:l.speaker,l.text]);
      }
      G.save();story();
    };
    if($('#auto'))$('#auto').onclick=()=>{auto=!auto;story()};
    if(line.name){
      const input=$('#name');input.focus();
      $('#hello').onsubmit=e=>{
        e.preventDefault();const name=input.value.trim();
        if(!name){input.focus();G.toast('告诉她一个称呼吧。');return}
        s.name=name;s.log.push([s.day,s.name,name+'。']);G.advance();
      };
    }
    if(line.options){
      all('[data-opt]').forEach(b=>b.onclick=()=>{
        log();const chosen=line.options[+b.dataset.opt];
        s.log.push([logDay,s.name,chosen[0]]);s.flags[line.key]=chosen[1];
        if(chosen[2]){
          s.reply=chosen[2];G.save();story();
        }else G.advance();
      });
    }
    G.key=e=>{
      if(e.key.toLowerCase()==='h')toggle();
      else if((e.key===' '||e.key==='Enter')&&!noContinue&&!e.target.closest('button')){e.preventDefault();advance()}
      else if(line.options&&/^[1-5]$/.test(e.key))all('[data-opt]')[+e.key-1]?.click();
    };
    G.back=()=>{if(screen.classList.contains('clean'))toggle();else G.menu()};
  }
  function nextText(phase){
    if(phase==='lampTalk')return G.s.spring.room.post?'关灯':'给读者选书';
    if(phase==='spring')return G.s.spring.part?'收好这页':G.spring.chapters[G.s.spring.ep][2];
    if(phase==='serial')return G.winter.transition();
    return ({intro:'去江安',before:'开始',after:'收好',chapter:'翻页',outing:'收拾好回去',giving:'夹进书里',finale:'听她说',epilogue:'尾声'})[phase]||'继续';
  }
  function desk(){
    const s=G.s,p=s.pages.at(-1);
    G.start('desk',s.place,'night');
    const next=s.free?'继续散步':s.day===12?'去写回信':'下一个下午';
    const note=s.free?'冬日番外':days[s.day][0]+'　/　第 '+s.day+' 页';
    const bloom=s.bloom?['','薄荷冒出了小芽','叶子展开了','等一对新叶','薄荷可以泡茶了'][s.bloom]||'薄荷又长出了新叶':'窗台上有一株薄荷';
    scene.innerHTML=`<div class="paper desk c${s.cover}"><div class="ribbon"></div>
      <div class="scrapbook">${item(sites[p.id][3])}<small>${note}</small><h2>${esc(p.title)}</h2></div>
      <div class="memo"><p>${esc(p.memory)}</p>
        <p class="quote">「${esc(p.response)}」</p>
        <small>—— 汐音，在${sites[p.id][0]}</small>
        <div class="dashes">${Array.from({length:12},(_,i)=>`<i class="${i<s.pages.length?'done':''}"></i>`).join('')}</div>
        <div class="actions">${btn('plant','去窗台','id="pot"')}${btn('arrow',next,'id="tomorrow"','primary')}</div>
        <small>${bloom}　·　<span id="saveState">${G.online?'正在保存…':'已存档'}</span></small>
        <button class="recorded" id="room">${icon('music')}已收录「${G.clipName(p.id)}」 · 去琴房</button>
      </div></div>`;
    G.online?.refresh();
    $('#tomorrow').onclick=G.nextDay;$('#pot').onclick=G.garden;$('#room').onclick=G.studio;
  }
  function seal(){
    const s=G.s;
    G.start('seal','book','sun');
    scene.innerHTML=`<div class="paper seal"><small>十二月六日　·　给汐音的回信</small><h2>想和她一起翻回哪一页？</h2>
      <div class="pagesgrid">${s.pages.slice(0,12).map((p,i)=>`<button data-pick="${i}">${item(sites[p.id][3])}<span>${days[p.day][0]}</span></button>`).join('')}</div>
      <p id="recall"></p>
      <textarea id="note" maxlength="72" placeholder="写一句你想让她读到的话。留空就用推荐的句子。" aria-label="写给汐音的话"></textarea>
      <div class="actions">${btn('music','琴房','id="musicRoom"')}${btn('pen','替我起个头','id="suggest"')}${btn('mail','封好，去长桥','id="seal"','primary')}</div></div>`;
    $('#musicRoom').onclick=G.studio;
    const textarea=$('#note');textarea.value=s.note;
    function update(){
      all('[data-pick]').forEach(b=>b.classList.toggle('selected',+b.dataset.pick===s.pick));
      const p=s.pages[s.pick];$('#recall').textContent=p.title+'　·　'+p.memory;
      textarea.placeholder=suggest();
    }
    function suggest(){return '汐音，写到「'+s.pages[s.pick].title+'」的时候，我想，如果明天还可以一起去就好了。'}
    all('[data-pick]').forEach(b=>b.onclick=()=>{s.pick=+b.dataset.pick;update();G.save()});
    textarea.oninput=()=>{s.note=textarea.value;G.save()};
    $('#suggest').onclick=()=>{if(textarea.value.trim())G.ask('换成这一页的推荐句子？','替换',suggestText);else suggestText()};
    function suggestText(){s.note=textarea.value=suggest();G.save()}
    $('#seal').onclick=()=>{s.note=textarea.value.trim()||suggest();go('finale')};
    update();
  }
  function end(){
    const s=G.s,[title,line]=endings[s.ending];
    G.start('end',s.ending==='date'?'date':s.ending==='duet'?'piano':['zine','inside','pals'].includes(s.ending)?'book':'night','night');
    scene.innerHTML=`<article class="paper ending">
      <small>第 ${Object.keys(endings).indexOf(s.ending)+1} 封回信　/　共七封</small>
      <h1>${title}</h1>
      <p>${line}</p>
      <div class="postmark">江安<br>12 · 06</div>
      <hr>
      <p>和${esc(s.name)}一起，去了 ${new Set(s.pages.slice(0,12).map(p=>p.id)).size} 个地方，留下 ${s.photos.length} 张照片。</p>
      <button id="letter" class="keepsake">${icon('mail')}拆开汐音写给你的信${icon('arrow')}</button>
      <button id="winter" class="broadcast">${icon('music')}<span><small>冬日篇　·　全六话</small>请在嘀声后留言</span>${icon('arrow')}</button>
      <div class="actions">${btn('undo','重选回信','id="retry"')}${btn('wind','自由散步','id="free"','primary')}</div>
      <div class="actions">${btn('book','翻手账','id="kept"','bare')}${s.tape?btn('music','去琴房','id="room"','bare'):''}${btn('home','回到标题','id="home"','bare')}</div>
      <small>自由散步时，也能从手账进入冬日篇。</small></article>`;
    if($('#room'))$('#room').onclick=G.studio;
    $('#letter').onclick=G.letter;
    $('#winter').onclick=G.winter.enter;
    $('#retry').onclick=()=>G.rewind(13);
    $('#free').onclick=()=>{s.free=true;s.at='bridge';s.picked=[];s.extra++;go('walk')};
    $('#kept').onclick=()=>G.journal();$('#home').onclick=G.home;
  }
  document.addEventListener('keydown',e=>{
    if(G.online?.blocked||box.open||e.isComposing||e.altKey||e.ctrlKey||e.metaKey)return;
    if(e.key==='Escape'&&G.s){e.preventDefault();(G.back||G.menu)();return}
    if(e.target.closest('input,textarea,select'))return;
    if(e.repeat&&G.s?.phase!=='game')return;
    G.key?.(e);
  });
  Object.assign(G,{story,desk,seal,end});
  G.boot();
})(JA);
