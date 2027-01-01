'use strict';
// Each leaf in the puzzle book can be revisited. Marks and letters survive a chapter rewind.
((G)=>{
 const {$,all,btn,icon,scene,show,spring:S}=G;
 const types={path:[9,'去车站'],pairs:[5,'洗相片'],cord:[7,'解线扣']};
 const letters=[
  [1,'占座','我把包放在对面的椅子上，占了半个下午的座。你来的时候问，刚才还有谁在这儿？\n我说，刚才只有一个想让你坐对面的人。'],
  [3,'图书馆失物招领','捡到半支很短的铅笔。削得太勤了，笔杆上「借汐音」只剩一个音。\n物归原主之前，想借它把这封信写完。'],
  [6,'今天的雨','长桥上有个人，一边打着伞一边伸手接雨。\n我也试了一下。手心里的水一直掉，旁边那个人就把另一只手也给了我。你到底什么时候跟上来的？'],
  [10,'晚饭','我站在橱窗前，打饭阿姨说，今天也是两碗？我说今天只要一碗。\n她给我多舀了一勺。我端回去才发现，是你爱吃的那个菜。'],
  [15,'借车卡','今天去江安河边骑车了。第一圈我骑得很快，路过你常停下来的地方，看见一只白鹭。\n然后就没骑第二圈。那只白鹭跟你一样，有本事让人把自行车锁起来。'],
  [21,'一号听众','器材室那台坏掉的录音机，今天忽然好了。里面只有一段拖椅子的响声。\n拖到一半停下来，有人用气声提醒，轻一点，她睡着了。\n好啦。现在我知道是谁把外套留给我了。'],
  [30,'小菜一碟','今天学会了煎蛋。第一只碎了，第二只也碎了。\n最后那一只完完整整，我决定奖励自己，先把它吃了。明天再专门给你煎一只。'],
  [40,'停电以后','停电了，整栋楼的窗户都开了。有人在楼下喊，借个光。\n我就把手机的电筒打开。窗户里接二连三亮了好多个。\n你在对面那栋晃了两下，我也晃了两下。'],
  [50,'寄给下周三','想把今天寄到下周三去。里面有一碗小面，三张车票，你和我。\n邮局说超重。只好我们自己再走一趟。'],
  [60,'写你的名字','自习时胡乱写了好几页，写完才看清，一半是你的名字。\n另一半？另一半在练我的签名。两张借阅单，要两个人签。'],
  [75,'缺角','有人把光盘装进了旧信封。圆的，薄薄的，贴到窗户上像个月亮。\n你说月亮得有阴晴圆缺。\n今天我把窗帘往回拉了一点。再过一周，就能替你放出一个满月。'],
  [90,'排练','我在空教室里排练了三遍。先看一眼讲台，再看一眼最后一排，然后说出第一句话。\n你推门进来，我刚好说，你怎么才来呀。\n那其实就是第一句话。'],
  [105,'冲印店','我冲了两份照片，装底片的小袋子只有一只。店员拿了个信封，问我，另一位姓什么？\n我在上面写了「{name}」。刚下过雨，墨迹有一点散开。'],
  [120,'临时保管','晚风把教室里所有的纸都吹起来了。你抓住两张，我抓住两张，剩下一张飘到楼下。\n下去捡的时候才看清，是很久以前的一张外卖单。\n我到现在还留着它。那天是你第一次问我，要不要一起吃晚饭。'],
  [135,'站牌','车站边上新换了线路图。最底下一行小字说，此站不停。\n你说那我们要不要走去下一站。\n真奇怪，走过一站以后，我们好像都忘了自己原来要坐车。'],
  [150,'不小心','已经很会在吵闹的地方听出你的脚步声了。我有一次想故意认错，吓你一跳。\n结果一回头就笑了。下次你走轻一点。'],
  [165,'借条背面','那张借条的背面，还有我用铅笔写的一行小字。\n要是半扇窗的租期到了，想续，就在这里写个好。\n昨天我看见一个被擦掉又重新写过的好，旁边还有两个很重的感叹号。'],
  [180,'有一页没装订','最后一页是我故意没装订进去的。\n找个有风的日子，把它折成纸飞机，站在窗台边上，轻轻一松手。\n我就在楼下。接到了会大声喊你的名字。']
 ];
 const okType=k=>typeof k==='string'&&Object.hasOwn(types,k);
 const num=n=>Number.isInteger(n)&&n>0&&n<=60;
 function clubValid(g,active){
   if(!g||typeof g!=='object'||Array.isArray(g)||g.type!==undefined&&!okType(g.type)||g.page!==undefined&&(!Number.isInteger(g.page)||g.page<0||g.page>5))return false;
   if(g.shelf!==undefined){
     if(!g.shelf||typeof g.shelf!=='object'||Array.isArray(g.shelf))return false;
     for(const [id,r] of Object.entries(g.shelf)){
       if(!/^(path|pairs|cord)-([1-9]|[1-5][0-9]|60)$/.test(id)||!Number.isInteger(r)||Math.abs(r)>1000000)return false;
     }
   }
   if(!S.boardValid(g,active))return false;
   if(g.open!=null){
     const {type,level,task}=g.open;
     if(!active||!okType(type)||!num(level)||!S.validTask(types[type][0],task,level))return false;
   }
   return true;
 }
 function club(){
   const c=G.s.spring.games;
   c.shelf??={};c.type??='path';c.page??=0;
   if(c.atTable)return S.startBoard(c);
   const total=Object.keys(c.shelf).length;
   const mail=letters.filter(([k])=>total>=k);
   if(c.open){
     const {type,level,task}=c.open;
     const leave=()=>{c.open=null;G.go('club')};
     return S.renderTask(types[type][0],task,level,v=>{
       const id=type+'-'+level,best=c.shelf[id],score=Math.max(1,v.moves);
       if(best==null||best<0&&(!v.help||score< -best)||best>0&&!v.help&&score<best)c.shelf[id]=v.help?-score:score;
       leave();
       if(best==null&&letters[mail.length]?.[0]===total+1)letter(mail.length);
     },leave);
   }
   G.start('club','seedling',null);
   const back=()=>G.go('orchard');G.back=back;
   const tab=()=>Object.entries(types).map(([id,[ep,name]])=>`<button data-club="${id}" aria-pressed="${id===c.type}">${name}</button>`).join('');
   const btns=Array.from({length:10},(_,i)=>{
      const n=c.page*10+i+1,r=c.shelf[c.type+'-'+n];
      return `<button data-level="${n}" class="${r?'won':''}">${r?icon(r<0?'heart':'check'):icon('leaf')}<b>${String(n).padStart(2,'0')}</b><small>${r?Math.abs(r)+' 步':'未盖章'}</small></button>`;
   });
   scene.innerHTML=`<article class="term paper clubBook">
    <div class="volume"><span>课后时光　/　印章</span><i></i><b>${total} / 180</b></div>
    <h2>窗边练习簿</h2><p class="springPitch">${letters[mail.length]?'再收集 '+(letters[mail.length][0]-total)+' 枚不同的印章，就有汐音的新便条。':'十八张便条都在这里了。'}</p>
    <div class="termTabs">${tab()}</div>
    <div class="bookLevels">${btns.join('')}</div>
    <div class="pager"><button id="prevPage" ${c.page===0?'disabled':''}>上一页</button><span>${c.page+1} / 6</span><button id="nextPage" ${c.page===5?'disabled':''}>下一页</button></div>
    <small>爱心章记下汐音的提示。通关后再挑战，可以刷新步数。</small>
    <div class="actions">${btn('back','回目录','id="backTerm"')}${btn('star',c.board?'回棋桌':'对弈','id="chess"')}${btn('mail','读便条　'+mail.length+'/18','id="openMail"','primary')}</div></article>`;
   const page=n=>{c.page=n;G.save();club()};
   $('#prevPage').onclick=()=>page(c.page-1);$('#nextPage').onclick=()=>page(c.page+1);$('#backTerm').onclick=back;
   all('[data-club]').forEach(b=>b.onclick=()=>{c.type=b.dataset.club;page(0)});
   all('[data-level]').forEach(b=>b.onclick=()=>{
     const type=c.type,level=+b.dataset.level;
     c.open={type,level,task:S.newTask(types[type][0],G.s,level)};G.save();club();
   });
   function post(){
     show(`<small>课后时光　·　已收到 ${mail.length} 张</small><h2>夹在书里的便条</h2>
     <div class="episodes">${mail.map(([k,name],i)=>`<button data-letter="${i}"><b>${i+1}</b><span>${name}</span><small>第 ${k} 枚</small>${icon('mail')}</button>`).join('')||'<p>在练习簿里完成任意一题，就能收到第一张便条。</p>'}</div>
     <div class="actions">${btn('back','合上','id="closeMail"')}</div>`);
     all('[data-letter]').forEach(b=>b.onclick=()=>letter(+b.dataset.letter));$('#closeMail').onclick=G.hide;
   }
   function letter(i){
     const [k,title,body]=letters[i];
     show(`<small>课后时光　/　第 ${k} 枚印章</small><h2>${title}</h2><article class="notePaper">${G.esc(body.replace('{name}',()=>G.s.name))}<footer>汐音</footer></article>
     <div class="actions">${btn('mail','所有便条','id="allMail"')}${btn('back','夹回书里','id="closeMail"','primary')}</div>`);
     $('#closeMail').onclick=G.hide;$('#allMail').onclick=()=>$('#openMail').click();
   }
   $('#chess').onclick=()=>S.startBoard(c);
   $('#openMail').onclick=post;
 }
 Object.assign(S,{clubValid,club});
})(JA);
