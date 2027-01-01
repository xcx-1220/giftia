'use strict';
// A pair of offline board games. Moves are the only representation of an unfinished board in a save.
((G)=>{
 const {$,all,scene,btn,spring:S,ask}=G;
 const names={five:'五子棋',flip:'黑白棋'};
 const size=kind=>kind==='five'?11:8;
 const range=n=>Array.from({length:n},(_,i)=>i);
 const small=v=>Number.isInteger(v)&&v>=0&&v<=99999;
 const dirs=[[1,0],[0,1],[1,1],[1,-1]];
 const inside=(n,x,y)=>x>=0&&x<n&&y>=0&&y<n;
 const position=(kind)=>{
   const n=size(kind),a=Array(n*n).fill(0);
   if(kind==='flip'){a[27]=a[36]=2;a[28]=a[35]=1}
   return {kind,n,a,turn:1,win:0,last:-1,line:[]};
 };
 function ray(b,i,u,dx,dy){
   const {n,a}=b,points=[];
   let x=i%n+dx,y=Math.floor(i/n)+dy;
   while(inside(n,x,y)&&a[y*n+x]===u){points.push(y*n+x);x+=dx;y+=dy}
   return {points,after:inside(n,x,y)?a[y*n+x]:-1};
 }
 function reverse(b,i,u=b.turn){
   if(b.a[i])return [];
   const p=[];
   for(const [dx,dy] of dirs)for(const sign of [1,-1]){
     const {points,after}=ray(b,i,3-u,sign*dx,sign*dy);
     if(after===u)p.push(...points);
   }
   return p;
 }
 const legal=(b,i,u=b.turn)=>b.a[i]===0&&(b.kind==='five'||reverse(b,i,u).length>0);
 const list=(b,u=b.turn)=>range(b.a.length).filter(i=>legal(b,i,u));
 const scores=b=>[1,2].map(v=>b.a.filter(c=>c===v).length);
 function play(b,i){
   if(b.win||!Number.isInteger(i)||!legal(b,i))return false;
   const u=b.turn;
   if(b.kind==='flip')for(const k of reverse(b,i))b.a[k]=u;
   b.a[i]=u;b.last=i;b.turn=3-u;
   if(b.kind==='five'){
     for(const [dx,dy] of dirs){
       const line=[i,...ray(b,i,u,dx,dy).points,...ray(b,i,u,-dx,-dy).points];
       if(line.length>=5){b.win=u;b.line=line;break}
     }
     if(!b.win&&!b.a.includes(0))b.win=3;
   }else if(!list(b).length){
     b.turn=u;
     if(!list(b).length){const [x,y]=scores(b);b.win=x===y?3:x>y?1:2}
   }
   return true;
 }
 function rank(b,i,u){
   let total=0;
   for(const [dx,dy] of dirs){
     const a=ray(b,i,u,dx,dy),c=ray(b,i,u,-dx,-dy);
     const open=+(a.after===0)+ +(c.after===0),n=a.points.length+c.points.length;
     if(n>=4)return 100000;
     if(open)total+=(open===2?[1,12,220,6500]:[0,3,24,520])[n];
   }
   return total;
 }
 const edge=i=>[130,-38,16,6,6,16,-38,130,-38,-62,-6,-5,-5,-6,-62,-38,16,-6,7,2,2,7,-6,16,6,-5,2,1,1,2,-5,6][Math.min(i,63-i)];
 function think(b,hard,seed){
   let best=-Infinity,index=-1;
   for(const i of list(b)){
     seed=(Math.imul(seed,1664525)+1013904223)>>>0;
     const luck=seed/4294967296;
     let score;
     if(b.kind==='five'){
       const own=rank(b,i,b.turn),risk=rank(b,i,3-b.turn);
       const distance=Math.hypot(i%11-5,Math.floor(i/11)-5);
       score=own+risk*(hard?.92:.42)-distance+luck*(hard?3:80);
     }else{
       const gain=reverse(b,i).length;
       score=gain*3+luck*(hard?2:15);
       if(hard){
         const after={...b,a:b.a.slice()};play(after,i);
         const to=after.turn===b.turn?[]:list(after);
         score+=edge(i)-3*to.length-70*Number(to.some(k=>edge(k)>100));
         if(after.win)score+=after.win===b.turn?5000:after.win===3?0:-5000;
       }
     }
     if(score>best){best=score;index=i}
   }
   return index;
 }
 function replay(game){
   const b=position(game.kind);
   for(const i of game.moves)if(!play(b,i))return null;
   return b;
 }
 function boardValid(g,active){
   const t=g.board;
   if(g.results!=null&&(!Array.isArray(g.results)||g.results.length!==6||!g.results.every(small)))return false;
   if(g.atTable!==undefined&&typeof g.atTable!=='boolean'||g.atTable&&(!active||g.open))return false;
   if(t==null)return !g.atTable;
   if(!['flip','five'].includes(t.kind)||![1,2].includes(t.me)||typeof t.hard!=='boolean'||!small(t.seed)||!Array.isArray(t.moves)||t.moves.length>121)return false;
   const b=replay(t);
   return !!b;
 }
 const lines=[
  ['借两颗子','我小时候以为黑子和白子不能住在一起。下完棋，分得特别仔细。有天晚上听见盒子响，爬起来一看，奶奶在替我挑。她说，还是让它们白天吵，晚上好好挤在一块儿吧。'],
  ['窗台的规矩','这间屋子有条老规矩，赢的人要负责去洗杯子。我问过最早来这里的人。她说，因为输的人趴在桌子上不肯起来，只好赢的去洗。'],
  ['两个人的空座','有一阵子我总自己下。走一手，跑到桌子那边，替另一个人想。后来有一次我绕过去，有人在我椅子上睡着了。我站在桌边想了半天，才想起来，我可以坐到旁边去。'],
  ['藏在袋子里的那颗','我一直少一颗黑子。买了一盒新的，又少一颗。上学期洗衣服，从两件不同的外套里各摸出来一颗。原来每次走到楼下，想起最后一手，我都把它攥到口袋里去了。'],
  ['落子以前','你有没有发现，我们俩想事情的时候，总会把头歪向同一边？刚才我试着往另一边偏了偏。然后，你也跟着换了。别动，让我再试一次。'],
  ['等到下一局','今天收棋的时候，你能不能留一颗在最中间？以前离开教室，我总觉得桌上收拾得太干净，好像没有人在这里坐过。留一颗的话，明天推开门，就知道这里有人在等下一局。']
 ];
 const results=g=>g.results??[0,0,0,0,0,0];
 function memories(g,focus){
   const count=results(g).reduce((a,b)=>a+b,0);
   const text=lines.slice(0,count).map(([t,v],i)=>`<details ${i===focus?'open':''}><summary>${t}</summary><article class="notePaper">${v}</article></details>`).join('');
   G.show(`<small>课后时光 · 棋盒</small><h2>收棋以后的话</h2><div class="ends">${text||'<p>下完一盘，听她说一件和棋子有关的事。</p>'}</div>`);
 }
 function setup(g){
   G.show(`<small>课后时光　/　${g.board?'另开一局会替换当前棋盘。':'先选棋和座位。'}</small><h2>坐到我对面来</h2>${G.online?.quote('club')||''}
     <form class="options" id="matchForm">
      <label>棋盘<select id="styleMatch"><option value="five">五子棋 · 11 路</option><option value="flip">黑白棋 · 8 路</option></select></label>
      <label>先手<select id="sideMatch"><option value="1">我先下</option><option value="2">汐音先下</option></select></label>
      <label>棋力<select id="powerMatch"><option value="0">随便下下</option><option value="1">认真一点</option></select></label>
      <div class="actions">${btn('book','棋盒往事','type="button" id="memories"')}${btn('play','开局','type="submit"','primary')}</div>
     </form><small>五子棋和黑白棋各自记分，输赢都不影响剧情。</small>`);
   if(!g.board&&G.online?.prefs.chess!=null){
     $('#styleMatch').value=G.online.prefs.chess?'flip':'five';
     $('#styleMatch').title='选了我们聊过的棋，可以换';
   }
   if(g.board){$('#styleMatch').value=g.board.kind;$('#sideMatch').value=g.board.me;$('#powerMatch').value=Number(g.board.hard)}
   $('#memories').onclick=()=>memories(g);
   $('#matchForm').onsubmit=e=>{
     e.preventDefault();
     const fresh={kind:$('#styleMatch').value,me:+$('#sideMatch').value,hard:!!+$('#powerMatch').value,moves:[],seed:Math.floor(Math.random()*99999)};
     const run=()=>{g.board=fresh;g.atTable=true;G.save();game(g)};
     if(g.board&&!replay(g.board).win&&g.board.moves.length)ask('结束当前未下完的棋，重新开局吗？','重新开局',run);else run();
   };
 }
 const startBoard=g=>{
   if(g.board){g.atTable=true;G.save();game(g)}else setup(g);
 };
 function game(g){
   const t=g.board;
   let b=replay(t),elapsed=0,hint=-1;
   const index=t.kind==='five'?0:3,rev=t.kind==='flip';
   const back=()=>{g.atTable=false;G.go('club')};
   G.start('club','quiet',null);G.unlock('quiet');G.back=back;
   scene.innerHTML=`<section class="term paper boardgame"><div class="volume"><span>${names[t.kind]}　/　你执${t.me===1?'黑':'白'} · ${t.hard?'认真':'随意'}</span><i></i><b id="stones"></b></div>
    <p id="matchSay" aria-live="polite"></p><section id="board" class="${t.kind}" style="--side:${b.n}"></section>
    <small>${rev?'落子夹住对方的棋就能翻面。圆点处可下，无处下时自动让一手。最后棋多的一方赢。':'横、竖或斜线，先连成五颗就赢。红点是上一手。双方都可以下长连。'}</small>
    <div class="actions">${btn('undo','悔棋','id="undoMatch"','bare')}${btn('help','提示','id="markMatch"')}${btn('back','回课后','id="leaveMatch"','bare')}${btn('play','新局','id="newMatch"','primary')}</div>
    <button id="boxMatch"></button></section>`;
   $('#leaveMatch').onclick=back;$('#newMatch').onclick=()=>setup(g);$('#boxMatch').onclick=()=>memories(g);
   function draw(remark=''){
     const turn=b.turn===t.me,won=b.win===t.me,[black,white]=scores(b);
     $('#stones').textContent=rev?'黑 '+black+'  白 '+white:'第 '+(t.moves.length+Number(!b.win))+' 手';
     const talk=turn?(t.moves.length?'该你了，慢慢想。':'第一步你想下在哪儿？'):'等一下，让我再看一眼。';
     $('#matchSay').textContent='汐音　'+(b.win?b.win===3?'平局。那我们一人洗一个杯子。':won?'你赢了。刚才那一步再教我一下吧。':'这盘我赢了。下次换你先挑座位。':remark||talk);
     const [win,drawn,lost]=results(g).slice(index,index+3);
     $('#boxMatch').textContent='棋盒往事　·　'+win+' 胜　'+drawn+' 平　'+lost+' 负';
     $('#undoMatch').disabled=!!b.win||t.moves.length<=(t.me===1?0:1);
     $('#markMatch').disabled=!!b.win||!turn;
     $('#board').innerHTML=b.a.map((v,i)=>{
       const can=!b.win&&turn&&legal(b,i);
       const label=`${Math.floor(i/b.n)+1} 行 ${i%b.n+1} 列 ${v?['','黑','白'][v]:can?'可下':''}`;
       return `<button data-stone="${i}" aria-label="${label}" class="${b.line.includes(i)?'chain':''} ${i===hint?'clue':''}" ${can?'':'disabled'}>${v?`<i class="stone${v} ${i===b.last?'recent':''}"></i>`:rev&&can?'<em></em>':''}</button>`;
     }).join('');
     all('[data-stone]:enabled').forEach(k=>k.onclick=()=>move(+k.dataset.stone));
   }
   function move(i){
     const prev=b.turn;
     if(!play(b,i))return;
     hint=-1;t.moves.push(i);elapsed=0;
     if(b.win){
       const record=g.results=results(g),k=index+(b.win===t.me?0:b.win===3?1:2);
       record[k]=Math.min(record[k]+1,99999);
       const games=record.reduce((a,b)=>a+b,0);
       if(games<=lines.length)memories(g,games-1);
     }
     G.fx('tap');G.save();
     draw(b.turn===prev?(prev===t.me?'我没地方下。你再走一步吧。':'这回你没地方下，我再走一步。'):'');
   }
   $('#undoMatch').onclick=()=>{
     if(b.win)return;
     do{t.moves.pop();b=replay(t)}while(t.moves.length&&b.turn!==t.me);
     hint=-1;elapsed=0;G.save();draw('好，重新想一遍。');
   };
   $('#markMatch').onclick=()=>{hint=think(b,true,t.seed);draw('试试我圈出来的这里？')};
   G.loop(dt=>{
     if(!b.win&&b.turn!==t.me&&(elapsed+=dt)>.48)move(think(b,t.hard,t.seed+t.moves.length*173));
   });
   draw();
 }
 Object.assign(S,{boardValid,startBoard,board:{position,play,think,list,replay,scores}});
})(JA);
