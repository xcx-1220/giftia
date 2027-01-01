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
   if(done){
     $('.library .actions').insertAdjacentHTML('afterend','<div class="actions"><button class="btn primary" id="satOpen">周六不用打卡 · 八周厨房</button></div>');
     $('#satOpen').onclick=G.weekend;
   }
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

// Independent weekends can be played between chapters. Only menu codes enter the shared journal.
((G)=>{
  const {$,all,btn,show}=G;
  const meals=[
    ['麻婆豆腐','豆腐 花椒 豆瓣','切小方块|炒香豆瓣|推入豆腐|撒花椒','轻一点。铲子从后面推，它就不会碎。','她练了两次，最后把最方正的一块搁在你碗里。'],
    ['清炒西兰花','西兰花 蒜 盐','掰小朵|洗净|炒香蒜末|下菜翻炒','想留一棵小树给我，带树干的。','汐音把两朵西兰花竖在米饭上。她说这是东门，旁边缺一辆自行车。'],
    ['萝卜鸡汤','萝卜 鸡肉 姜','切萝卜|焯鸡肉|加姜炖鸡|放萝卜','我去借两个带盖的碗，回来的时候想闻到姜味。','你们揭盖的动作太齐，两副眼镜同时藏进雾里。'],
    ['番茄炒蛋','番茄 鸡蛋 葱','打散鸡蛋|炒蛋盛出|番茄炒出汁|倒回鸡蛋','我喜欢有汤汁的，得留一点拌饭。','汐音把锅底最后一勺汁浇在两碗饭中间，发现桌上多了一条红线。'],
    ['宫保鸡丁','鸡肉 花生 辣椒','切丁|腌鸡丁|下辣椒炒鸡|放脆花生','最后才轮到花生。刚才尝的那两颗不能算进去。','她用筷子捡花生，捡到第七颗时把筷子倒过来，给你夹了第八颗。'],
    ['白米饭','大米 清水 芝麻','量米|淘米|添水焖饭|撒芝麻','今天做两个饭团。一大一小，猜拳赢的人先挑。','你们一个想挑小的，一个希望对方拿大的，谈判到最后两只饭团一样重。'],
    ['土豆烧牛肉','土豆 牛肉 姜','切牛肉|焯牛肉|加姜慢炖|土豆收汁','土豆要晚点才放。我要找得到它。','她挑了一块边角刚开始化掉的土豆，在盘里滚了一圈汤汁。'],
    ['小汤圆','糯米粉 清水 红糖','加水揉面|搓小圆子|煮至浮起|舀进糖水','我想搓一颗特别小的，浮起来的时候叫我。','小的那颗躲在勺背。汐音说它搭了一班不用自己游泳的船。'],
    ['拍黄瓜','黄瓜 蒜 香醋','洗黄瓜|拍松切块|拌蒜末|淋香醋','我按着菜板。隔壁还在排练，趁他们敲鼓的时候拍。','最后一拍正好赶上休止符，墙那头有人很认真地说了声谢谢。']
  ];
  const weeks=[
    ['空出来的那一格','汐音起早了两个小时。到长桥才记起今天用不着去开门。她把那串不在身边的钥匙在口袋里找了一遍，摸到一张共享厨房的体验券。','两个人一张券，限周六。你今天是来见我的，还是正好有空？',
      '我特意把今天空出来了','那我也承认。券是上周领的，给你发消息的时间，我在备忘录里改了三次。','陪我去把今天过掉吧','好。先不规定几点散。要是三点就困了，咱们三点就回去。'],
    ['冰箱第二层','厨房剩下半卷纸胶带。别人写了名字和取走的日期，汐音在你们的保鲜盒上画了一扇歪窗户，又在右边贴了一块空白。','一人一半。你那边要画什么？',
      '画一只从你窗前飞过去的鸟','鸟尾巴稍微过一点界吧。我从这扇窗户里也想看见它。','写上你的周三和我的周五','那就算排好班了。周三我多带一只橘子，给周五的你。'],
    ['退回来的伞','周六下雨。一把伞在图书馆门口站了四十分钟，伞下是你和一袋越来越沉的菜。汐音跑来的时候，鞋尖已经湿透。她低头把伞柄转了半圈。','我昨晚就知道今天会晚，怕你说下周再见，没敢告诉你。你生气了吗？',
      '有点。下次让我自己决定等不等','好。我现在就说，下周上午也有事。你愿意把这顿饭挪到四点吗？','我想先找个地方把鞋烤干','好。等鞋干了，刚才那个问题也让我再问一遍。你不用急着说没事。'],
    ['下午四点的早饭','四点整，汐音把早餐铺最后一袋豆浆放在桌子上。两个人都忘了吃午饭。太阳从百叶窗漏下来，落在她手腕上，像一条会慢慢走的表带。','等会儿能不能借你十分钟？我写了个开头，一读给你听就想改。','背对背坐着听','这一招真管用。你不看我，我就能把写到你的那一段读完。','边洗碗边读给我听','等一下，水开小点。接下来的两行里有一处停顿，我想让你听出来。'],
    ['两只旧瓷碗','在青春广场的旧物摊上，她挑中了一只缺釉的蓝碗。摊主说另一只被人买走了。你低头看自己刚才买的那一只，底下也画着同样的小鱼。','我有个不大讲理的请求。今天吃完饭，能不能把你的那只也留给我？','让两条鱼先住在一起','我怕你误会我想把它们都要走。其实我想试试，柜子里有你的东西是什么感觉。','我们每周换一次用吧','这一周是你的，下一周是我的。那两条鱼也算有了一条固定的洄游路线。'],
    ['有人敲了两下','小满把鼻子贴在门玻璃上。她来还一本鸟类图鉴，书里掉出一张纸，画着两只长腿的鸟和一张只有三条腿的桌子。','她问咱们，没开灯的那些周末，故事里的人都去哪儿了？','请她在画里添一扇厨房的窗','小满画了三只碗。哎，我好像知道第三只是谁的了。','让故事里的人也放一天假','那我帮她把最后一页留白。下次她来，想添什么都可以。'],
    ['独自吃的那份','汐音带来了两只饭盒。明天她要一个人坐很早的车，去街另一头看一场旧电影。你把筷子放到第三个座位上，才发现她只买了一张票。','我练习了很久，才敢跟喜欢一起吃饭的人说，明天想一个人去。','给她装一份路上吃的','那我给你留一份当午饭。别等我，我可能想坐到字幕全部放完。','回来时讲一个你喜欢的镜头','只讲一个好难。那我回来的路上就慢慢挑，到长桥的时候应该刚好。'],
    ['留在桌上的钥匙','最后一张券用完了。管理员来收围裙，随手递给汐音一把小钥匙。柜子可以续租，里面正好放两只碗。一张新的周历压在钥匙底下。','这八个周六我都很喜欢。但是以后有些周六，我想什么都不做。那样也能来找你吗？','留一把钥匙，想来就来','那我先把下礼拜的格子空出来。你来了的话，我们就坐着看一会儿水开。','把碗带走，下次去湖边吃','我来拿碗，你替我把门带上。今天还有一段路，可以慢慢走。']
  ];
  const after=['朗读会留下的半张节目单，被她折成了一只装葱花的小船。','从手抄本里带回来的种子终于抽了芽。她把它放上厨房的窗台。','耳机里还留着那句「今晚我们从这里读起」。她换了最后两个字，念成「吃起」。','铁皮盒还没到约定打开的日期。汐音往盒盖上贴了一张两人份的采购单。'];
  const pantry=[...new Set(meals.flatMap(m=>m[1].split(' ')))];
  const ok=(n,max)=>Number.isInteger(n)&&n>=0&&n<max;
  const unique=(a,max,len)=>Array.isArray(a)&&a.length<=len&&a.every((n,i)=>ok(n,max)&&a.indexOf(n)===i);
  function valid(w){
    if(w===undefined)return true;
    if(!w||!Array.isArray(w.past)||w.past.length>8||w.past.some(x=>!x||!ok(x.pick,2)||!ok(x.dish,9))||
      !unique(w.goods,pantry.length,3)||!unique(w.steps,4,4)||!ok(w.phase,6))return false;
    if(w.past.length===8||w.phase===0)return w.phase===0&&!w.goods.length&&!w.steps.length;
    if(!ok(w.pick,2)||!ok(w.dish,9))return false;
    return (w.phase>=3||!w.goods.length)&&(w.phase>=4||!w.steps.length)&&w.steps.every((v,i)=>v===i)&&
      (w.phase<4||w.goods.length===3&&w.goods.every(i=>meals[w.dish][1].split(' ').includes(pantry[i])))&&(w.phase===5?w.steps.length===4:w.steps.length<4);
  }
  function weekend(){
    const s=G.s;
    const w=s.weekend??={past:[],phase:0,goods:[],steps:[]};
    const d=w.past.length,t=weeks[d],m=meals[w.dish],pref=G.online?.prefs.meal;
    const wrap=(html,title=t?.[0]||'八张饭票')=>show(`<small>周六不用打卡　/　${d<8?'第 '+(d+1)+' 周':'尾声'}</small><h2>${title}</h2>${html}`,'saturday');
    const go=n=>{w.phase=n;G.save();weekend()};
    const next=n=>{G.$('#satNext').onclick=()=>go(n)};
    const onward=label=>`<div class="actions">${btn('play',label,'id="satNext"','primary')}</div>`;
    const history=w.past.map(({dish,pick},i)=>`<details><summary>${i+1}　${weeks[i][0]} · ${meals[dish][0]}</summary><p>${weeks[i][1]}</p><p>汐音　${weeks[i][2]}</p><p>你　${weeks[i][3+2*pick]}</p><blockquote>${weeks[i][4+2*pick]}</blockquote><p>${meals[dish][4]}</p></details>`).join('');
    if(d===8){
      const keep=w.past[7].pick===0;
      wrap(`<p>${keep?'钥匙穿进了蓝色的鞋带。第九个周六，门被推开两次。头一次是她，第二次她探出头来，问你怎么还站在门外。':'明远湖边没有桌子。两只蓝碗在膝盖上碰了碰，隔水有一只鸟受了惊，拍翅膀飞到桥的另一头。'}</p><blockquote>${w.past[4].pick?'小鱼绕了一圈，又游回来啦。':'看，今天它们还是挨着的。'}</blockquote>${history}`,keep?'水开之前':'两条鱼的湖');
      G.box.querySelector('h2').insertAdjacentHTML('afterend','<button class="btn primary" id="fromKitchen">去窗下的花圃</button>');
      $('#fromKitchen').onclick=G.yard.launch;
      return;
    }
    if(!w.phase){
      const L=G.spring.library;
      const extra=!d&&s.spring?.room?.day===12?after[['reading','seed','night','keep'].indexOf(L.closeId(s))]:'';
      const last=d?`<small>上周一起吃了${meals[w.past[d-1].dish][0]}。${d===2?(w.past[1].pick?'她在你画的鸟旁边点了一粒雨。':'盒子里躺着那只周三的橘子。'):''}</small>`:'';
      wrap(`${last}<p>${extra}${t[1]}</p><blockquote>${t[2]}</blockquote><div class="satChoices">${[0,1].map(i=>btn('',t[3+i*2],'data-satpick="'+i+'"','light')).join('')}</div>${history}`);
      all('[data-satpick]').forEach(b=>b.onclick=()=>{w.pick=+b.dataset.satpick;w.dish=pref??3;go(1)});
    }else if(w.phase===1){
      wrap(`<p>你　${t[3+w.pick*2]}</p><blockquote>${t[4+w.pick*2]}</blockquote>${onward('去共享厨房')}`);next(2);
    }else if(w.phase===2){
      wrap(`${G.online?.quote('meal')||''}<p>汐音把冰箱拉开了一条缝。「今天做什么？」</p><div class="satGrid">${meals.map(([name],i)=>`<button data-cook="${i}">${G.item(i,'food')}${name}${i===pref?'<small>聊天里提过</small>':''}</button>`).join('')}</div>`);
      all('[data-cook]').forEach(b=>b.onclick=()=>{w.dish=+b.dataset.cook;go(3)});
    }else if(w.phase===3){
      const goods=m[1].split(' '),ids=goods.map(v=>pantry.indexOf(v));
      for(let i=0;ids.length<9;i++){const j=(i+d+w.dish)%pantry.length;if(!ids.includes(j))ids.push(j)}
      const order=[3,6,1,5,2,7,0,8,4].map(i=>ids[(i+d)%9]);
      wrap(`<p>菜篮　·　挑三样做${m[0]}。${m[3]}</p><div class="satGrid">${order.map(i=>`<button data-goods="${i}" aria-pressed="${w.goods.includes(i)}">${pantry[i]}</button>`).join('')}</div><details><summary>看她写的采购单</summary>${m[1]}</details>${onward('回厨房')}`);
      all('[data-goods]').forEach(b=>b.onclick=()=>{const i=+b.dataset.goods;if(w.goods.includes(i))w.goods.splice(w.goods.indexOf(i),1);else if(w.goods.length<3)w.goods.push(i);else return G.toast('篮子满了，先拿出一样。');go(3)});
      $('#satNext').onclick=()=>w.goods.length===3&&w.goods.every(i=>ids.indexOf(i)<3)?go(4):G.toast('再对照一下采购单吧。');
    }else if(w.phase===4){
      const steps=m[2].split('|'),n=w.steps.length;
      wrap(`<p>${m[0]}　·　${n} / 4</p><blockquote>${n?steps.slice(0,n).join(' → '):m[3]}</blockquote><div class="satChoices">${[2,0,3,1].map(i=>(i+d+w.dish)%4).filter(i=>i>=n).map(i=>btn('',steps[i],'data-step="'+i+'"','light')).join('')}</div>`);
      all('[data-step]').forEach(b=>b.onclick=()=>{if(+b.dataset.step!==n)return G.toast('汐音提醒你，先'+steps[n]+'。');w.steps.push(n);go(n===3?5:4)});
    }else{
      wrap(`<center>${G.item(w.dish,'food')}</center><p>${m[4]}</p><blockquote>${d===7?'最后一次洗碗。我还想跟你抢一下。':'下个周六，围裙换你穿这条。口袋里有一颗糖。'}</blockquote>${onward(d===7?'把碗收好':'记进手账')}`,m[0]);
      $('#satNext').onclick=()=>{w.past.push({pick:w.pick,dish:w.dish});w.goods=[];w.steps=[];go(0)};
    }
  }
  Object.assign(G,{weekend,validWeekend:valid});
})(JA);
