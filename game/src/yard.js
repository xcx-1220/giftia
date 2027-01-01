'use strict';
((G)=>{
  // The main story's clock stays still. Every resource and drawing fits inside the normal save.
  const crops=[
    ['小萝卜',2,0,'#f57878'],['薄荷',2,1,'#8ecf84'],['樱桃番茄',4,2,'#f66c43'],['草莓',5,3,'#ee515e'],
    ['小雏菊',3,1,'#fff9de'],['金盏菊',4,2,'#ffac38'],['向日葵',6,3,'#ffda48'],['三色堇',3,1,'#c2a7ed']
  ];
  const recipes=[
    [0,2,'小兔便当','你在白饭上拼出一只兔子。汐音吃掉两只耳朵，把饭盒转给你看。“现在是一只海豹。”','她今天把海豹变成了兔子。你一掀饭盒，两只耳朵就歪了。'],
    [1,3,'草莓冰饮','汐音用勺背把草莓压得扁扁的。第一口吸得太急，两个人捧着脑袋，同时发誓再也不吃这么冰的东西。','“只剩一块冰了。”她往你杯里拨，自己往杯壁一靠，偷一点凉。'],
    [4,5,'日落花框','你们把花一朵一朵贴在旧相框边。汐音举起它，挪来挪去，最后框进镜头的是你举胶水的那只手。','她把空花框对准西边的云。今天的照片底片，过十分钟就没有了。'],
    [6,7,'口袋花束','她用废车票折一只兜，别在你胸口。向日葵实在太重，行了个大礼，最后由三色堇独自出席。','她找来一根别针。今天，口袋里的太阳终于不用低头了。'],
    [1,4,'窗边香囊','你们把晾干的花叶装进布袋。汐音试着枕了一下，对自己的枕头提出了下岗警告。','“我昨晚梦见自己变成了一杯茶。有人一直拿小勺碰我的杯沿。”是闹钟。'],
    [0,3,'粉红印章','汐音在萝卜截面刻一扇窗，蘸草莓汁，给你的便签盖上小小的江安。你把两扇窗盖得紧紧相邻。','你们的窗户越盖越多。她把最后一格留给楼下推小车的人。'],
    [2,1,'晚风凉面','一人切番茄，一人撕薄荷。面拌好了才发现，坐在台阶上正好能看见长桥的灯一盏盏亮起来。','她塞给你一个小袋子。上回忘了带的花生碎，这次带了双份。'],
    [5,7,'双色信纸','你们隔着描图纸轻敲花瓣。汐音揭开纸，对着一片晕开的紫色看了很久。“这是我最想住进去的黄昏。”','昨天那张纸被写到最后一行，背面的紫云里还躲着一封一字长的回信。好。']
  ];
  const guests=[
    ['小满','我要画一颗太阳。找一个比太阳小一点的模特。','她给模特也画了一张肖像，酬劳是整盒彩笔里最长的那支。'],
    ['郭叔','今天孙女来。想让她闻闻新鲜的是什么味道。','小姑娘闻了一鼻子，宣布这和爷爷的口袋是同一种香。'],
    ['邱婆婆','窗前那张桌子空得很，想摆个小碟子。','你们去送碟子，回来的时候碟子里多了两块桃片。'],
    ['阿芮','缺一张近景，借我拍一下细细的纹路。','她趴在地上按快门，汐音拿帽子挡光，你负责扶住两个人。'],
    ['林桐','想试一试，把江安的颜色留在布上。','她从布袋里摸出两条试染的小布条，替你们系住帽子的带子。'],
    ['周师傅','修完窗台差点东西，能找样好看的让我验收吗？','他把你们送去的那一小份放在窗台正中，满意地点头。']
  ];
  const target=d=>Math.floor(Math.min(d,83)/7)-(d>=77&&d<83?1:0);
  const week=w=>Math.min(11,Math.floor(w.day/7));
  const list=n=>Array(n).fill(0);
  const report=()=>({sow:0,cut:0,made:0,kept:0,given:0,visits:0,rain:0,help:0});
  const fresh=(rel=2)=>({rel,inside:true,day:0,line:0,reply:false,picks:[],coin:10,left:6,seed:0,
    stock:list(8),beds:Array(12).fill(null),help:-1,gift:-1,order:false,done:false,work:null,grid:'',reports:[report()]});
  const wet=d=>[2,6,10,11,16].includes(d%19);
  const need=d=>(d*5+Math.floor(d/8)+1)%8;
  const ready=p=>p&&p.age===crops[p.k][1];
  const water=(p,d)=>wet(d)||p.wet;
  const pending=w=>w.day<84&&w.picks.length===target(w.day);
  const inField=w=>w.day<84&&!pending(w)&&!w.reply;
  const latest=w=>w.reports.at(-1);
  const tally=(w,key)=>w.reports.reduce((a,r)=>a+r[key],0);
  function ending(w){
    const last=w.picks[11],totals=[0,0,0];
    for(const pick of w.picks.slice(0,11))totals[pick]++;
    return Math.max(...totals)-totals[last]>=4?3:last;
  }
  function valid(w){
    if(w===undefined)return true;
    const num=(v,max,min=0)=>Number.isInteger(v)&&v>=min&&v<=max;
    const vec=(a,n,check)=>Array.isArray(a)&&a.length===n&&a.every(check);
    if(!w||!num(w.rel,2)||!num(w.day,84)||!num(w.seed,7)||!num(w.line,10)||!num(w.coin,9000)||!num(w.left,12)||
      !num(w.help,2,-1)||!num(w.gift,7,-1)||!['inside','order','done','reply'].every(k=>typeof w[k]==='boolean')||
      !vec(w.beds,12,p=>p===null||p&&num(p.k,7)&&num(p.age,crops[p.k][1])&&typeof p.wet==='boolean')||
      !vec(w.stock,8,v=>num(v,3000))||!Array.isArray(w.picks)||!w.picks.every(v=>num(v,2))||
      !vec(w.reports,week(w)+1,r=>r&&['sow','cut','made','given','kept'].every(k=>num(r[k],255))&&num(r.visits,7)&&num(r.rain,7)&&num(r.help,7))||
      (w.gift>=0?typeof w.gave!=='boolean':w.gave!==undefined)||w.work!==null&&!validWork(w)||
      typeof w.grid!=='string'||w.grid&&(!/^[012]+$/.test(w.grid)||w.grid.length!==size(w.day)**2))return false;
    const open=w.day%7===0&&w.day<77||w.day===83;
    return (w.picks.length===target(w.day)+1&&(!w.reply||open)||pending(w)&&open&&!w.reply)&&(!w.grid||inField(w)&&!w.done);
  }
  function choose(w,id){
    if(!pending(w)||![0,1,2].includes(id))return false;
    w.picks.push(id);w.line=0;w.reply=true;
    if(id===0)w.coin+=5;
    if(id===1)w.stock[need(w.day)]++;
    if(id===2)w.left+=2;
    return true;
  }
  function collect(w,i){
    const k=w.beds[i].k;
    const pair=[i-4,i+4,i%4?i-1:-1,i%4<3?i+1:-1].some(j=>{
      const p=w.beds[j];return p&&p.age>0&&(k<4)!==(p.k<4);
    });
    const n=1+Number(pair);
    w.stock[k]+=n;latest(w).cut|=1<<k;w.coin+=1;w.beds[i]=null;
    return crops[k][0]+' × '+n+(pair?' · 邻种加成':'');
  }
  function tend(w,i){
    if(!inField(w)||!Number.isInteger(i)||i<0||i>11)return '';
    const p=w.beds[i],k=w.seed;
    if(!w.left)return '今天先歇歇吧。还可以请汐音帮忙、做手工或解雨图。';
    if(!p){
      if(crops[k][2]>w.coin)return '种券不够。小萝卜免费，也可以请汐音去换种券。';
      w.coin-=crops[k][2];w.beds[i]={k,age:0,wet:true};latest(w).sow|=1<<k;w.left--;
      return '种下'+crops[k][0]+'，浇透了第一遍水。';
    }
    if(ready(p)){w.left--;return '收好'+collect(w,i)+' · 种券 +1'}
    if(water(p,w.day))return '土已经湿了。再过 '+(crops[p.k][1]-p.age)+' 个有水的夜晚就能收。';
    p.wet=true;w.left--;return '浇好了。'+crops[p.k][0]+'的叶子上落了两颗水珠。';
  }
  function help(w,t){
    if(!inField(w)||w.help!==-1||![0,1,2].includes(t))return '';
    const dry=w.beds.filter(p=>p&&!ready(p)&&!water(p,w.day));
    const take=w.beds.map((p,i)=>ready(p)?i:-1).filter(i=>i>=0);
    if(t===0&&!dry.length||t===1&&!take.length)return '';
    w.help=t;latest(w).help|=1<<t;
    if(t===0){dry.forEach(p=>p.wet=true);return '汐音替你浇好了 '+dry.length+' 格。“你看最后这点水，够在地上写一个字。”'}
    if(t===1)return '“兜好衣服，接着！” 汐音摘了'+take.map(i=>collect(w,i)).join('、');
    w.coin+=4;return '“郭叔要我顺便带句话，帽子要记得洗。” 汐音换回四张种券，分两张压在你手心。';
  }
  function validWork(w){
    const {id,tiles}=w.work||{};
    return inField(w)&&w.gift===-1&&Number.isInteger(id)&&id>=0&&id<8&&recipes[id].slice(0,2).every(k=>w.stock[k]>0)&&Array.isArray(tiles)&&[9,16].includes(tiles.length)&&
      tiles.every(t=>Number.isInteger(t)&&t>=0&&t<tiles.length)&&new Set(tiles).size===tiles.length;
  }
  function startWork(w,id){
    if(!inField(w)||w.gift!==-1||w.work||!Number.isInteger(id)||!recipes[id])return false;
    const [a,b]=recipes[id];if(!w.stock[a]||!w.stock[b])return false;
    const repeat=w.reports.some(r=>r.made&(1<<id)),tiles=list(repeat?16:9).map((_,i)=>i);
    let seed=729+w.day*11+id;
    for(let n=tiles.length-1;n>0;n--){
      seed=seed*16807%2147483647;
      const j=seed%n;
      [tiles[j],tiles[n]]=[tiles[n],tiles[j]];
    }
    w.work={id,tiles};return true;
  }
  function finished(w){return w.work&&w.work.tiles.every((v,i)=>v===i)}
  function swap(w,a,b){
    if(!w.work||finished(w))return false;
    const t=w.work.tiles;
    if(![a,b].every(i=>Number.isInteger(i)&&i>=0&&i<t.length))return false;
    [t[a],t[b]]=[t[b],t[a]];return true;
  }
  function helpWork(w){
    if(!w.work||finished(w))return false;
    const t=w.work.tiles,i=t.findIndex((v,i)=>v!==i);
    return swap(w,i,t.indexOf(i));
  }
  function make(w,id,give=false){
    if(!inField(w)||w.gift!==-1||!finished(w)||w.work.id!==id)return false;
    const [a,b]=recipes[id];if(!w.stock[a]||!w.stock[b])return false;
    w.stock[a]--;w.stock[b]--;w.gift=id;latest(w).made|=1<<id;w.left+=2;
    latest(w)[give?'given':'kept']|=1<<id;w.work=null;w.gave=give;return true;
  }
  function deliver(w){
    if(!inField(w)||w.order||!w.stock[need(w.day)])return false;
    const k=need(w.day);
    if(w.work&&recipes[w.work.id].slice(0,2).includes(k)&&w.stock[k]===1)return false;
    w.stock[k]--;w.coin+=5;w.order=true;latest(w).visits++;return true;
  }
  function night(w){
    if(!inField(w))return false;
    for(const p of w.beds)if(p){
      if(!ready(p)&&water(p,w.day))p.age++;
      p.wet=false;
    }
    w.day++;w.coin++;w.help=-1;w.gift=-1;delete w.gave;w.work=null;w.done=w.order=false;w.left=6;w.grid='';w.line=0;
    if(w.day<84&&!(w.day%7))w.reports.push(report());
    return true;
  }
  // A paper rain map is a nonogram. Accept only puzzles solvable by row/column logic alone.
  const size=d=>d<14?5:d<42?6:7;
  const runs=line=>line.split(/0+/).filter(Boolean).map(v=>v.length).join(' ')||'0';
  const patterns={},maps=[];
  function rainMap(day){
    if(maps[day])return maps[day];
    const n=size(day),range=list(n).map((_,i)=>i);
    if(!patterns[n]){
      const rows=patterns[n]={};
      for(let i=0;i<2**n;i++){
        const s=i.toString(2).padStart(n,'0');(rows[runs(s)]??=[]).push(s);
      }
    }
    const lines=range.map(i=>range.map(j=>i*n+j)).concat(range.map(i=>range.map(j=>j*n+i)));
    let seed=771+day*17431;
    for(let attempt=0;attempt<500;attempt++){
      const answer=list(n*n).map(()=>((seed=seed*16807%2147483647)%10<6?'1':'0')).join('');
      const clues=lines.map(a=>runs(a.map(i=>answer[i]).join('')));
      if(clues.includes('0'))continue;
      const known=Array(n*n).fill(''),steps=[];
      let last=-1;
      while(last!==steps.length){
        last=steps.length;
        lines.forEach((indices,j)=>{
          const options=patterns[n][clues[j]].filter(s=>indices.every((k,i)=>!known[k]||s[i]===known[k]));
          indices.forEach((k,i)=>{
            if(!known[k]&&options.every(s=>s[i]===options[0][i])){known[k]=options[0][i];steps.push([k,j])}
          });
        });
      }
      if(steps.length===n*n)return maps[day]={answer,n,lines,clues,steps};
    }
    throw Error('No rain map for '+day);
  }
  function mark(w,k,hint=false){
    if(!inField(w)||w.done)return;
    const {answer}=rainMap(w.day);
    if(!Number.isInteger(k)||k<0||k>=answer.length)return;
    const board=(w.grid||'0'.repeat(answer.length)).split('');
    board[k]=hint?(answer[k]==='1'?'1':'2'):String((+board[k]+1)%3);
    w.grid=board.join('');
    if(w.grid.replaceAll('2','0')===answer){
      w.grid='';w.done=true;latest(w).rain++;w.coin+=3;w.left+=2;
    }
  }
  G.yard={crops,recipes,guests,fresh,week,target,wet,need,ready,water,pending,inField,tally,ending,valid,choose,tend,help,startWork,finished,swap,helpWork,make,deliver,night,rainMap,runs,mark};
})(JA);
