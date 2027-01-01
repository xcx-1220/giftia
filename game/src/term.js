'use strict';
// Spring can continue a real December save or start on its own without inventing autumn achievements.
((G)=>{
 const {$,all,btn,esc,icon,scene,show,ask,toast,write,spring:S}=G;
 const {chapters,endings,profile,label,relations,key,pick,ending}=S;
 const phases=['orchard','spring','springPlay','springEnd','club','library','lampTalk','borrow'];
 const active=s=>phases.includes(s.phase);
 const byId=(o,id)=>typeof id==='string'&&Object.hasOwn(o,id);
 const int=(a,b)=>Number.isInteger(a)&&a>=0&&a<=b;
 const str=(a,n)=>typeof a==='string'&&a.length<=n&&!/[\r\n]/.test(a);
 const meets={two:'两个人的约定',seat:'靠窗留座',own:'想见就说'};
 const fresh=prior=>({ep:0,part:0,start:prior,work:null,records:[],read:[],games:{}});
 function valid(s){
   const w=s.spring;
   if(!w)return !active(s);
   if(!str(s.name,12)||s.day!==13||!int(w.ep,12)||!int(w.part,1)||w.part&&s.phase!=='spring')return false;
   if(w.start!=null){
     if(!byId(label,w.start.past)||!byId(relations,w.start.rel)||!byId(meets,w.start.meet)||!active(s)||s.free||s.winter||s.ending||s.saves.length||s.pages.length)return false;
   }else if(s.winter?.ep!==6||!s.ending)return false;
   if(w.ep>=12&&['spring','springPlay'].includes(s.phase)||s.phase==='springEnd'&&w.ep!==12)return false;
   if(!Array.isArray(w.read)||w.read.length>360||w.read.some(v=>!str(v,110)))return false;
   if(!Array.isArray(w.records)||w.records.length!==w.ep+w.part)return false;
   for(let i=0;i<w.records.length;i++){
     const record=w.records[i];
     if(!record||typeof record.help!=='boolean'||!int(record.moves,999999))return false;
     if(i===1&&(!Array.isArray(record.names)||record.names.length!==3||record.names.some(n=>!str(n,6))))return false;
     if(i===11&&(!str(record.note,42)||!int(record.ink,3)||!int(record.stamp,5)))return false;
   }
   if(!S.library.valid(s)||!w.games||!S.clubValid(w.games,s.phase==='club'))return false;
   if(s.phase==='springPlay'?!S.validTask(w.ep,w.work):w.work!=null)return false;
   const now=2*w.ep+w.part;
   for(let i=0;i<24;i++){
     const v=s.flags['spr'+i],answered=v!=null;
     if(answered&&!['0','1','2'].includes(v))return false;
     if(i<now&&!answered||i>now&&answered)return false;
     if(i===now){
       const q=s.phase==='spring'?S.lines(s).findIndex(l=>l.options):-1;
       const expected=s.phase==='springPlay'||q>=0&&(s.line>q||s.line===q&&!!s.reply);
       if(answered!==expected)return false;
     }
   }
   return true;
 }
 function stamp(s){return S.library.active(s)?S.library.dayName(s.spring.room.day):s.spring.ep===12?'春季终章':'春 '+chapters[s.spring.ep][0]}
 const caption=s=>S.library.active(s)?S.library.caption(s):chapters[s.spring.ep]?.[1]||endings[ending(s)][0];
 const options=table=>Object.entries(table).map(([k,t])=>`<option value="${k}">${t}</option>`).join('');
 function newStory(latest){
   show(`<small>等风的人　/　春季篇</small><h2>从三月开始</h2>
     <p>选好你们的前情，就能单独玩完这十二话。读入冬日通关存档，还能接上之前的手账、书签和照片。</p>
     <form id="sprForm" class="options"><label>她叫你<input id="sprName" value="${esc(latest?.name||'')}" placeholder="你的称呼" maxlength="12" required autocomplete="off"></label>
     <label>冬日节目<select id="sprAir">${options(label)}</select></label>
     <label>你们的关系<select id="sprRel">${options(relations)}</select></label>
     <label>开学的约定<select id="sprMeet">${options(meets)}</select></label>
     <div class="actions">${latest?.winter?.ep===6?btn('book','接续已有故事','type="button" id="sprKeep"'):''}${btn('play','从春天出发','type="submit"','primary')}</div></form>
     <small>单独开篇不会替你领取秋冬篇的任何收藏。</small>`,'springForm');
   if($('#sprKeep'))$('#sprKeep').onclick=()=>{G.loadGame(latest);if(!active(G.s)&&['walk','end','coda','season'].includes(G.s.phase))enter()};
   $('#sprForm').onsubmit=e=>{
     e.preventDefault();const name=$('#sprName').value.trim();
     if(!name){$('#sprName').focus();return}
     const prior={past:$('#sprAir').value,rel:$('#sprRel').value,meet:$('#sprMeet').value};
     const run=()=>{G.s={...G.newState(),day:13,name,spring:fresh(prior)};G.go('orchard')};
     if(latest)ask('从春天重新出发会替换自动存档。手动档和已收录的回忆保留。','重新出发',run);else run();
   };
 }
 function enter(){G.s.spring??=fresh(null);G.go('orchard')}
 function drop(s){
   S.library.drop(s);delete s.spring;
   for(let i=0;i<24;i++)delete s.flags['spr'+i];
 }
 function begin(ep){
   const s=G.s,w=s.spring;if(ep>w.ep||ep>11)return;
   const run=()=>{
     S.library.drop(s);w.ep=ep;w.part=0;w.work=null;w.records.length=ep;
     for(let i=ep*2;i<24;i++)delete s.flags['spr'+i];
     s.log=s.log.filter(([day])=>day>=-6-ep);
     G.go('spring');
   };
   if(ep<w.ep)ask('从第 '+(ep+1)+' 话重来？这会改写本话及以后的春季剧情、题字与图书室晚班，保留手动档、课后挑战与收藏。','回到这话',run);
   else run();
 }
 function readKey(s,include){
   const w=s.spring;
   const path=Array.from({length:2*w.ep+w.part+Number(include)},(_,i)=>s.flags['spr'+i]??'').join('');
   return [w.ep,w.part,Number(include),path,w.records.map(r=>Number(r.help)).join(''),w.records[1]?.names?.join('|'),w.records[11]?.note].join('/');
 }
 function skipTo(s,lines){
   if(s.reply)return -1;
   const q=lines.findIndex(l=>l.options);if(q===s.line)return -1;
   const before=s.line<q,stop=before?q:lines.length-1;
   return stop>s.line&&s.spring.read.includes(readKey(s,!before))?stop:-1;
 }
 function finishTask(record){
   const w=G.s.spring;
   w.records.push(record);w.work=null;w.part=1;G.go('spring');
 }
 function next(){
   const s=G.s,w=s.spring;
   for(const k of [readKey(s,false),readKey(s,true)])if(!w.read.includes(k))w.read.push(k);
   w.read=w.read.slice(-360);
   if(!w.part){w.work=S.newTask(w.ep,s);G.go('springPlay');return}
   w.part=0;w.ep++;
   if(w.ep===12){
     G.meta.summers[ending(s)]=true;write('shelf',G.meta);G.go('springEnd');
   }else enter();
 }
 const num=i=>String(i+1).padStart(2,'0');
 const books=['三月的窗','第二次发芽','返程之前'];
 function orchard(){
   const s=G.s,w=s.spring,{past,rel}=profile(s);
   G.start('orchard',w.ep<4?'april':w.ep<8?'seedling':'platform',null);
   G.unlock(G.screen.dataset.bg);
   scene.innerHTML=`<section class="term paper">
     <div class="volume"><span>春季篇　/　${relations[rel]}</span><i></i><b>${w.ep} / 12</b></div>
     <h2>等风的人</h2>
     <p class="springPitch">${w.ep===0?'「'+label[past]+'」之后，汐音想要一个留给自己的星期三。':w.ep<4?'从空出来的一个下午，开始等一粒种子。':w.ep<8?'长在玻璃背后的叶子，也有自己的方向。':w.ep<12?'这一张票，要带你去谁的夏天？':'六月以后，行李签上还留着你的字。'}</p>
     <div class="termTabs">${books.map((t,i)=>`<button data-book="${i}">${t}</button>`).join('')}</div>
     <div class="termPages"></div>
     <div class="actions">${btn('star','课后','id="club"')}${btn('book','春日手账','id="sprDiary"')}${btn('play',w.ep===12?'重看结局':w.ep?'下一话':'第一话','id="sprNext"','primary')}</div>
     <button id="returnWinter">${icon('back')}${w.start?'回到标题':s.free?'回到校园':'回到冬日结局'}</button>
   </section>`;
   const list=i=>{
     all('[data-book]').forEach(b=>b.setAttribute('aria-pressed',+b.dataset.book===i));
     $('.termPages').innerHTML=chapters.slice(i*4,i*4+4).map(([date,name,task],n)=>{
       const j=i*4+n;
       return `<button data-spr="${j}" class="${w.ep===j?'here':''}" ${j>w.ep?'disabled':''}><b>${num(j)}</b><span>${name}<small>${task}</small></span><time>${date}</time>${icon(w.ep>j?'check':w.ep===j?'play':'mail')}</button>`;
     }).join('');
     all('[data-spr]').forEach(b=>b.onclick=()=>begin(+b.dataset.spr));
   };
   all('[data-book]').forEach(b=>b.onclick=()=>list(+b.dataset.book));
   list(Math.min(2,Math.floor(w.ep/4)));
   $('#sprNext').onclick=()=>w.ep===12?G.go('springEnd'):begin(w.ep);
   $('#club').onclick=()=>G.go('club');
   $('#sprDiary').onclick=diary;
   $('#returnWinter').onclick=()=>w.start?G.home():G.go(s.free?'walk':'coda');
 }
 function diary(){
   const s=G.s,w=s.spring,{past,rel,meet}=profile(s);
   show(`<small>${label[past]}　·　${meets[meet]}</small><h2>春日手账</h2>
    <p>${esc(s.name)} 与汐音　·　${relations[rel]}　·　${w.ep} / 12 话</p>
    ${w.records[1]?`<p class="sprNames">${icon('plant')} ${w.records[1].names.map(esc).join('　·　')}</p>`:''}
    <div class="episodes">${chapters.slice(0,w.ep).map(([date,name],i)=>`<button data-review="${i}"><b>${num(i)}</b><span>${name}</span><small>${date}</small>${icon('book')}</button>`).join('')||'<p>第一话结束后，可以在这里回顾和重选。</p>'}</div>
    <div class="actions">${w.ep?btn('save','导出手账','id="takeSpring"'):''}${!w.start?btn('book','秋日手账','id="oldBook"'):''}${btn('back','合上','id="shut"')}</div>`);
   $('#shut').onclick=G.hide;
   if($('#oldBook'))$('#oldBook').onclick=()=>G.journal('days',true);
   if($('#takeSpring'))$('#takeSpring').onclick=take;
   all('[data-review]').forEach(b=>b.onclick=()=>{
     const ep=+b.dataset.review;
     show(`<small>第 ${ep+1} 话　/　${chapters[ep][0]}</small><h2>${chapters[ep][1]}</h2>
       <div class="history">${s.log.filter(l=>l[0]===-7-ep).map(([,name,line])=>`<p><small>${esc(name)}</small>${esc(line)}</p>`).join('')}</div>
       <div class="actions">${btn('undo','重选本话','id="rewrite"')}${btn('back','回手账','id="listBack"','primary')}</div>`);
     $('#rewrite').onclick=()=>begin(ep);$('#listBack').onclick=diary;
   });
 }
 function take(){
   const s=G.s,w=s.spring;
   const lines=['江安慢信 · 等风的人',s.name+' 与 汐音',''];
   chapters.slice(0,w.ep).forEach(([date,name],i)=>{
     lines.push(date+'　'+name);
     s.log.filter(l=>l[0]===-7-i).forEach(([,who,line])=>lines.push(who==='旁白'?line:who+'　'+line));lines.push('');
   });
   if(w.ep===12)lines.push(endings[ending(s)][0],w.records[11].note);
   const a=document.createElement('a');a.download='江安慢信-春日手账.txt';
   a.href=URL.createObjectURL(new Blob(['\uFEFF'+lines.join('\r\n')],{type:'text/plain;charset=utf-8'}));a.click();setTimeout(()=>URL.revokeObjectURL(a.href),4000);
 }
 function credits(){
   const s=G.s,w=s.spring,[title,line]=endings[ending(s)];
   G.start('springEnd','april',null);
   scene.innerHTML=`<article class="term paper finalTrip">
    <div class="volume"><span>等风的人　/　暑假来信</span><i></i><b>09.08</b></div>
    <h2>${title}</h2><p>${line}</p>${S.tag(w.records[11])}
    <p class="memoFoot">${esc(s.name)}，开学前我去了一趟旧教室。窗台上三只小圆印还在。我借你的半扇窗，想再续一年。</p>
    <button class="broadcast" id="onLantern">${icon('book')}<span><small>第二年　·　图书室晚班</small>${w.room?'继续值班 · '+w.room.day+' / 12':'借一盏灯'}</span>${icon('arrow')}</button>
    <div class="actions">${btn('book','十二话目录','id="toChapters"')}${btn('save','带走手账','id="exportBook"','primary')}</div>
    <div class="actions">${btn('star','去课后','id="moreClub"','bare')}${btn('home','回到标题','id="homeAgain"','bare')}</div>
   </article>`;
   $('#onLantern').onclick=S.library.enter;$('#toChapters').onclick=enter;$('#exportBook').onclick=take;$('#moreClub').onclick=()=>G.go('club');$('#homeAgain').onclick=G.home;
 }
 const details=()=>Object.entries(endings).map(([id,[name,desc,hint]],i)=>`<details><summary>${num(i)}　${G.meta.summers[id]?name:'暑假来信　·　查看线索'}</summary><p>${G.meta.summers[id]?desc:hint}</p></details>`).join('');
 const render=()=>({orchard,springEnd:credits,springPlay:S.playTask,club:S.club})[G.s.phase]();
 Object.assign(S,{phases,active,valid,stamp,caption,meets,enter,drop,begin,skipTo,finishTask,next,diary,details,newStory,render});
})(JA);
