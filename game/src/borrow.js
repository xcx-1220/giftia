'use strict';
((G)=>{
 const {$,all,spring:S,btn,esc,icon,scene,show,ask}=G;
 const L=S.library,{shifts,titles,projects,people,visits,points,progress,closeId,over,stage}=L;
 const phases=['library','lampTalk','borrow'];
 const active=s=>phases.includes(s.phase);
 const int=(n,k)=>Number.isInteger(n)&&n>=0&&n<=k;
 const empty=()=>({day:0,post:false,past:[],tray:[-1,-1,-1],project:-1});
 const clear=(s,from=0)=>{for(let j=from;j<12;j++)delete s.flags['lamp'+j]};
 function drop(s){clear(s);if(s.spring)delete s.spring.room}
 const booksValid=(a,blank)=>Array.isArray(a)&&a.length===3&&a.every((k,i)=>blank&&k===-1||int(k,11)&&a.indexOf(k)===i);
 function valid(s){
   const w=stage(s),isRoom=active(s),talk=s.phase==='lampTalk';
   if(!w)return !isRoom;
   if(s.spring.ep!==12||!int(w.day,12)||typeof w.post!=='boolean'||w.post&&!talk||w.day===12&&(talk||s.phase==='borrow'))return false;
   if(!Array.isArray(w.past)||w.past.length!==w.day+Number(w.post)||w.past.some(x=>!x||!int(x.project,2)||!booksValid(x.books,false)))return false;
   if(!booksValid(w.tray,true)||w.project!==-1&&!int(w.project,2))return false;
   if(s.phase!=='borrow'&&(w.tray.some(v=>v!==-1)||w.project!==-1))return false;
   for(let i=0;i<12;i++){
     const v=s.flags['lamp'+i],q=i===w.day&&w.post?L.lines(s).findIndex(x=>x.options):-1;
     const answered=i<w.day||q>=0&&(s.line>q||s.line===q&&!!s.reply);
     if(answered?!['0','1','2'].includes(v):v!=null)return false;
   }
   return true;
 }
 function enter(){G.s.spring.room??=empty();G.go('library')}
 const dayName=d=>d<12?'值班 '+shifts[d][0]:'值班终章';
 const caption=s=>shifts[stage(s).day]?.[1]||over[closeId(s)][0];
 function jump(d){
   const s=G.s,w=stage(s);
   if(d>w.day||d>=12)return;
   const go=()=>{
     w.day=d;w.post=false;w.past.length=d;w.tray=[-1,-1,-1];w.project=-1;
     s.log=s.log.filter(([t])=>t>=-18-d);
     clear(s,d);G.go('lampTalk');
   };
   if(w.day>d)ask('从 '+shifts[d][0]+' 重新值班？这周起的借阅、布置和选择会重新记录，手动档和收藏保留。','重新值班',go);else go();
 }
 function next(){
   const s=G.s,w=stage(s);
   if(!w.post){G.go('borrow');return}
   w.day++;w.post=false;
   if(w.day===12){G.meta.lamps[closeId(s)]=true;G.write('shelf',G.meta)}
   enter();
 }
 const num=i=>String(i+1).padStart(2,'0');
 const hourClock=h=>`<span class="hourClock">${[0,1,2,3,4].map(i=>`<i class="${i<h?'on':''}"></i>`).join('')}</span>`;
 const art=['play','plant','music'];
 function room(){
   const s=G.s,w=stage(s),d=w.day,{matched,hours,friends}=progress(w),done=d===12;
   G.start('library','lantern',null);G.unlock('lantern');
   const [end,desc]=done?over[closeId(s)]:['借一盏灯','图书室从今天起开晚班。十二个周六，六位熟客，还有一只想借读者的小狗。'];
   const detail=done?`${friends.filter(n=>n>=8).length} 位熟客留下了心意　·　${matched} 次找到心愿书`:d?'下一班　'+shifts[d].join('　'):'接续「'+S.endings[S.ending(s)][0]+'」';
   scene.innerHTML=`<section class="term paper library">
     <div class="volume"><span>第二年　/　图书室晚班</span><i></i><b>${d} / 12</b></div>
     <h2>${end}</h2>${G.online?.quote('library')||''}<p>${desc}</p>
     <div class="roomProjects">${projects.map(([name,text],i)=>`<div>${icon(art[i])}<section><b>${name}</b><small>${text}</small></section><span>${hours[i]>=5?'已开放':hours[i]+' / 5 小时'}${hourClock(hours[i])}</span></div>`).join('')}</div>
     <p class="nextDuty">${detail}</p>
     <div class="actions">${btn('book','值班簿','id="duties"')}${btn('leaf','读者卡','id="patrons"')}${done?btn('save','导出晚班','id="lampOut"','primary'):btn('play',d?'下一班':'开灯','id="onDuty"','primary')}</div>
     <div class="actions">${btn('back','回到春季篇','id="toSpring"','bare')}${btn('home','回到标题','id="toTitle"','bare')}</div>
    </section>`;
   if(done)$('#lampOut').onclick=take;else $('#onDuty').onclick=()=>jump(d);
   $('#duties').onclick=diary;
   $('#toSpring').onclick=()=>G.go('springEnd');$('#toTitle').onclick=G.home;
   $('#patrons').onclick=()=>{
     const last=people.map((p,i)=>{
       const j=w.past.findLastIndex((x,k)=>visits[k].some(v=>v[0]===i));
       const k=j<0?-1:visits[j].findIndex(v=>v[0]===i);
       const info=j<0?'还没有来借过书':points(j,w.past[j].books)[k]?'上次带走了《'+titles[w.past[j].books[k]][0]+'》':'上次的书还没找到';
       return `<div>${icon(friends[i]>=8?'heart':'book')}<section><b>${p}</b><small>${info}</small></section><span>${friends[i]>=8?'留下心意':friends[i]+' / 8'}</span></div>`;
     }).join('');
     show(`<small>图书室晚班</small><h2>常来的六位读者</h2><div class="roomProjects">${last}</div><p>选中心愿书记两格，另一本合意的书记一格。攒到八格，会有一件只属于那位读者的小事。</p>`);
   };
 }
 function take(){
   const s=G.s,w=stage(s),lines=['江安慢信 · 借一盏灯',s.name+' 与 汐音',''];
   w.past.forEach(({books,project},d)=>{
     lines.push(shifts[d].join('　'),'晚班布置　'+projects[project][0]);
     visits[d].forEach(([p,,,wish],i)=>lines.push(people[p]+'　'+wish,'推荐　'+titles[books[i]][0]));
     s.log.filter(([t])=>t===-19-d).forEach(([,who,line])=>lines.push(who==='旁白'?line:who+'　'+line));lines.push('');
   });
   if(w.day===12)lines.push(...over[closeId(s)]);
   const a=document.createElement('a');a.download='江安慢信-晚班值班簿.txt';
   a.href=URL.createObjectURL(new Blob(['\uFEFF'+lines.join('\r\n')],{type:'text/plain;charset=utf-8'}));a.click();setTimeout(()=>URL.revokeObjectURL(a.href),4000);
 }
 function diary(){
   const s=G.s,w=stage(s);
   show(`<small>借一盏灯　/　第二年秋天</small><h2>图书室值班簿</h2>
    <div class="episodes">${shifts.map(([date,name],i)=>`<button data-duty="${i}" ${i>=w.day?'disabled':''}><b>${num(i)}</b><span>${name}</span><small>${date}</small>${icon(i<w.day?'book':'mail')}</button>`).join('')}</div>
    <div class="actions">${w.day?btn('save','导出已完成的晚班','id="lampOut"'):''}${btn('back','合上','id="closeBook"')}</div>`);
   if(w.day)$('#lampOut').onclick=take;
   $('#closeBook').onclick=G.hide;
   all('[data-duty]').forEach(b=>b.onclick=()=>{
     const d=+b.dataset.duty,entry=w.past[d],marks=points(d,entry.books);
     show(`<small>${shifts[d][0]}　/　${projects[entry.project][0]}</small><h2>${shifts[d][1]}</h2>
      ${visits[d].map(([p,,,wish],i)=>`<p>${people[p]}　《${titles[entry.books[i]][0]}》　${['待找','另一种读法','心愿书'][marks[i]]}</p><small>${wish}</small>`).join('')}
      <div class="history">${s.log.filter(l=>l[0]===-19-d).map(([,who,line])=>`<p><small>${esc(who)}</small>${esc(line)}</p>`).join('')}</div>
      <div class="actions">${btn('undo','重选这班','id="restartDuty"')}${btn('back','回值班簿','id="listDuty"','primary')}</div>`);
     $('#listDuty').onclick=diary;$('#restartDuty').onclick=()=>jump(d);
   });
 }
 function borrow(){
   const s=G.s,w=stage(s),d=w.day,{hours}=progress(w),guest=visits[d];
   G.start('borrow','lantern',null);
   let chosen=Math.max(0,w.tray.indexOf(-1)),preview=-1;
   scene.innerHTML=`<article class="term paper loans"><div class="volume"><span>借一盏灯　/　第 ${d+1} 班</span><i></i><b>${shifts[d][0]}</b></div>
      <h2>今天谁来借书</h2>
      <div class="borrowers"></div><p id="wish"></p>
      <div class="loanGrid"></div>
      <p id="jacket" aria-live="polite"></p>
      <small>选两本以上心愿书，可以多腾出一小时。今晚用在哪里？</small>
      <div class="borrowers" id="projects"></div>
      <div class="actions">${btn('help','请汐音选一本','id="findOne"','bare')}${btn('check','盖章借出','id="checkOut"','primary')}</div>
     </article>`;
   function put(v){
     const old=w.tray.indexOf(v);
     if(old>=0)w.tray[old]=w.tray[chosen];
     w.tray[chosen]=v;preview=v;
     const todo=w.tray.indexOf(-1);if(todo>=0)chosen=todo;
     G.fx('tap');G.save();draw();
   }
   function draw(){
     const top=$('.loans').scrollTop;
     $('.borrowers').innerHTML=guest.map(([p],i)=>`<button data-reader="${i}" aria-pressed="${chosen===i}">${people[p]}<small>${titles[w.tray[i]]?.[0]||'待选书'}</small></button>`).join('');
     $('#wish').textContent='「'+guest[chosen][3]+'」';
     $('.loanGrid').innerHTML=titles.map(([name,tag,desc],v)=>{
       const k=w.tray.indexOf(v);
       return `<button data-title="${v}" aria-pressed="${k===chosen}" title="${desc}" style="--spine:${['#bb704c','#43827a','#858fb1','#bd9e61'][v%4]}"><b>${name}</b><small>${k<0?tag:'已选 · '+people[guest[k][0]]}</small></button>`;
     }).join('');
     $('#projects').innerHTML=projects.map(([name],i)=>`<button data-project="${i}" aria-pressed="${w.project===i}">${name}<small>${hours[i]>=5?'已开放 · '+hours[i]+' 时':hours[i]+' / 5 小时'}</small></button>`).join('');
     $('#jacket').textContent=preview<0?'先点读者，再挑书。选到已分配的书会互换。':'《'+titles[preview][0]+'》　'+titles[preview][2];
     all('[data-reader]').forEach(b=>b.onclick=()=>{chosen=+b.dataset.reader;preview=w.tray[chosen];draw()});
     all('[data-title]').forEach(b=>{
       const v=+b.dataset.title;
       b.onclick=()=>put(v);
       b.onfocus=b.onpointerenter=()=>{$('#jacket').textContent='《'+titles[v][0]+'》　'+titles[v][2]};
     });
     $('#projects').querySelector('[data-project="'+G.online?.prefs.project+'"]')?.classList.add('fromChatPick');
     all('[data-project]').forEach(b=>b.onclick=()=>{w.project=+b.dataset.project;G.save();draw()});
     $('#checkOut').disabled=w.tray.includes(-1)||w.project<0;
     $('#findOne').disabled=points(d,w.tray).every(v=>v===2);
     $('.loans').scrollTop=top;
   }
   $('#findOne').onclick=()=>{
     if(w.tray[chosen]===guest[chosen][1])chosen=points(d,w.tray).findIndex(v=>v!==2);
     if(chosen>=0)put(guest[chosen][1]);
   };
   $('#checkOut').onclick=()=>{
     w.past.push({books:w.tray.slice(),project:w.project});
     w.tray=[-1,-1,-1];w.project=-1;w.post=true;G.go('lampTalk');
   };
   draw();
 }
 const details=()=>Object.entries(over).map(([id,[name,desc]],i)=>`<details><summary>${num(i)}　${G.meta.lamps[id]?name:'晚班记事　·　查看线索'}</summary><p>${G.meta.lamps[id]?desc:['最后为朗读会留一盏灯。','多花时间照顾种子，最后把灯放在最常去的角落。','给听音角多留一点时间，再把灯留在那里。','把时间还给彼此。'][i]}</p></details>`).join('');
 Object.assign(L,{active,phases,valid,dayName,caption,enter,drop,jump,next,room,borrow,diary,details});
})(JA);
