'use strict';
// Stand-alone activity logic is also used by the after-class puzzle book.
((G)=>{
 const {$,all,icon,btn,scene,esc,spring:S,scenic}=G;
 const save=()=>G.save();
 const {chapters}=S;
 const prints=['bridge','april','gift','tea','radio','book','piano','picnic','night','boat','meal','seedling','play','loom','farewell','lake','platform','quiet','rain','winter'];
 const snippets=[
  [
   '雨连下了两天，女孩的鞋底终于磨穿了一个洞。',
   '她脱下那只鞋，把洞对准天上的云。透过鞋底，天上出现了一颗白色的小星星。',
   '那颗星落在袜子上，很快又落了一颗。她忽然想起街角那位修鞋的婆婆。',
   '婆婆已经收了摊。小凳子底下压着一张纸条，说今天出门收集好天气。',
   '女孩也撕了一张纸，写着自己刚好收集到几颗星星，问可不可以交换。',
   '第二天，凳子旁边多了一双小皮鞋。鞋头别着两颗白扣子。',
   '扣子中间有两行细小的针脚。她凑近去看，发现婆婆把自己的名字缝在了那里。',
   '女孩试着走了两步。一个很小的晴天，在脚下铺开。'
  ],[
   '姑娘接手那间小铺的时候，城里的人已经很久没有见过一场雨了。',
   '她先把店门口「雨具出租」那块木牌卸了下来，翻过面去。',
   '木牌的背面居然有字，细细小小的，写着「借晴天，一次一日」。',
   '她照着小字写了张新招牌。开张头天，来了一位带狗的客人。',
   '客人要去看海，想借三天。小狗用鼻尖在日历上多拱了一天。',
   '第四天傍晚，铺子门口响起了挠门声。门外只有一条湿淋淋的小狗。',
   '小狗的项圈上挂着一个瓶子。瓶口没塞严，沿路漏出来一地海水。',
   '她伸手把瓶里的海倒在掌心。整条街第一次闻到了涨潮的气味。'
  ]
 ];
 const range=n=>Array.from({length:n},(_,i)=>i);
 const int=(v,high)=>Number.isInteger(v)&&v>=0&&v<=high;
 const perm=(a,n)=>Array.isArray(a)&&a.length===n&&new Set(a).size===n&&a.every(i=>int(i,n-1));
 const gen=seed=>()=>((seed=(Math.imul(seed,1664525)+1013904223)>>>0)/4294967296);
 function shuffled(a,rand){
   a=a.slice();
   for(let i=a.length-1;i>0;i--){const j=Math.floor(rand()*(i+1));[a[i],a[j]]=[a[j],a[i]]}
   return a;
 }
 const nextTo=(a,b,n)=>Math.abs(Math.floor(a/n)-Math.floor(b/n))+Math.abs(a%n-b%n)===1;
 function trail(n,seed){
   const rand=gen(seed);
   let order=range(n*n).map(i=>Math.floor(i/n)%2?i+n-1-2*(i%n):i);
   // Reverse one end against an adjacent interior square. Every generated board keeps a witness walk.
   for(let turn=0;turn<6*n*n;turn++){
     if(rand()<.5)order.reverse();
     const adj=[order[0]-1,order[0]+1,order[0]-n,order[0]+n].filter(v=>nextTo(v,order[0],n));
     const split=order.indexOf(adj[Math.floor(adj.length*rand())]);
     if(split>1)order.splice(0,split,...order.slice(0,split).reverse());
   }
   const cut=Math.max(2,Math.floor(n*n*.16)),left=Math.floor(rand()*cut);
   return order.slice(left,n*n-cut+left);
 }
 const catalog={cord:'理顺拉绳',path:'沿路走一遍',pairs:'两张一组',pages:'整理散页',pot:'窗边育苗',ticket:'行李签'};
 const describe=(ep,level=0)=>{
   const kind=chapters[ep][4],rand=gen(11717+ep*71+level*167);
   if(kind==='cord')return {kind,n:level?5+Math.floor((level-1)/8):ep===0?6:9};
   if(kind==='path'){
     const n=level?4+Math.floor((level-1)/10):ep===3?4:6;
     const order=trail(n,375+ep*157+level*337);
     return {kind,n,order,marks:order.filter((v,i)=>i>0&&i<order.length-1&&i%Math.max(4,n+1)===0)};
   }
   if(kind==='pairs'){
     const count=level?4+Math.floor((level-1)/6):ep===2?4:ep===5?6:8;
     return {kind,n:count*2,art:shuffled(prints,rand).slice(0,count)};
   }
   if(kind==='pages')return {kind,n:8,rows:snippets[ep===4?0:1]};
   return {kind};
 };
 function crossing(d,order){
   // Chords intersect if and only if the endpoints alternate around the circle.
   const n=d.n,links=range(n).map(i=>[order.indexOf(i),order.indexOf((i+1)%n)]);
   const bad=new Set();
   for(let i=0;i<n;i++){
     const [a,b]=links[i],between=k=>k>Math.min(a,b)&&k<Math.max(a,b);
     for(let j=i+1;j<n;j++){
       const [c,e]=links[j];
       if(new Set([a,b,c,e]).size===4&&between(c)!==between(e)){bad.add(i);bad.add(j)}
     }
   }
   return {links,bad};
 }
 function newTask(ep,s,level=0){
   const d=describe(ep,level),rand=gen(8879+ep*19+level*691),base={moves:0,help:false};
   if(d.kind==='pot'&&ep===1)return {...base,names:['初一','十五','闰月'],pots:[0,0,0]};
   if(d.kind==='pot')return {...base,water:[8,0,0]};
   if(d.kind==='ticket')return {...base,note:'',ink:0,stamp:0};
   if(d.kind==='path')return {...base,path:[d.order[0]]};
   if(d.kind==='pairs')return {...base,a:shuffled(range(d.n),rand),open:[],found:[]};
   let a=shuffled(range(d.n),rand);
   if(d.kind==='cord'&&!crossing(d,a).bad.size||a.every((x,i)=>x===i))[a[0],a[1]]=[a[1],a[0]];
   return {...base,a};
 }
 function validTask(ep,t,level=0){
   if(!t||!int(t.moves,999999)||typeof t.help!=='boolean')return false;
   const d=describe(ep,level),n=d.n;
   if(d.kind==='pot'&&ep===1)return Array.isArray(t.names)&&t.names.length===3&&t.names.every(k=>typeof k==='string'&&!/[\r\n]/.test(k)&&k.length<=6)&&
     Array.isArray(t.pots)&&t.pots.length===3&&t.pots.every(k=>int(k,4));
   if(d.kind==='pot')return Array.isArray(t.water)&&t.water.length===3&&t.water.every((k,i)=>int(k,[8,5,3][i]))&&t.water.reduce((a,b)=>a+b,0)===8;
   if(d.kind==='ticket')return typeof t.note==='string'&&!/[\r\n]/.test(t.note)&&t.note.length<=42&&int(t.ink,3)&&int(t.stamp,5);
   if(d.kind==='path'){
     if(!Array.isArray(t.path)||t.path[0]!==d.order[0]||new Set(t.path).size!==t.path.length)return false;
     return t.path.every((k,i)=>d.order.includes(k)&&(!i||nextTo(k,t.path[i-1],n))&&(k!==d.order.at(-1)||i===d.order.length-1))&&
       t.path.filter(k=>d.marks.includes(k)).every((k,i)=>d.marks[i]===k);
   }
   if(!perm(t.a,n))return false;
   const unique=(a,max)=>Array.isArray(a)&&new Set(a).size===a.length&&a.every(v=>int(v,max));
   if(d.kind==='pairs')return unique(t.open,n-1)&&t.open.length<=2&&unique(t.found,n/2-1)&&t.open.every(k=>!t.found.includes(Math.floor(t.a[k]/2)));
   return true;
 }
 const inks=['青黛','柿红','秋棠','鸢蓝'],stamps=['leaf','music','cup','wind','book','heart'];
 const tag=t=>`<section class="luggage ink${t.ink}"><div>${icon(stamps[t.stamp])}<b>江安</b><span>06.21　→　09.08</span></div><p>${esc(t.note||'先往后走')}</p><small>行李签　·　请妥善保管</small></section>`;
 const assists=['点两枚线扣交换位置，让所有线围成一圈，避开交叉。','先选工具，再点纸杯。顺序是扎孔、垫土、播种、浇水。','翻开照片，找出每一对。可以慢慢记住它们的位置。','从起点走遍所有浅色格，每格一次，按顺序经过小旗，最后到终点。','点两段交换位置，从故事的第一句一直读到结尾。','两张相同的画面放在一起，留下完整的春游记录。','选倒水的壶，再选接水的。一次倒到满或空，让前两只壶各剩四份。','点两枚线扣交换位置。试着按标号顺序围成一圈。','点两段交换。顺着上句的线索，把小店的故事读通。','走遍所有浅色站点，每站只走一次。按顺序换乘，最后抵达终点。','同样的画面是一对。看看两个人各自带走了哪一半。','写下你到了以后想做的第一件事。选一种墨色和一枚小印章。'];
 const caps=[8,5,3];
 function pour(w,a,b){
   const n=Math.min(w[a],caps[b]-w[b]);const result=w.slice();result[a]-=n;result[b]+=n;return result;
 }
 function pours(w){
   const q=[[w,[]]],seen=new Set([w.join()]);
   for(let i=0;i<q.length;i++){
     const [cur,steps]=q[i];
     if(cur.join()==='4,4,0')return steps;
     for(let a=0;a<3;a++)for(let b=0;b<3;b++)if(a!==b){
       const out=pour(cur,a,b);
       if(!seen.has(out.join())){q.push([out,steps.concat([[a,b]])]);seen.add(out.join())}
     }
   }
   return [];
 }
 function solved(ep,t,level=0){
   const d=describe(ep,level);
   if(d.kind==='path')return t.path.length===d.order.length&&t.path.at(-1)===d.order.at(-1);
   if(d.kind==='pairs')return t.found.length===d.n/2;
   if(d.kind==='pages')return t.a.every((x,i)=>x===i);
   if(d.kind==='cord')return !crossing(d,t.a).bad.size;
   if(d.kind==='pot')return ep===1?t.pots.every(x=>x===4):t.water.join()==='4,4,0';
   return true;
 }
 function playTask(){
   const w=G.s.spring;
   renderTask(w.ep,w.work,0,(result)=>{
     const record={moves:result.moves,help:result.help};
     if(w.ep===1)record.names=result.names.map((n,i)=>n.trim()||['初一','十五','闰月'][i]);
     if(w.ep===11)Object.assign(record,{note:result.note.trim()||'先往后走',ink:result.ink,stamp:result.stamp});
     S.finishTask(record);
   });
 }
 function renderTask(ep,t,level,complete,back){
   const d=describe(ep,level),{kind,n}=d,book=!!level;
   G.start(book?'club':'springPlay',book?'april':chapters[ep][3],null);
   if(!book)G.unlock(chapters[ep][3]);
   let select=-1,tool=0,hover=false;
   const main=book?catalog[kind]:chapters[ep][2];
   scene.innerHTML=`<article class="term paper workshop ${kind}Box">
    <div class="volume"><span>${book?'课后时光　/　挑战 '+level:'等风的人　/　第 '+(ep+1)+' 话'}</span><i></i><b id="moves"></b></div>
    <h2>${main}</h2><p class="taskGuide">${assists[ep]}</p>
    <div id="activity"></div>
    <div id="sprTip" role="status"></div>
    <div class="actions">
     ${kind==='ticket'?'':btn('undo','重来','id="resetTask"','bare')+btn('help','提示','id="hintTask"')}
     ${book?btn('back','回课后','id="outTask"','bare'):kind==='ticket'?'':btn('heart','请汐音帮忙','id="askTask"','bare')}
     ${btn('check',kind==='ticket'?'系好行李签':book?'收下印章':'收好','id="doneTask"','primary')}
    </div></article>`;
   const root=$('#activity'),tip=$('#sprTip');
   if(book){$('#outTask').onclick=back;G.back=back}
   const msg=v=>{tip.textContent=v};
   function status(note){
     const ok=solved(ep,t,level);
     $('#moves').textContent=kind==='ticket'?'06 / 21':t.moves+' 步';
     $('#doneTask').disabled=!ok;
     if($('#hintTask'))$('#hintTask').disabled=ok;
     if($('#askTask'))$('#askTask').disabled=ok;
     if(ok&&kind!=='ticket')msg(book?'「就这样。给这一页盖上章吧。」':'「好了。我们接着走吧。」');
     else if(note!=null)msg(note);
   }
   function apply(note){
     t.moves=Math.min(t.moves+1,999999);
     save();draw();status(note);G.fx('tap');
   }
   function flip(i){
     if(select<0){select=i;draw();return}
     const j=select;select=-1;
     if(i===j){draw();return}
     [t.a[i],t.a[j]]=[t.a[j],t.a[i]];apply();
   }
   function cord(){
     const {links,bad}=crossing(d,t.a);
     const points=range(n).map(i=>[50+41*Math.sin(Math.PI*2*i/n),50-41*Math.cos(Math.PI*2*i/n)]);
     root.innerHTML=`<div class="threadBoard">
       <svg viewBox="0 0 100 100" aria-hidden="true">${links.map(([i,j],k)=>`<line x1="${points[i][0]}" y1="${points[i][1]}" x2="${points[j][0]}" y2="${points[j][1]}" class="${bad.has(k)?'snarl':''}"/>`).join('')}</svg>
       ${t.a.map((number,i)=>`<button data-knot="${i}" aria-pressed="${i===select}" style="left:${points[i][0]}%;top:${points[i][1]}%">${number+1}</button>`).join('')}
      </div>`;
     all('[data-knot]').forEach(b=>b.onclick=()=>flip(+b.dataset.knot));
     msg(bad.size?'还有 '+bad.size+' 段红线交错。编号相邻的线扣应挨在一起。':'');
   }
   function pages(){
     const top=$('.workshop').scrollTop;
     root.innerHTML=`<div class="loosePages">${t.a.map((number,i)=>`<button data-paper="${i}" aria-pressed="${i===select}"><b>${i+1}</b><span>${d.rows[number]}</span></button>`).join('')}</div>`;
     $('.workshop').scrollTop=top;
     all('[data-paper]').forEach(b=>b.onclick=()=>flip(+b.dataset.paper));
     const count=t.a.findIndex((v,i)=>v!==i);
     msg(count>0?'前 '+count+' 段接上了。':'「先找找最初发生的那件事。」');
   }
   function pairs(){
     root.innerHTML=`<div class="memoryGrid" style="--cols:${n%4===0?4:Math.min(5,n/2)}">${t.a.map((number,i)=>{
       const id=number>>1,found=t.found.includes(id),see=found||t.open.includes(i);
       return `<button data-card="${i}" aria-label="第 ${i+1} 张${found?'，已配对':''}" class="${found?'found':''}" ${found?'disabled':''}>${see?scenic(d.art[id]):icon('leaf')+`<small>${i+1}</small>`}${found?icon('check'):''}</button>`;
     }).join('')}</div>`;
     all('[data-card]').forEach(b=>b.onclick=()=>{
       const i=+b.dataset.card;
       if(t.open.length===2)t.open=[];
       if(t.open.includes(i))return;
       t.open.push(i);
       if(t.open.length===2&&(t.a[t.open[0]]>>1)===(t.a[i]>>1)){t.found.push(t.a[i]>>1);t.open=[]}
       apply();
     });
     msg(t.open.length===2?'这一对不一样，再翻一张试试。':'已经配好 '+t.found.length+' / '+n/2+' 对。');
   }
   function path(){
     const {marks,order}=d,cur=t.path.at(-1);
     const point=i=>[(i%n+.5)*100/n,(Math.floor(i/n)+.5)*100/n];
     const rows=range(n*n).map(i=>{
       const wall=!order.includes(i),step=marks.indexOf(i),index=t.path.indexOf(i);
       const label=i===order[0]?'起':i===order.at(-1)?'终':step>=0?String(step+1):index>=0?'·':'';
       return `<button data-way="${i}" aria-label="${Math.floor(i/n)+1} 行 ${i%n+1} 列 ${label}" class="${wall?'block':index>=0?'marked':''} ${i===cur?'here':''} ${label&&label!=='·'?'stopSign':''}" ${wall?'disabled':''}><span>${wall?icon('leaf'):label}</span></button>`;
     }).join('');
     root.innerHTML=`<div id="hike" style="--n:${n}">${rows}<svg viewBox="0 0 100 100" aria-hidden="true"><polyline points="${t.path.map(i=>point(i).join(',')).join(' ')}"/></svg></div>
       <button id="lastStep">${icon('undo')}退一步</button>`;
     const next=i=>{
       const k=t.path.indexOf(i);
       if(k>=0){
         if(i===cur)return;
         if(hover&&k!==t.path.length-2)return;
         t.path.splice(k+1);apply();return;
       }
       if(!order.includes(i)||!nextTo(cur,i,n)){msg('走相邻的格子，不走斜线。');return}
       if(i===order.at(-1)&&t.path.length!==order.length-1){msg('要走完别的格子，才能去终点。');return}
       if(marks.includes(i)&&marks.find(v=>!t.path.includes(v))!==i){msg('先走数字小的那一站。');return}
       t.path.push(i);apply();
     };
     all('[data-way]').forEach(b=>{
       b.onclick=e=>{if(!e.detail)next(+b.dataset.way)};
       b.onpointerdown=e=>{e.preventDefault();next(+b.dataset.way);hover=true};
     });
     $('#lastStep').onclick=()=>{if(t.path.length>1){t.path.pop();apply()}};
     msg(`走过 ${t.path.length} / ${order.length} 格。点走过的地方可以退回。`);
   }
   if(kind==='path'){
     G.on(document,'pointermove',e=>{
       if(!hover||G.box.open||!e.buttons)return;
       const b=document.elementFromPoint(e.clientX,e.clientY)?.closest('[data-way]');
       if(b&&!b.disabled&&nextTo(t.path.at(-1),+b.dataset.way,n))b.onpointerdown(e);
     });
     for(const ev of ['pointerup','pointercancel'])G.on(document,ev,()=>hover=false);
     G.key=e=>{
       const dir={ArrowLeft:-1,ArrowRight:1,ArrowUp:-n,ArrowDown:n}[e.key];
       if(dir){e.preventDefault();$('[data-way="'+(t.path.at(-1)+dir)+'"]')?.click()}
     };
   }

   const tools=['扎孔','垫土','播种','浇水'];
   function pots(){
     const done=t.pots.every(i=>i===4);
     root.innerHTML=`<div class="potTools">${tools.map((v,i)=>`<button data-tool="${i}" aria-pressed="${tool===i}">${icon(['star','leaf','plant','rain'][i])}${v}</button>`).join('')}</div>
       <div class="sprPots">${t.names.map((name,i)=>`<div>
       <button data-pot="${i}" ${t.pots[i]===4?'disabled':''}><i class="potpic" style="--seed:${i}">${t.pots[i]===4?icon('plant'):t.pots[i]>1?icon('leaf'):''}</i>
       ${t.pots[i]<4?'待'+tools[t.pots[i]]:'种好了'}</button>
       <input data-potname="${i}" aria-label="第 ${i+1} 盆的名字" value="${esc(name)}" maxlength="6" placeholder="给它取名"></div>`).join('')}</div>`;
     all('[data-tool]').forEach(b=>b.onclick=()=>{tool=+b.dataset.tool;draw()});
     all('[data-potname]').forEach(b=>b.oninput=()=>{t.names[+b.dataset.potname]=b.value;save()});
     all('[data-pot]').forEach(b=>b.onclick=()=>{
       const i=+b.dataset.pot;
       if(t.pots[i]!==tool){msg('这一杯还需要先'+tools[t.pots[i]]+'。');return}
       t.pots[i]++;tool=Math.min(3,Math.min(...t.pots));apply();
     });
     msg(done?'给三只纸杯写上名字吧。':'点纸杯下的名字可以改名。汐音会记住它们。');
   }
   function water(){
     root.innerHTML=`<div class="sprPots jugs">${caps.map((cap,i)=>`<button data-jug="${i}" aria-pressed="${select===i}">
       <b>${cap} 份壶</b><i style="--cap:${cap};--level:${t.water[i]/cap*100}%"><span>${t.water[i]}</span></i><small>目标　${[4,4,0][i]}</small></button>`).join('')}</div>`;
     all('[data-jug]').forEach(b=>b.onclick=()=>{
       const i=+b.dataset.jug;
       if(select===-1&&!t.water[i]){msg('这一壶是空的。');return}
       if(select===-1){select=i;draw();return}
       const value=pour(t.water,select,i);select=-1;
       if(t.water.join()===value.join()){draw();return}
       t.water=value;apply();
     });
     msg(select<0?'把两份水留给刚换好的两只花盆。':'往哪一只壶里倒？');
   }
   function ticket(){
     root.innerHTML=`<div class="tagPreview">${tag(t)}</div>
      <input id="ticketText" aria-label="行李签题字" maxlength="42" placeholder="先往后走" value="${esc(t.note)}">
      <div class="potTools">${inks.map((v,i)=>`<button data-ink="${i}" class="ink${i}" aria-pressed="${i===t.ink}">${v}</button>`).join('')}</div>
      <div class="potTools">${stamps.map((v,i)=>`<button data-stamp="${i}" aria-label="${['叶子','音符','茶杯','风','书','心'][i]}" aria-pressed="${i===t.stamp}">${icon(v)}</button>`).join('')}</div>`;
     $('#ticketText').oninput=e=>{t.note=e.target.value;$('.tagPreview').innerHTML=tag(t);save()};
     all('[data-ink]').forEach(b=>b.onclick=()=>{t.ink=+b.dataset.ink;apply()});
     all('[data-stamp]').forEach(b=>b.onclick=()=>{t.stamp=+b.dataset.stamp;apply()});
     msg('空着的话，就写「先往后走」。');
   }
   function draw(){({cord,path,pairs,pages,pot:ep===1?pots:water,ticket})[kind]()}
   if(kind!=='ticket'){
     $('#hintTask').onclick=()=>{
       if(solved(ep,t,level))return;
       select=-1;t.help=true;const note=assist(ep,t,level);
       tool=ep===1?Math.min(3,...t.pots):0;
       apply(note);
     };
     $('#resetTask').onclick=()=>{
       const next=newTask(ep,G.s,level);
       if(ep===1)next.names=t.names.slice();
       Object.assign(t,next);select=-1;tool=0;save();draw();status();
     };
     if(!book)$('#askTask').onclick=()=>G.ask('请汐音陪你一起做完？可以直接接着读，已经写下的名字会保留。','一起完成',()=>{t.help=true;complete(t)});
   }
   $('#doneTask').onclick=()=>{if(solved(ep,t,level))complete(t)};
   draw();status();
 }
 function assist(ep,t,level=0){
   const {kind,n,order}=describe(ep,level);
   if(kind==='path'){
     const k=t.path.findIndex((v,i)=>v!==order[i]);
     t.path=order.slice(0,1+(k<0?t.path.length:k));
     return k<0?'「往这边走。」':'「我们退回岔路口，再走这边试试。」';
   }
   if(kind==='pairs'){
     const first=t.open.length===1?t.open[0]:t.a.findIndex(v=>!t.found.includes(v>>1));
     const other=t.a.indexOf(t.a[first]^1);
     t.found.push(t.a[first]>>1);t.open=[];
     return '「你看，第 '+(first+1)+' 张和第 '+(other+1)+' 张是一对。」';
   }
   if(ep===1){const i=t.pots.indexOf(Math.min(...t.pots));t.pots[i]++;return '汐音替第 '+(i+1)+' 杯做了一步。'}
   if(ep===6){const [i,j]=pours(t.water)[0];t.water=pour(t.water,i,j);return '从 '+caps[i]+' 份壶倒进 '+caps[j]+' 份壶。'}
   const i=t.a.findIndex((v,i)=>i!==v),j=t.a.indexOf(i);
   [t.a[i],t.a[j]]=[t.a[j],t.a[i]];
   return '汐音把第 '+(i+1)+' 和第 '+(j+1)+' 个位置交换了。';
 }
 Object.assign(S,{validTask,newTask,playTask,renderTask,describe,solved,tag,pours,assist});
})(JA);
