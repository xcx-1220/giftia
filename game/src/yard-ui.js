'use strict';
((G)=>{
  const {$,all,icon,btn,scene,toast,hide,show}=G;
  const Y=G.yard,{chapters,endings,nights}=G.yardBook;
  const {crops,recipes,guests,week,tally,wet,ready,need}=Y;
  const dayName=d=>'周'+'一二三四五六日'[d%7];
  const name=k=>crops[k][0];
  const state=()=>G.s.yard;
  const back=()=>btn('back','回原故事','id="yardBack"','light');
  const today=w=>dayName(w.day)+' · '+(wet(w.day)?'雨':'晴');
  const kinds=(w,key)=>w.reports.reduce((a,r)=>a|r[key],0);
  const names=(mask,fn=name)=>crops.map((_,i)=>mask&(1<<i)?fn(i):'').filter(Boolean).join('、');
  function launch(){
    if(!G.s.yard||!G.s.yard.picks.length&&!G.s.yard.line){
      const rel=G.s.spring?G.spring.profile(G.s).rel:G.s.ending;
      G.s.yard=Y.fresh(rel==='date'?0:rel==='pals'?1:2);
    }
    const w=G.s.yard;
    w.inside=true;G.save();render();
  }
  function exit(){state().inside=false;G.save();G.render()}
  function commit(){G.save();draw()}
  const button=(id,fn)=>{const el=$('#'+id);if(el)el.onclick=fn};
  function render(){
    const w=state();
    const backgrounds=['book','meal','lake','loom','tea','loom','book','boat','book','lake','tea','loom'];
    G.start('yard',w.day===84?'night':backgrounds[week(w)],wet(w.day)?'rain':null);
    G.back=G.menu;
    $('#journal').onclick=diary;
    G.key=e=>{
      if(e.target.closest('button,summary')&&e.key==='Enter')return;
      const next=$('#yNext');
      if(next&&['Enter',' ','ArrowRight'].includes(e.key)){e.preventDefault();next.click()}
      else if(/^[123]$/.test(e.key))$('[data-answer="'+(+e.key-1)+'"]')?.click();
    };
    draw();
  }
  function draw(){
    const w=state(),field=Y.inField(w),oldField=$('.yardTable'),offset=oldField?$('#yScroll').scrollTop:0;
    $('.datebar').innerHTML=icon(wet(w.day)?'rain':'sun')+'<b>'+(w.day===84?'终信':'第 '+(week(w)+1)+' 周')+'</b><span>窗下有块地</span>';
    scene.innerHTML='<div id="yScroll"></div>';
    if(field)farm(w);else read(w);
    if(field)$('#yScroll').scrollTop=offset;
    button('yardBack',exit);button('yDiary',diary);
  }
  function arrival(i,w){
    if(i)return chapters[i-1][2+w.picks[i-1]][2];
    const s=G.s;
    if(s.weekend?.past.length===8)return s.weekend.past[7].pick?
      '你们从湖边带回的蓝碗里，今天盛着满满一碗浇花的水。':'共享厨房的钥匙还系着蓝鞋带。汐音把它和刚讨来的小铲子放进同一个袋子。';
    if(s.spring?.room?.day===12)return ({
      reading:'小剧场换了新戏。幕布下沿还沾着今早从窗外蹭来的泥。',seed:'种子架上最后一包种子有了去处。你们拿着它一路下楼。',night:'听音角的耳机还在放雨声。窗外，有人跟着节拍敲一只空花盆。',keep:'上个学期的轮班表还贴在门背后。她把它翻过来，在空白处画了一排小方格。'
    })[G.spring.library.closeId(s)];
    return '故事从你和汐音已经熟悉的一个春末讲起。四川大学江安校区，长桥那头，一楼有一扇总开着的窗。';
  }
  function read(w){
    const end=w.day===84,i=Y.target(w.day),ch=chapters[i],page=[arrival(i,w),...ch[1].split('|')];
    page.splice(-1,0,G.yardBook.pair[i][w.rel]);
    const [title,last]=end?endings[Y.ending(w)]:ch;
    const focus=w.reply?ch[2+w.picks[i]]:null;
    const cursor=Math.min(w.line,page.length-1),isPick=!end&&!focus&&cursor===page.length-1;
    const body=end?finale(w,last):focus?`<small>你　/　${focus[0]}</small><p>${focus[1]}</p>`:`<p>${page[cursor]}</p>`;
    const effect=['种券 +5','今日订单的材料 +1','体力 +2'];
    const act=end?btn('book','翻一遍夏天','id="yDiary"','primary'):isPick?ch.slice(2).map(([a],n)=>
      `<button data-answer="${n}"><em>0${n+1}</em>${a}<small>${effect[n]}</small></button>`).join(''):
      btn('arrow',focus?'一起去花圃':'下一页','id="yNext"','primary');
    $('#yScroll').innerHTML=`<div class="yardRead">${G.portrait(end?1:focus?0:[0,2,4,1,2,4,5,0,1,4,2,0][i])}
      <article class="paper"><header><small>窗下有块地　/　${end?'十二周后':'第 '+(i+1)+' 话'}</small>${back()}</header>
      <h2>${title}</h2>${body}<div class="yChoices">${act}</div>
      ${end?'<small>本篇已收进当前存档。想走另一条路，可以读入之前的存档，或另开一季。</small><button id="yAgain" class="btn bare">再认领一次</button>':!focus?`<small>${cursor+1} / ${page.length}　${cursor?'<button id="yPrev">翻到前页</button>':''}</small>`:''}</article></div>`;
    button('yPrev',()=>{w.line=cursor-1;commit()});
    button('yNext',()=>{if(focus)w.reply=false;else w.line=cursor+1;commit()});
    all('[data-answer]').forEach((b,n)=>b.onclick=()=>{Y.choose(w,n);commit()});
    button('yAgain',()=>G.ask('重新开始会替换自动存档里的这一季花圃。想保留结局，可以先在菜单手动存档。','重开花圃',()=>{delete G.s.yard;launch()}));
  }
  function finale(w,last){
    const rel=['date','pals','wait'][w.rel];
    const tokens=[];
    if(rel==='date')tokens.push('她挨过来牵住你的手。“以后约会别再带着铲子了吧。”');
    else if(rel==='pals')tokens.push('她在卡片背后写上“给我的老朋友”。老字描了好几道，像要把你们以后的年岁也一块儿写进去。');
    else tokens.push('“下次见面，换我先认出你。”她用帽檐在你们之间比了比。');
    if(tally(w,'visits')>=12)tokens.push('窗下多了一张合照。收到过你们收成的人，一人来占了一个小角落。');
    if(tally(w,'rain')>=21)tokens.push('汐音把攒下的雨图订成一本翻页书。从头翻到尾，纸上落了一场江安的雨。');
    if(kinds(w,'made'))tokens.push('她在后记里抄下你们一起做过的东西。'+names(kinds(w,'made'),i=>recipes[i][2])+'。');
    return `<div class="yAfter">${last.split('|').map(s=>'<p>'+s+'</p>').join('')}<hr>${tokens.join('<br>')}</div>`;
  }
  // Sprouts, flowers and fruit are drawn at their actual growth stage.
  function sprite(k,growth=1){
    const col=crops[k][3],grown=growth>=1;
    const leaf=(x,y,a,c)=>`<path d="M0 0 Q-12 -9 -1 -24 Q13 -9 0 0Z" transform="translate(${x} ${y}) rotate(${a})" fill="${c}"/>`;
    const bloom=k>=4?Array.from({length:k===7?5:10},(_,i)=>`<ellipse rx="${k===7?9:4.9}" ry="11" transform="rotate(${i*(k===7?72:36)} 36 23)" cx="36" cy="14" fill="${col}" stroke="#8b50132e"/>`).join('')+`<circle cx="36" cy="23" r="${k===6?9:6}" fill="${k===6?'#884929':'#e79332'}"/><circle cx="34" cy="21" r="2" fill="#fff3bf"/>`:
      k===1?leaf(35,32,-40,'#7ca059')+leaf(35,28,29,'#b5d77e')+leaf(35,33,65,'#95bf59'):
      `<path d="M36 13 C12 4 10 40 36 ${k===2?42:50} C62 38 61 4 36 13" fill="${col}"/>
       <path d="M36 12l-12-4 7 8-5 3 10-1 8 4-3-7 7-4z" fill="#609048"/><ellipse cx="27" cy="23" rx="3" ry="5" fill="#fff6cb9c"/>`+
       (k===3?'<path d="M35 25v2m7 3v2m-11 2v2m14-14v2m-8 15v2" stroke="#ffdb8e" stroke-width="2"/>':'');
    return `<svg viewBox="0 0 72 72" aria-hidden="true" class="yCrop"><ellipse cx="36" cy="61" rx="24" ry="6" fill="#412f282e"/>
      <g transform="translate(36 62) scale(${.48+.52*growth}) translate(-36 -62)">
      <path d="M35 62Q42 43 36 19" fill="none" stroke="#527446" stroke-width="4" stroke-linecap="round"/>
      ${leaf(36,55,-62,'#89b452')}${leaf(37,57,54,'#c0d566')}${grown?bloom:leaf(37,40,-35,'#c4df83')+leaf(37,40,45,'#79b574')}</g></svg>`;
  }
  function bed(p,i,w){
    const ripe=ready(p),wetSoil=p&&Y.water(p,w.day),tag=ripe?'摘':p?(wetSoil?'✓':'浇')+(crops[p.k][1]-p.age):'播种';
    return `<button class="yBed ${ripe?'ripe':wetSoil?'watered':''}" data-bed="${i}" aria-label="第${i+1}格 ${name(p?p.k:w.seed)} ${tag}">
      ${p?sprite(p.k,p.age/crops[p.k][1]):'<b>＋</b>'}<span>${p?name(p.k)+' ':''}${tag}</span></button>`;
  }
  function pref(){
    const k=G.online?.prefs.crop;
    return Number.isInteger(k)&&crops[k]?k:-1;
  }
  function recommendation(){
    const box=$('#yChat');
    if(!box)return;
    const k=pref();
    box.innerHTML=(G.online?.quote('garden')||'')+(k<0?'':`<button id="yChatSeed">${icon('mail')}聊天里提过${name(k)}，想种一格吗？</button>`);
    button('yChatSeed',()=>{if(pref()===k){state().seed=k;commit()}});
  }
  function farm(w){
    const [crop,days,price]=crops[w.seed],day=w.day,g=guests[day%6],which=need(day);
    const step=w.beds.some(Boolean)?'✓ 已浇水，数字是剩余夜数。点干土浇水，点成熟作物收获。':'先选下方种子，点空地种下。新苗已浇水，收工后长大一天。';
    $('#yScroll').innerHTML=`<main class="yardTable paper"><section>
      <header><div><small>窗下有块地　·　第 ${day+1} / 84 天</small><h2>${today(w)}</h2></div>
      <div class="yWallet"><strong>${icon('heart')} ${w.left}</strong> 体力　 <strong>${w.coin}</strong> 种券</div></header>
      <div class="yBeds">${w.beds.map((p,i)=>bed(p,i,w)).join('')}</div>
      <div class="ySeeds">${crops.map(([t],i)=>`<button data-seed="${i}" aria-pressed="${i===w.seed}">${sprite(i)}${t}<b>${w.stock[i]}</b></button>`).join('')}</div>
      <div class="ySeedInfo"><b>${crop} · ${days} 晚 · ${price?price+' 券':'免费'}</b><button id="yHow">怎么玩 ${icon('book')}</button></div>
      <small class="yStep">${step}</small></section><aside>
      <div class="yPortrait">${G.portrait(w.gift>=0?1:w.help===2?2:0)}<div><b>汐音</b><p>${w.gift>=0?'东西做好了。等会儿一起绕远一点回去吧。':w.help>=0?['“今天浇完啦。袖子借我擦一下？”','“都收在这里了。想做点什么？”','“多了四张券。你挑，我来拎。”'][w.help]:wet(day)?'“雨会把地浇透。要不要去窗下收一会儿雨？”':'“我今天也有空。哪一件事交给我？”'}</p></div></div>
      <div id="yChat"></div>
      <div class="yTeam">${['浇遍','采摘','换券'].map((t,id)=>`<button data-help="${id}" ${w.help>=0?'disabled':''}>${t}</button>`).join('')}</div>
      <div class="yOrder"><div><small>${g[0]}的委托　·　${w.order?'已送到':'今天内'}</small><b>${name(which)} × 1</b></div>
      ${btn('',w.order?'已送达':'去看看','id="yOrder"')}</div>
      <div class="yThings">${btn('pen',w.work?'继续拼贴':w.gift<0?'一起动手':recipes[w.gift][2],'id="yMake"')}
      ${btn('rain',w.done?'雨图已收':'解雨图','id="yRain"')}</div>
      <div class="yFuture">${[1,2].filter(i=>day+i<84).map(i=>`<span>${dayName(day+i)} ${wet(day+i)?'雨':'晴'} · ${name(need(day+i))}</span>`).join('')||'最后一天 · 交还花圃'}</div>
      ${btn('arrow',day===83?'交还花圃':'收工一起走','id="yNight"','primary')}
      <footer>${back()}${btn('book','花圃手账','id="yDiary"','bare')}</footer></aside></main>`;
    recommendation();
    all('[data-bed]').forEach((b,i)=>b.onclick=()=>{const msg=Y.tend(w,i);commit();toast(msg)});
    all('[data-seed]').forEach((b,i)=>b.onclick=()=>{w.seed=i;commit()});
    all('[data-help]').forEach((b,i)=>b.onclick=()=>{
      const msg=Y.help(w,i);
      if(!msg)return toast(i?'“还没熟，我等它一下。”':'“没有干土了。换件事吧。”');
      commit();toast(msg);
    });
    button('yHow',guide);button('yOrder',order);button('yMake',make);button('yRain',puzzle);button('yNight',night);
  }
  const sheet=(k,title,body,extra='')=>show(`<small>${k}</small><h2>${title}</h2>${body}`,'yardSheet '+extra);
  function guide(){
    sheet('江安 · 认领须知','照料十二只箱子',`<p>选一包种子，点「＋」播种。种子下的小数字是仓里已有的收成。每晚湿土里的苗长大一天，格子里的数字是还要浇几晚。下雨全湿，忘浇只会暂停生长。相邻的花和果蔬至少长一晚，再收能多得一份。</p>
      <p>播种、浇水、采摘各花 1 体力，早上恢复到 6。收获和过夜各得 1 张种券。汐音每天帮一趟，能浇遍干土、摘下所有成熟作物或换 4 张种券。小萝卜随时免费种。</p>
      <p>试试把薄荷种在小雏菊旁，收完在「一起动手」缝个香囊。送出委托得 5 张券，明后天需要的收成写在收工按钮上方。手工、委托和雨图都可自由安排。</p>
      <p>点击收工才会过夜，随时能回原故事。每周有一次选择，最后一次在第 84 天，和前十一周的选择共同决定四个结局。右上角书本能回看这一季。</p>`);
  }
  function order(){
    const w=state(),k=need(w.day),[who,ask,thanks]=guests[w.day%6];
    sheet('窗外来信　/　'+who,name(k)+' × 1',`<p>“${ask}”</p>${w.order?'<p>'+thanks+'</p>':`<small>仓里还有 ${w.stock[k]} 份。仅限今天，送到得 5 张种券。</small><div class="actions">${btn('mail','送给'+who,'id="ySend" '+(w.stock[k]?'':'disabled'),'primary')}</div>`}`);
    button('ySend',()=>{if(Y.deliver(w)){commit();order()}else toast('最后一份材料留给拼贴啦。先做完或换一种吧。')});
  }
  function make(){
    const w=state();
    if(w.work){Y.table(sheet,commit,make);return}
    if(w.gift>=0){
      const [,,label,msg]=recipes[w.gift];
      sheet('一起动手　/　今天的纪念',label,'<div class="yWhole">'+Y.print(w.gift)+'</div><p>'+msg+'</p><p>'+Y.stories[w.gift][w.gave?0:1]+'</p><small>今天多了 2 点体力。明天还可以再做一份。</small>');return;
    }
    sheet('收成篮　/　每天一件','一起动手',`<p>各用一份收成。和汐音做一张拼贴，留住这一天。完成后多 2 点体力。</p><div class="yRecipes">${recipes.map(([a,b,t],i)=>`<button data-make="${i}" ${w.stock[a]&&w.stock[b]?'':'disabled'}>${Y.print(i)}<b>${t}</b><small>${name(a)} ${w.stock[a]} · ${name(b)} ${w.stock[b]}</small></button>`).join('')}</div>`);
    all('[data-make]').forEach((b,i)=>b.onclick=()=>{if(Y.startWork(w,i)){commit();make()}});
  }
  function night(){
    const w=state(),dry=w.beds.filter(p=>p&&!ready(p)&&!Y.water(p,w.day)).length;
    const morning=w.gift>=0?'<hr><small>明早</small><p>'+recipes[w.gift][4]+'</p>':'';
    sheet('一起走回去　/　第 '+(w.day+1)+' 天',w.day===83?'还给窗子':'今天就到这里吗',`<p>${nights[week(w)][w.day%7]}</p>
      ${w.day===83?'':morning}<small>${w.work?'拼贴还未完成，过夜会拆开，材料都会留下。':''}${w.grid?'雨图明天会换新。':''}${w.day===83?'翻到结局后可以回看手账。':(dry?dry+' 格土还干着，今晚暂停生长。':'')+(w.left?'还剩 '+w.left+' 点体力，明早重置。':'明早恢复 6 点体力。')}</small>
      <div class="actions">${btn('','再待会儿','id="yStay"')}${btn('arrow',w.day===83?'读最后的信':'一起回去','id="yRest"','primary')}</div>`);
    button('yStay',hide);button('yRest',()=>{if(Y.night(w)){G.save();render()}});
  }
  function diary(){
    const w=state();
    const story=w.picks.map((v,i)=>{
      const [t,msg,...options]=chapters[i],a=options[v],paragraphs=msg.split('|');
      paragraphs.splice(-1,0,G.yardBook.pair[i][w.rel]);
      return `<details><summary>第 ${i+1} 话　${t}</summary><p>${arrival(i,w)}</p><p>${paragraphs.join('<br>')}</p><b>你　·　${a[0]}</b><p>${a[1]}</p></details>`;
    });
    sheet('窗下有块地　/　十二周的事','花圃手账',`<p>收了 ${tally(w,'rain')} 张雨图，送出 ${tally(w,'visits')} 份委托。</p>
      ${w.reports.map((r,i)=>`<section><b>第 ${i+1} 周</b><small>播种　${names(r.sow)||'—'}<br>收获　${names(r.cut)||'—'}<br>动手　${names(r.made,k=>recipes[k][2])||'—'}</small>
      ${r.made?`<details><summary>小画展</summary><div class="yGallery">${recipes.map(([, ,t],k)=>r.made&(1<<k)?`<figure>${Y.print(k)}<small>${t} · ${[r.kept&(1<<k)?'你':'',r.given&(1<<k)?'汐音':''].filter(Boolean).join('和')}</small></figure>`:'').join('')}</div></details>`:''}
      ${story[i]||''}${w.day>i*7?`<details><summary>回去的路上</summary>${nights[i].slice(0,w.day-i*7).map((t,j)=>`<p>${dayName(j)}　${t}</p>`).join('')}</details>`:''}</section>`).join('')}`);
  }
  function puzzle(hint=''){
    const w=state();
    if(w.done){sheet('雨图 · 第 '+(w.day+1)+' 页','屋檐下的一阵雨','<p>汐音把图纸抵在窗玻璃上，光从一格一格蓝色的雨里透进来。今天多了 3 张种券和 2 点体力。</p>');return}
    const {n,clues,lines,answer,steps}=Y.rainMap(w.day),grid=w.grid||'0'.repeat(n*n);
    const ruler=j=>{
      const text=clues[j],ok=Y.runs(lines[j].map(k=>grid[k]==='1'?'1':'0').join(''))===text;
      return `<b class="${ok?'fit':''}">${j>=n?text.replaceAll(' ','<br>'):text}</b>`;
    };
    sheet('窗下有块地　/　第 '+(w.day+1)+' 张','在纸上收雨',`<p>数字表示每行或列连续的蓝格数。比如「2 1」是两格蓝，至少空一格，再一格蓝。点击切换蓝、叉、空白。叉用来标记留白。</p>
      <div class="yGrid" style="--n:${n}"><i></i>${clues.slice(n).map((_,j)=>ruler(n+j)).join('')}${[...grid].map((v,k)=>
        (k%n?'':ruler(k/n))+`<button data-drop="${k}" class="v${v}" aria-label="第${Math.floor(k/n)+1}行第${k%n+1}列 ${['空','蓝','叉'][v]}">${['',icon('rain'),'×'][v]}</button>`).join('')}</div>
      <small id="yTip">${hint||'行列符合数字时变绿。进度会存到今天收工前。'}</small>
      <div class="actions">${btn('','重画','id="yReset"')}${btn('','汐音帮一格','id="yHint"','primary')}</div>`,'yPuzzle');
    const play=(k,tip)=>{
      const top=G.box.scrollTop;
      Y.mark(w,k,!!tip);G.save();
      if(w.done)draw();
      puzzle(tip);if(!w.done)G.box.scrollTop=top;
    };
    all('[data-drop]').forEach((b,i)=>b.onclick=()=>play(i,''));
    button('yReset',()=>{w.grid='';G.save();puzzle()});
    button('yHint',()=>{
      const [k,j]=steps.find(([i])=>grid[i]!==['2','1'][answer[i]]);
      play(k,'看第 '+(j%n+1)+(j<n?' 行':' 列')+'。第 '+(Math.floor(k/n)+1)+' 行第 '+(k%n+1)+' 格'+(answer[k]==='1'?'应该涂蓝。':'可以排除。'));
    });
  }
  Object.assign(Y,{launch,render,diary,recommendation});
})(JA);
