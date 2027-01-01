'use strict';
((G)=>{
  const {$,all,btn,icon,disc,scene,esc,item,clamp}=G;
  // Each packed rectangle owns a group of squares. The first four belong to the oranges.
  const rows=4,cols=5,orange=[0,1,5,6];
  function place(id,start,turn,bag){
    const x=start%cols,y=Math.floor(start/cols);
    const [w,h]=G.tokens[id].slice(1,3);
    const width=turn?h:w,height=turn?w:h;
    if(start<0||x+width>cols||y+height>rows)return;
    const cells=[];
    for(let j=0;j<height;j++)for(let i=0;i<width;i++){
      const n=start+j*cols+i;
      if(orange.includes(n)||bag.some(p=>p.cells.includes(n)))return;
      cells.push(n);
    }
    return {id,start,x,y,width,height,cells};
  }
  // Try both orientations, preserving the player's first choices wherever possible.
  function arrange(ids,bag=[]){
    if(bag.length===3)return bag;
    for(const id of ids){
      if(bag.some(t=>t.id===id))continue;
      for(let i=0;i<cols*rows;i++){
        for(const turn of [false,true]){
          const piece=place(id,i,turn,bag);
          if(!piece)continue;
          const result=arrange(ids,[...bag,piece]);
          if(result)return result;
        }
      }
    }
  }
  G.pack=()=>{
    const s=G.s,ids=G.available(s);
    G.start('packing','lake','sun');G.bar.hidden=true;
    let selected=2,turn=false,bag=[];
    scene.innerHTML=`<section class="packing paper">
      <div class="musichead"><div><small>汐音的邀约　·　不占出行次数</small><h2>去湖边野餐</h2></div>${disc('close','先回地图','later')}</div>
      <p>「橘子和杯子我带啦。你再挑三样。第一样留给我们一起玩，好不好？」</p>
      <div class="checkout"><div id="basket"></div>
        <div class="supplies"><small>选物品，再点篮子里的空格。点已放好的物品取出。</small>
          <div id="pantry"></div>
          <div class="packingrow"><button id="turn">${icon('undo')}转向</button><span id="size"></span><button id="repack">重新装</button></div>
        </div>
      </div>
      <div class="baghud"><span id="packedItems"></span><span id="packingHint" role="status"></span></div>
      <div class="actions">${btn('heart','请汐音帮忙','id="fillBasket"')}${btn('bag','提上篮子出发','id="picnicGo"','primary')}</div></section>`;
    const explain=msg=>$('#packingHint').textContent=msg;
    const occupied=id=>bag.some(p=>p.id===id);
    function preview(start){
      const piece=selected!=null&&place(selected,start,turn,bag);
      all('[data-spotid]').forEach(b=>b.classList.toggle('preview',!!piece&&piece.cells.includes(+b.dataset.spotid)));
    }
    function draw(){
      $('#pantry').innerHTML=ids.map(id=>`<button data-pack="${id}" aria-pressed="${selected===id}" class="${selected===id?'chosen':''} ${occupied(id)?'inside':''}">
        ${item(id)}<small>${G.tokens[id][0]}</small></button>`).join('');
      all('[data-pack]').forEach(b=>b.onclick=()=>{
        const id=+b.dataset.pack;
        if(occupied(id))bag=bag.filter(p=>p.id!==id);
        else if(bag.length===3){explain('装满啦。先取出一样试试。');return}
        selected=id;turn=false;draw();
      });
      const arrangeAt=(x,y,w,h)=>`grid-area:${y+1} / ${x+1} / span ${h} / span ${w}`;
      $('#basket').innerHTML=Array.from({length:20},(_,i)=>{
        if(orange.includes(i)||bag.some(p=>p.cells.includes(i)))return '';
        return `<button data-spotid="${i}" style="${arrangeAt(i%5,Math.floor(i/5),1,1)}" aria-label="放在第 ${Math.floor(i/5)+1} 行第 ${i%5+1} 列"></button>`;
      }).join('')+`<div class="mandarin"><span><i></i><i></i><i></i></span><small>汐音的橘子</small></div>`+bag.map((p,i)=>`<button data-unpack="${p.id}" style="${arrangeAt(p.x,p.y,p.width,p.height)}" aria-label="取出${G.tokens[p.id][0]}">${item(p.id)}<span>${i+1}</span></button>`).join('');
      all('[data-unpack]').forEach(b=>b.onclick=()=>$(`[data-pack="${b.dataset.unpack}"]`).click());
      all('[data-spotid]').forEach(b=>{
        const i=+b.dataset.spotid;
        b.onmouseenter=b.onfocus=()=>preview(i);
        b.onmouseleave=b.onblur=()=>preview(-100);
        b.onclick=()=>{
          if(selected==null){explain('篮子里已经有三样了。');return}
          const piece=place(selected,i,turn,bag);
          if(!piece){explain('这边挤了点。换个空格或转一转。');return}
          bag.push(piece);selected=bag.length<3?ids.find(id=>!occupied(id)):null;
          turn=false;draw();
        };
      });
      const token=G.tokens[selected];
      $('#turn').disabled=!token||token[1]===token[2];
      $('#size').textContent=token?token[0]+' '+(turn?token[2]+' × '+token[1]:token[1]+' × '+token[2]):'装好啦';
      $('#packedItems').textContent=bag.length+' / 3　'+bag.map(p=>G.tokens[p.id][0]).join('、');
      $('#picnicGo').disabled=bag.length!==3;
      explain(bag.length===3?'走吧，去找一棵有树荫的银杏。':'以点中的空格为左上角。');
    }
    $('#turn').onclick=()=>{turn=!turn;draw()};
    $('#repack').onclick=()=>{bag=[];turn=false;selected=2;draw()};
    $('#later').onclick=G.back=G.render;
    $('#fillBasket').onclick=()=>{
      const order=[...new Set([...bag.map(p=>p.id),selected,...ids])].filter(id=>id!=null);
      bag=arrange(order,bag)||arrange(order);
      selected=null;draw();explain('「几样东西挨在一起，路上就不晃了。」');
    };
    $('#picnicGo').onclick=()=>{
      if(bag.length!==3)return;
      s.basket=bag.map(p=>p.id);s.flags.picMint=s.bloom>=4?'yes':'no';G.go('outing');
    };
    G.key=e=>{if(e.key.toLowerCase()==='r')$('#turn').click()};
    draw();
  };
  // Independent of in-game time. Leaving the desk pauses the timer. No OS notifications.
  const key='reading';
  const minutes=[1,5,15,25,45,60];
  const format=n=>String(Math.floor(n/60)).padStart(2,'0')+':'+String(n%60).padStart(2,'0');
  const empty=()=>({goal:25,spent:0,task:'',total:0,times:0});
  function getClock(){
    const m=G.read(key,null);
    return m&&minutes.includes(m.goal)&&Number.isFinite(m.spent)&&m.spent>=0&&m.spent<=m.goal*60&&
      typeof m.task==='string'&&Number.isInteger(m.times)&&Number.isInteger(m.total)?m:empty();
  }
  G.study=()=>{
    const m=getClock();
    G.start('study','quiet',null);G.bar.hidden=true;G.unlock('quiet');
    let start=0,last=-1,done=false,playing=false,hidden=false;
    const total=()=>m.goal*60;
    const used=()=>clamp(m.spent+(start?(performance.now()-start)/1000:0),0,total());
    const persist=()=>G.write(key,{...m,spent:used()});
    const savePause=()=>{m.spent=used();start=0;persist()};
    const title=document.title;
    G.dispose(()=>{savePause();document.title=title;G.screen.classList.remove('resting')});
    scene.innerHTML=`<div class="quiet">
      <div class="hud studioright">${disc('music','打开背景音乐','readingSound')}${disc('fullscreen','只看她和时钟','unfold')}${disc('close','起身离开','leaveDesk')}</div>
      <div class="clockcard">
        <small>四川大学　·　江安图书馆</small>
        <h2>靠窗的两个座位</h2>
        <p id="whisper"></p>
        <div class="dial"><b id="timeLeft"></b><i></i></div>
        <input id="task" maxlength="32" autocomplete="off" aria-label="想做的事" placeholder="今天想做什么？可以留空">
        <div class="mins">${minutes.map(n=>`<button data-min="${n}">${n} 分</button>`).join('')}</div>
        <div class="actions">${btn('play','一起开始','id="focusGo"','primary')}${btn('undo','重新计时','id="zero"')}</div>
        <small id="focusInfo"></small>
      </div></div>`;
    const field=$('#task'),dial=$('#timeLeft'),stripe=$('.dial i'),toggle=$('#focusGo');
    field.value=m.task;
    const update=()=>{
      const sec=Math.max(0,Math.ceil(total()-used()));
      if(sec!==last){
        dial.textContent=format(sec);last=sec;
        document.title=(done?'这页读完了':format(sec))+' · 和汐音自习';
        stripe.style.width=100*(total()-sec)/total()+'%';
        if(start&&sec%10===0)persist();
      }
      if(!sec&&!done)finish();
    };
    function sync(){
      field.disabled=!!start;
      toggle.innerHTML=start?icon('pause')+'歇一会儿':done?icon('play')+'再坐一会儿':icon('play')+(m.spent?'继续':'一起开始');
      $('#whisper').textContent=done?['「我把书签放在这儿。走，去窗边看看湖。」','「你看完那一行就好。我先去接两杯水。」','「我看到了一个好奇怪的书名。等你忙完，我念给你听。」'][m.times%3]:
        start?'「嗯，我就在对面。书翻得慢也没关系。」':m.spent?'「我把书扣在这一页了。你慢慢来。」':'「书包放这边吧。你忙你的，我想把这章读完。」';
      $('#focusInfo').textContent=`一起坐满了 ${m.total} 分钟　·　退出座位时暂停${!start&&m.spent?'，进度已留好。':'。'}`;
      all('[data-min]').forEach(b=>{
        b.setAttribute('aria-pressed',+b.dataset.min===m.goal);
        b.disabled=!!start;
      });
      if(!done)update();
    }
    function finish(){
      done=true;start=0;m.spent=0;m.total+=m.goal;m.times++;
      persist();dial.textContent='00:00';stripe.style.width='100%';
      document.title='这页读完了 · 和汐音自习';
      hidden=false;G.screen.classList.remove('resting');
      sync();
    }
    function restart(goal=m.goal){
      done=false;m.goal=goal;m.spent=0;start=0;last=-1;persist();sync();
    }
    const replace=goal=>{
      if(!done&&used()>0){
        const resume=!!start;savePause();sync();
        G.ask('放下这一段，重新计时？之前坐满的时间会保留。','重新计时',()=>restart(goal));
        if(resume)G.on(G.box,'close',()=>{if(m.spent&&!done&&!start){start=performance.now();sync()}},{once:true});
      }else restart(goal);
    };
    all('[data-min]').forEach(b=>b.onclick=()=>{if(done||+b.dataset.min!==m.goal)replace(+b.dataset.min)});
    field.oninput=()=>{m.task=field.value;persist()};
    toggle.onclick=()=>{
      if(start)savePause();
      else{if(done)restart();start=performance.now();persist()}
      sync();
    };
    $('#zero').onclick=()=>replace(m.goal);
    $('#readingSound').onclick=e=>{
      playing=!playing;
      if(playing&&(!G.prefs.sound||!G.prefs.volume)){
        playing=false;G.toast('游戏已静音。请先在设置中开启声音并调高音量。');
      }
      G.music(playing?'theme':null);
      e.currentTarget.innerHTML=icon(playing?'music':'mute');
      e.currentTarget.setAttribute('aria-label',playing?'关闭背景音乐':'打开背景音乐');
    };
    $('#readingSound').innerHTML=icon('mute');
    const view=()=>{hidden=!hidden;G.screen.classList.toggle('resting',hidden)};
    $('#unfold').onclick=view;
    $('#leaveDesk').onclick=()=>G.s?G.render():G.home();
    G.back=()=>hidden?view():$('#leaveDesk').click();
    G.key=e=>{if(e.key.toLowerCase()==='h')view()};
    const interval=setInterval(()=>{if(start)update()},250);
    G.dispose(()=>clearInterval(interval));
    G.on(window,'pagehide',savePause);
    G.on(document,'visibilitychange',()=>{if(!done){update();persist()}});
    sync();
  };
})(JA);
