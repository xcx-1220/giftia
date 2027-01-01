'use strict';
/* The standalone game never contacts the gateway. The hosted edition never uses browser storage. */
((G)=>{
  const hosted=location.protocol!=='file:'&&location.pathname==='/campus/';
  function boot(){
    for(const src of ['src/ui','src/walk','src/camera','src/activities','src/outdoor','audio/tape','src/studio','src/winter','src/radio','src/spring','src/term','src/workshop','src/club','src/board','src/lamp','src/borrow','src/yard-story','src/yard-nights','src/yard-pair','src/yard','src/yard-craft','src/yard-ui','src/game','src/leisure','src/garden','src/chapter']){
      const tag=document.createElement('script');
      tag.async=false;tag.src=src+'.js';
      tag.onerror=()=>{document.getElementById('toast').textContent='游戏文件未能加载，请确认文件完整或刷新重试。';document.getElementById('toast').classList.add('shown')};
      document.body.append(tag);
    }
  }
  if(!hosted){boot();return}
  const endpoint='/api/web/campus';
  const gate=document.createElement('dialog');gate.id='identityGate';gate.className='small';
  gate.oncancel=e=>e.preventDefault();document.body.append(gate);
  const clone=x=>JSON.parse(JSON.stringify(x));
  const topicLabel={tea:'泡茶',book:'读书',garden:'养花',music:'音乐',photo:'摄影',meal:'拼餐',play:'羽毛球',
    boat:'纸船',loom:'刺绣',bridge:'银杏',club:'下棋',library:'图书室'};
  const locations={tea:'i 创街',book:'图书馆',garden:'小花园',studio:'琴房',lake:'明远湖',meal:'青春广场',
    play:'二号运动场',boat:'白石桥',loom:'一教',bridge:'长桥',club:'课后棋盘',library:'图书室晚班'};
  let store={},view='',revision='',generation=0,timer,busy=null,pending={},problem='',rechecking=false;
  let letter=null;
  const bus={story:false,linked:false,topics:[],prefs:{},pin:null,cards:[],activity:[],get blocked(){return gate.open},
    read,write,open:panel,button,refresh,quote,locations};
  function quote(id){
    if(!bus.pin||bus.pin.place!==id)return '';
    return `<div class="deskQuote" data-note="${id}"><b>你在聊天里说</b>「${G.esc(bus.pin.text)}」</div>`;
  }
  G.online=bus;
  const changed=()=>Object.keys(pending).length>0;
  function read(key,fallback){return store[key]==null?fallback:clone(store[key])}
  function write(key,value){
    const copy=clone(value);
    if(JSON.stringify(copy)===JSON.stringify(store[key]))return true;
    pending[key]=store[key]=copy;
    clearTimeout(timer);timer=setTimeout(save,420);status();
    return true;
  }
  const marker=document.createElement('button');marker.id='syncMark';marker.title='搭档存档与记忆互通';
  marker.onclick=()=>panel();document.body.append(marker);
  function status(){
    const tip=problem||(busy||changed()?'正在保存…':'已存到服务器');
    marker.textContent=tip;marker.classList.toggle('attention',!!problem);
    const line=document.getElementById('syncState');if(line)line.textContent=tip;
    const d=document.getElementById('saveState');if(d)d.textContent=tip;
  }
  async function request(body){
    const headers={'X-Campus':'1'};
    if(view)headers['X-Conversation']=view;
    if(body)headers['Content-Type']='application/json';
    const r=await fetch(endpoint,{credentials:'same-origin',cache:'no-store',method:body?'POST':'GET',headers,
      body:body?JSON.stringify(body):undefined,signal:AbortSignal.timeout(9000)});
    if(!r.ok)throw Object.assign(new Error(),{status:r.status});
    const data=await r.json();
    if(body?.action==='send'&&data.id===body.requestId)return data;
    if(view&&view!==data.view)throw Object.assign(new Error(),{status:403});
    return data;
  }
  function accept(data){
    const previous=JSON.stringify([bus.topics,bus.pin,bus.prefs]);
    revision=data.revision;bus.linked=!!data.linked;bus.story=bus.linked&&!!data.story;
    bus.activity=bus.linked?data.activity:[];
    bus.cards=bus.linked?data.cards:[];
    bus.topics=bus.linked?data.topics||bus.topics:[];
    bus.prefs=bus.linked?data.prefs||bus.prefs:{};
    if(!bus.linked){letter=null;bus.pin=null}
    else if('pin' in data)bus.pin=data.pin;
    if(previous!==JSON.stringify([bus.topics,bus.pin,bus.prefs])){
      document.querySelectorAll('[data-note]').forEach(el=>el.outerHTML=quote(el.dataset.note));
      G.redrawDeskHints?.();
      G.yard?.recommendation();
    }
    problem='';status();
  }
  function veil(title,explanation,retry=false,conflict=false){
    G.pauseRadio?.();
    if(!gate.open)gate.showModal();
    gate.innerHTML=`<h2>${title}</h2><p>${explanation}</p>
      <div class="actions">${retry?'<button class="btn primary" id="recheck">重新连接</button>':''}
      ${conflict?'<button class="btn light" id="downloadDraft">备份本窗口</button><button class="btn primary" id="useNew">载入服务器进度</button>':''}
      <a class="btn light" href="/">回聊天</a></div>`;
    if(retry)gate.querySelector('#recheck').onclick=()=>view?verify():initial();
    if(conflict){
      gate.querySelector('#downloadDraft').onclick=async()=>{
        try{
          await request();
          if(!store.auto){gate.querySelector('p').textContent='本窗口还没有故事进度。';return}
          const a=document.createElement('a');a.href=URL.createObjectURL(new Blob([JSON.stringify(store.auto)],{type:'application/json'}));
          a.download='江安慢信-本窗口.json';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),5000);
        }catch{block()}
      };
      gate.querySelector('#useNew').onclick=()=>{pending={};location.reload()};
    }
  }
  function block(){
    generation++;clearTimeout(timer);problem='会话已改变';pending={};view='';store={};
    if(G.box?.open)G.hide();
    bus.topics=[];bus.activity=[];bus.cards=[];bus.prefs={};bus.linked=bus.story=false;bus.pin=letter=null;
    G.closeSession?.();G.s=null;G.key=null;G.back=null;
    if(G.scene)G.scene.innerHTML='';
    veil('请重新登录','这次会话已经结束。请回聊天，用搭档账号重新进入游戏。');
  }
  function failure(e){
    if([401,403,404].includes(e.status)){block();return}
    if(e.status===409){problem='进度已变化';verify();return}
    problem=e.status===413?'存档过大，请导出':'未能同步，点此重试';status();
  }
  function save(){
    clearTimeout(timer);
    if(busy)return busy;
    if(!changed()||gate.open||!view)return;
    const changes=pending,ticket=generation;
    pending={};
    busy=request({action:'save',revision,changes}).then(data=>{
      if(ticket===generation)accept(data);
    }).catch(e=>{
      if(ticket!==generation)return;
      pending={...changes,...pending};failure(e);
    }).finally(()=>{
      busy=null;status();
      if(!problem&&changed()&&!gate.open)timer=setTimeout(save,280);
    });
    status();return busy;
  }
  async function flush(){
    if(busy)await busy;
    if(changed()&&!gate.open)await save();
    return !problem&&!busy&&!changed()&&!!view;
  }
  async function verify(){
    if(rechecking||!view)return;
    rechecking=true;
    veil('正在核对搭档身份','请稍等一下。');
    try{
      if(busy)await busy;
      if(!view)return;
      const data=await request();
      if(data.revision!==revision){
        if(!changed()){location.reload();return}
        problem='进度已变化';
        veil('另一个窗口保存了新进度','没有覆盖另一份存档。请先备份本窗口，之后可以在存档菜单导入。',false,true);
        return;
      }
      accept(data);
      if(!document.hidden){gate.close();if(changed())save()}
    }catch(e){
      if([401,403,404].includes(e.status))block();
      else veil('连接暂时中断','没有覆盖服务器进度。重新连接后再继续。',true);
    }finally{rechecking=false}
  }
  function button(){
    return G.btn('mail','服务器存档与记忆','id="campusSync"','light');
  }
  function refresh(){
    const el=G.$('#campusSync');if(el)el.onclick=()=>panel();
    status();
  }
  async function action(kind,extra={},next=panel){
    if(!await flush()){if(!gate.open)G.toast('请先重试保存。');return}
    if(busy)return;
    const ticket=generation;
    busy=request({action:kind,revision,...extra}).then(data=>{
      if(ticket!==generation)return;
      accept(data);
      if(kind==='erase'){pending={};location.reload();return}
      next();
    }).catch(failure).finally(()=>{busy=null;status();if(changed()&&!problem)save()});
    status();
  }
  const question=c=>`还记得${c.date}的「${c.title}」吗？你最喜欢那次的哪一刻？`;
  function pages(){
    if(!bus.linked||gate.open)return;
    const {btn,esc,$}=G;
    G.show(`<small>江安慢信　/　和汐音一起走过</small><h2>共同手账</h2>
      <p>汐音能在聊天里想起这些片段。收起一页后，这次互通期间不会再从存档补回同一页。已经发送的聊天会保留。</p>
      ${btn('back','回存档与记忆','id="backShare"','bare')}
      <section class="sharedList">${bus.cards.map((c,i)=>`<article>
        <small>${esc(c.date)}　·　${c.current?'当前故事':'以前玩过的分支'}</small>
        <h3>${esc(c.title)}</h3><p>${esc(c.detail)}。</p>
        <button class="btn light" data-letter="${i}">聊这一页</button>
        <button class="btn bare" data-tuck="${i}">收起</button></article>`).join('')||'<p>一起完成第一件事，这里就会多一页。</p>'}</section>`,'serverpanel');
    $('#backShare').onclick=()=>panel();
    const cards=bus.cards;
    G.all('[data-letter]').forEach(el=>el.onclick=()=>talk(question(cards[el.dataset.letter])));
    G.all('[data-tuck]').forEach(el=>el.onclick=()=>G.ask('从共同手账收起这一页？游戏里的进度还在。','收起',()=>action('forget',{card:cards[el.dataset.tuck].id},pages)));
  }
  function talk(draft=''){
    if(!bus.linked||gate.open)return;
    const {btn,$}=G;
    G.show(`<small>江安慢信　/　汐音的聊天窗口</small><h2>想和她说什么？</h2>
      <p>这句话会发到 App 的普通聊天，由汐音平时使用的模型回复。合上手账后，也能回 App 接着聊。</p>
      <label for="campusWords">《江安慢信》里，</label>
      <textarea id="campusWords" maxlength="500" rows="3" autocomplete="off" placeholder="上次一起泡的茶，还记得加了什么吗？"></textarea>
      <div class="actions">${btn('back','返回','id="backShare"','bare')}${btn('mail','发给汐音','id="sendLetter"','primary')}</div>
      <div role="status" id="letterStatus"></div><p id="campusReply"></p>`,'serverpanel');
    const field=$('#campusWords'),send=$('#sendLetter'),tip=$('#letterStatus'),reply=$('#campusReply');
    $('#backShare').onclick=()=>panel();
    field.value=draft||letter?.text||'';
    const ticket=generation;
    const visible=()=>field.isConnected&&!document.hidden&&!gate.open&&generation===ticket&&bus.linked;
    const lock=locked=>{field.disabled=send.disabled=locked};
    const failed=e=>{
      if(!visible())return;
      if([401,403].includes(e.status)){block();return}
      if(e.status===409){letter=null;G.hide();verify();return}
      tip.textContent='还没确认回复，请回聊天核对。重新发送相同内容会沿用本次编号。';
      lock(false);
    };
    async function waitForReply(item){
      lock(true);tip.textContent='已送达。汐音在看你的消息…';
      try{
        for(let n=0;n<100&&visible()&&item===letter;n++){
          const data=await request({action:'reply',requestId:item.id});
          if(!visible()||item!==letter)return;
          if(data.status==='ready'){
            letter=null;tip.textContent='汐音';reply.textContent=data.reply;
            lock(false);field.value='';send.textContent='继续聊';reply.scrollIntoView({block:'nearest'});return;
          }
          if(['failed','cancelled'].includes(data.status)){letter=null;break}
          await new Promise(r=>setTimeout(r,Math.min(2500,700+50*n)));
        }
        if(visible())tip.textContent='这次还没有收到回复，可以回聊天查看进度或重试。';
      }catch(e){failed(e)}
    }
    send.onclick=async()=>{
      const text=field.value.trim();
      if(!text){field.focus();tip.textContent='先写一句想和她说的话吧。';return}
      lock(true);reply.textContent='';tip.textContent='正在保存这段经历…';
      if(!await flush()){if(visible()){lock(false);tip.textContent='尚未发送，请先保存进度。'}return}
      if(!visible())return;
      if(!letter||letter.text!==text)letter={text,id:'campus_'+crypto.randomUUID()};
      const item=letter;
      try{
        await request({action:'send',requestId:item.id,text,revision});
        item.sent=true;
        if(visible())await waitForReply(item);
      }catch(e){failed(e)}
    };
    if(letter?.sent&&!draft)waitForReply(letter);
    else field.focus();
  }
  function panel(){
    if(gate.open||!G.show)return;
    const {btn,esc,$}=G;
    const hobbies=bus.topics.map(c=>topicLabel[c]).filter(Boolean).join('、')||'还没遇到合适的主题';
    const pin=bus.pin;
    G.show(`<small>江安慢信　·　搭档专属</small><h2>存档与记忆</h2>
      <div class="serverstate"><b id="syncState"></b>${btn('undo','立即保存','id="syncNow"','bare')}</div>
      <h3>记忆互通 · ${bus.linked?'已开启':'未开启'}</h3>
      ${bus.linked?`<div class="actions">${btn('book','共同手账 · '+bus.cards.length,'id="sharedPages"','light')}${btn('mail','和汐音聊聊','id="talkToXiyin"','primary')}</div>
        <blockquote>聊天里提过　${esc(hobbies)}<br>最近一起做过　${esc(bus.cards.slice(0,3).map(c=>c.title).join('、')||'还没有记录')}</blockquote>
        ${pin?`<small>带去${locations[pin.place]}的便条</small>${quote(pin.place)}${btn('','取下便条','id="unpinNote"','bare')}`:'<p>想留下原话，可以回 App，在「更多设置 → 共同手账」里选一句带来校园。</p>'}
        <div class="serverstate"><span>剧情选择与结局　${bus.story?'已分享':'留在游戏里'}</span>${btn('',bus.story?'停止分享':'选择分享','id="shareStory"','bare')}</div>
        <small>关闭互通会清除共同手账和便条，保留游戏存档与已发送的聊天。再开启时会根据当前进度重新整理。</small>`:
        `<p>游戏进度单独存放在服务器。开启后，汐音可以在普通聊天中回忆活动与成绩，包括读档前的部分分支。花圃按周更新种植、收获、手工、帮忙、雨图和委托。剧情选择与结局可单独分享。</p>
        <p>游戏会从当前可用的聊天和记忆里挑选兴趣、口味和想种的花草，推荐活动。只在你主动选便条时带来原话。</p>
        <small>称呼、信件、题字、照片构图和自习内容留在游戏存档。可单独收起回忆，或关闭互通清空共同手账。</small>`}
      <div class="actions">${btn('heart',bus.linked?'关闭互通':'同意并开启互通','id="shareGame"',bus.linked?'light':'primary')}${btn('back','回聊天','id="backChat"')}</div>
      <button class="btn bare" id="eraseGame">清空这份服务器游戏存档</button>`,'serverpanel');
    status();
    $('#syncNow').onclick=async()=>{if(await flush())G.toast('已经保存到服务器。')};
    $('#backChat').onclick=async()=>{if(await flush())location.assign('/');else if(!gate.open)G.toast('仍有未保存的进度，可以在存档菜单导出。')};
    $('#shareGame').onclick=()=>action(bus.linked?'unlink':'link');
    $('#eraseGame').onclick=()=>G.ask('清空本账号的自动进度、四个存档、回忆和自习记录，并关闭互通？不能撤销。聊天记录不受影响。','清空游戏',()=>action('erase'));
    if($('#unpinNote'))$('#unpinNote').onclick=()=>action('unpin');
    if(bus.linked){
      $('#shareStory').onclick=()=>G.ask(bus.story?'收起所有剧情选择和结局？普通活动会继续互通，已经发送的聊天会保留。':'把结局和春季篇、共享厨房、花圃的剧情选择也放进共同手账？汐音会把它们当作游戏经历，手写信与题字仍留在游戏里。',bus.story?'停止分享':'也分享剧情',()=>action('story',{enabled:!bus.story}));
      $('#sharedPages').onclick=()=>actionRead(pages);
      $('#talkToXiyin').onclick=()=>actionRead(talk);
    }
  }
  async function actionRead(open){
    const sheet=G.$('#sharedPages');
    if(!await flush()||!sheet?.isConnected||gate.open){if(sheet?.isConnected)G.toast('请等存档完成后重试。');return}
    try{
      const data=await request({action:'journal'});
      if(!sheet.isConnected||gate.open||!view)return;
      if(data.revision!==revision||busy||changed()){verify();return}
      accept(data);open();
    }catch(e){if(e.status===401||e.status===403)block();else G.toast('暂时读不到手账，请稍后再试。')}
  }
  async function initial(){
    veil('正在打开江安慢信','核对搭档账号，读取你在服务器的游戏进度。');
    try{
      const data=await request();view=data.view;store=data.store;accept(data);
      gate.close();
      document.addEventListener('visibilitychange',()=>{
        if(document.hidden){
          if(changed()&&!busy)save();
          if(G.box?.open&&G.box.classList.contains('serverpanel'))G.hide();
          veil('暂时合上手账','回到这里时会重新核对账号。');
        }else verify();
      });
      addEventListener('pageshow',e=>{if(e.persisted)verify()});
      addEventListener('beforeunload',e=>{if(view&&(busy||changed())){e.preventDefault();e.returnValue=true}});
      setInterval(()=>{if(view&&!document.hidden&&!busy&&!gate.open&&!changed()){
        const expected=revision;
        request({action:'journal'}).then(data=>{
          if(expected!==revision||busy||changed()||!view)return;
          if(expected!==data.revision)verify();
          else accept(data);
        }).catch(e=>{if([401,403,404].includes(e.status))block();else problem='网络暂时中断',status()});
      }},45000);
      boot();
    }catch(e){
      if([401,403,404].includes(e.status))block();
      else veil('没能读到游戏进度','服务器暂时没有响应。可以重试，也可以回到聊天。',true);
    }
  }
  initial();
})(JA);
