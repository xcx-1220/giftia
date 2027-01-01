'use strict';
((G)=>{
  const {$,all,btn,disc,item,icon,scene,on,loop,sites,clamp}=G;
  // The path network follows the two actual decks, plazas and paths in the illustration.
  const nodes={
    tea:[248,653],a:[322,611],b:[361,543],c:[341,499],meal:[359,441],d:[226,455],e:[171,417],f:[163,362],
    g:[203,315],h:[222,250],i:[196,200],boat:[286,132],j:[372,109],k:[478,143],l:[660,157],m:[724,141],
    lake:[786,204],n:[767,86],o:[477,366],p:[509,407],q:[531,465],r:[504,510],
    bridge:[857,477],s:[1219,437],t:[1277,446],book:[1199,353],u:[1359,342],v:[1484,302],
    w:[1410,216],x:[1363,154],y:[1450,373],z:[1501,453],aa:[1510,566],ab:[1491,743],
    loom:[1368,722],ac:[1300,764],ad:[1353,803],ae:[1325,857],af:[1170,870],ag:[944,891],
    ah:[829,811],ai:[724,781],aj:[615,692],play:[505,655],ak:[394,659],al:[314,685],
    am:[277,739],an:[339,833],ao:[364,895],ap:[256,794],aq:[104,708],ar:[145,520],
    as:[472,543],at:[860,508],au:[1223,465],av:[1215,705],aw:[1245,579],ax:[1334,451],
    ay:[1140,370],az:[1025,333],ba:[997,250],bb:[970,326],bc:[460,419],bd:[481,474],
    be:[517,292],bf:[453,225],bg:[324,220]
  };
  const routes=[
    'tea a b c meal d e f g h i boat j k l m lake','m n','meal bc p q r bridge s t book u v w x',
    'v y z aa ab loom ac ad ae af ag ah ai aj play ak al a','al am an ao','am ap aq tea','d ar',
    'r as b','as at au t','t ax y','t aw av ac','book ay az bb ba','bridge at','s au','q bd as',
    'p o be bf bg h','c d','tea al','play b','an ap','ab ad','ax u'
  ];
  const links={},dist=(a,b)=>Math.hypot(a[0]-b[0],a[1]-b[1]);
  for(const key in nodes)links[key]={};
  for(const path of routes){
    const ids=path.split(' ');
    for(let i=1;i<ids.length;i++){
      const a=ids[i-1],b=ids[i];links[a][b]=links[b][a]=dist(nodes[a],nodes[b]);
    }
  }
  function route(from,to){
    const open=new Set(Object.keys(nodes)),cost={[from]:0},prev={};
    while(open.size){
      const a=[...open].sort((a,b)=>(cost[a]??Infinity)-(cost[b]??Infinity))[0];
      if(a===to)break;open.delete(a);
      for(const [b,d] of Object.entries(links[a])){
        if(cost[a]+d<(cost[b]??Infinity)){cost[b]=cost[a]+d;prev[b]=a}
      }
    }
    const path=[to];
    while(path[0]!==from&&prev[path[0]])path.unshift(prev[path[0]]);
    return path;
  }
  G.onPath=key=>typeof key==='string'&&Object.hasOwn(nodes,key);
  const mark={bridge:[857,367],lake:[915,175],meal:[359,323],tea:[206,538],book:[1199,235],play:[644,721],boat:[375,196],loom:[1412,600]};
  const location=([x,y])=>`left:${x/16.72}%;top:${y/9.41}%`;
  const spots=['q','h','ah','ay','ag','u','b','ac','ai','e','at','k','d','p','s','as','al','l'];
  function figures(){
    return [false,true].map((is,i)=>`<svg class="walker f${i}" viewBox="0 0 50 64" aria-hidden="true">
      <ellipse cx="25" cy="58" rx="17" ry="4.3" fill="#36232354"/>
      <g stroke="#4d3631" stroke-width="1.45" stroke-linejoin="round" stroke-linecap="round">
        ${is?'<path d="M10 15Q1 45 15 48H40Q44 35 40 13" fill="#c4ac9e"/>':''}
        <g fill="#533e34"><path class="foot a" d="M17 43h6v13q-4 4-8 0Z"/><path class="foot b" d="M27 43h6l2 13q-4 4-8 0Z"/></g>
        <g class="body"><path fill="${is?'#176968':'#394859'}" d="M17 32h16l6 17Q26 53 12 49Z"/>
        <path fill="${is?'#fff0ce':'#c87944'}" d="M17 30q-9 7-8 15 5 3 7-1v3h18v-4q4 6 7 1 0-11-8-14Z"/>
        <path d="M17 31 33 46" stroke="#644233" stroke-width="3"/>
        <rect x="29" y="40" width="9" height="9" rx="2" fill="#ae7544"/>
        <path d="M8 20C7-3 43-2 42 20Q43 36 25 35T8 20" fill="#ffdebd"/>
        <path fill="${is?'#f1e1d4':'#483e3c'}" d="M9 28Q-1 11 15 6Q29-3 38 8Q47 16 41 28L34 16Q33 22 35 23Q26 22 24 13L17 22 17 16Z"/>
        <path d="M18 24v2m14-2v2" stroke-width="3"/><path d="M23 30q2 1.5 4 0" fill="none"/>
        <path d="M13 28h3m17 0h3" stroke="#eb9581" stroke-width="2.2"/>
        ${is?'<path fill="#eddbcb" d="M37 28q10 4 4 9 4 5-2 8l-1 4q-7-6-3-11-5-5 2-10Z"/><path d="M35 45l-5-3 1 7 5-3 5 3v-7Z" fill="#16847b"/><path d="M37 17l-5-6 5-2 1 6 3-4 2 4Z" fill="#ffcc50"/>':'<path fill="#477275" d="M10 31q14 6 29 0l-3 6q-11 3-24-1Z"/>'}
        </g>
      </g></svg>`).join('');
  }
  G.walk=()=>{
    const s=G.s,d=G.days[s.day],sug=s.free?null:d[2],locked=id=>!s.free&&G.count(s,id)>=3;
    G.start('walk','map',s.day===6&&!s.free?'rain':'wind');
    const pickups=[0,1,2].map(i=>spots[((s.day+s.extra)*5+i*7)%spots.length]);
    const note=s.free?'今天没有约定，随处逛逛。':locked(sug)?'这一处已经画满三页了。今天去哪儿，由你来挑。':d[4];
    scene.innerHTML=`<div id="world"><img alt="" draggable="false" src="art/map.png"><svg class="road" viewBox="0 0 1672 941"><polyline id="trace"/></svg>
      ${Object.keys(sites).map(id=>`<button style="${location(mark[id])}" class="site ${id===sug&&!locked(id)?'invited':''}" data-id="${id}" aria-label="${sites[id][0]} · ${sites[id][1]}">
        ${item(sites[id][3])}<span>${sites[id][0]}</span>${id===sug&&!locked(id)?icon('mail'):''}</button>`).join('')}
      ${pickups.map(id=>s.picked.includes(id)?'':`<button class="spark" data-spot="${id}" aria-label="捡一片银杏" style="${location(nodes[id])}">${icon('star')}</button>`).join('')}
      <div id="pair">${figures()}</div></div>
      <div id="mapfoot">
       <button id="invite" class="invite">${item(8)}<span><small>${s.free?'信后的日子':`汐音的便笺　·　第 ${s.day} / 12 页`}</small>${G.esc(note)}</span></button>
       <div class="tools">${btn('camera','相机','id="camera"')}${btn('music','琴房','id="studio"')}${btn('plant','窗台','id="garden"')}${btn('map','地点','id="spots"')}</div>
      </div><div class="rituals"><button id="pickup" title="找下一片银杏" aria-label="找下一片银杏">${item(0)}<span>${s.leaves}</span></button>
        <button id="study">${icon('pen')}一起自习</button>
        ${!s.basket&&s.day>=4&&s.day!==6?`<button id="packed">${icon('bag')}野餐邀约</button>`:''}</div>
      <div id="arrival"></div>`;
    const world=$('#world'),pair=$('#pair'),trace=$('#trace'),panel=$('#arrival');
    let at=nodes[s.at]?s.at:'bridge',x=nodes[at][0],y=nodes[at][1],path=[],goal='',dir=1,manual=false;
    const first=s.day===1&&!s.walked&&!s.free;
    const themes={
      book:['book','要不要一起去图书馆翻两页？'],tea:['tea','今天留一杯淡茶给你。'],
      bridge:['bridge','走一段长桥，看看银杏吧。'],meal:['meal','今天的午饭一起点？'],boat:['boat','去白石桥，试一只小船。'],
      loom:['loom','去一教绣一枚书签吧。'],play:['play','去二号运动场打两球？'],photo:['lake','湖面很亮，带上相机吧。'],music:['studio','钢琴的座位还空着一个。'],garden:['garden','要一起看看窗台上的花吗？']
    };
    const hints=()=>G.online?.topics.map(k=>themes[k]).filter(h=>h&&(!sites[h[0]]||!locked(h[0])))||[];
    const today=()=>{
      const place=G.online?.pin?.place;
      if(place&&(sites[place]||['garden','studio'].includes(place)))return [place,'有张便条在'+G.online.locations[place]+'等你。'];
      const options=hints();
      return options[(s.day+s.extra-1)%options.length];
    };
    G.redrawDeskHints=()=>{
      $('.fromDesk')?.remove();
      if(!today())return;
      const el=document.createElement('button');el.className='fromDesk';
      el.innerHTML=icon('heart')+'从聊天带来　'+today()[1];$('#mapfoot').append(el);
      el.onclick=()=>{
        if(!today())return G.render();
        const [id]=today();
        if(id==='studio')G.studio();else if(id==='garden')G.garden();else goTo(id);
      };
    };
    G.redrawDeskHints();G.dispose(()=>{G.redrawDeskHints=null});
    const near=point=>Object.keys(nodes).sort((a,b)=>dist(nodes[a],point)-dist(nodes[b],point))[0];
    const clear=()=>{panel.innerHTML='';scene.classList.remove('arrived')};
    const choose=id=>{
      const v=G.count(s,id),data=sites[id];
      scene.classList.add('arrived');
      panel.innerHTML=`<section class="paper arrival">${disc('close','继续散步','away')}
        <div class="sidepic">${G.scenic(id)}</div>
        <div class="arrivalbody"><small>${data[0]}　·　${s.free?'自由散步':locked(id)?'已收齐三页':`第 ${v+1} 次来`}</small>
        <h2>${data[1]}</h2>${G.online?.quote(id)||''}<p>${locked(id)?'我们已经在这里留下三页手账。今天换个地方，也可以留下来拍照。':data[2]}</p>
        <div class="actions">${btn('camera','拍照','id="snap"')}${locked(id)?'':btn('','一起去　→','id="join"','primary')}</div></div></section>`;
      $('#away').onclick=clear;
      $('#snap').onclick=()=>G.photo(data[4]);
      if($('#join'))$('#join').onclick=()=>{s.place=id;s.walked=true;G.go('before')};
    };
    function arrive(){
      s.at=at;
      if(pickups.includes(at)&&!s.picked.includes(at)){
        s.picked.push(at);s.leaves++;$('#pickup span').textContent=s.leaves;
        document.querySelector(`[data-spot="${at}"]`)?.remove();G.fx('leaf');G.toast('捡到一片银杏，可以给手账换一张封皮。');G.save();
      }
      if(path.length)return;
      if(sites[goal])choose(goal);
      goal='';trace.setAttribute('points','');G.save();
    }
    function goTo(id){
      clear();manual=false;goal=id;s.walked=true;explore=false;
      path=route(near([x,y]),id);
      trace.setAttribute('points',[[x,y],...path.map(k=>nodes[k])].map(p=>p.join(',')).join(' '));
    }
    function move(dt){
      if(!path.length)return;
      const speed=G.prefs.motion?(manual?310:620):200000;
      let allowance=speed*dt;
      while(allowance>0&&path.length){
        const [tx,ty]=nodes[path[0]],d=Math.hypot(tx-x,ty-y);
        if(Math.abs(tx-x)>1)dir=Math.sign(tx-x);
        if(d<=allowance){x=tx;y=ty;at=path.shift();allowance-=d;arrive()}
        else{x+=(tx-x)*allowance/d;y+=(ty-y)*allowance/d;allowance=0}
      }
    }
    let viewX=.5,viewY=.5,explore=false,drag=null,dragged=false;
    function layout(){
      const w=scene.clientWidth,h=scene.clientHeight;
      const ww=Math.max(w,h*1.775),hh=ww/1.775;
      world.style.width=ww+'px';world.style.height=hh+'px';
      viewX=clamp(explore?viewX:x/1672*ww-w*.5,0,ww-w);
      viewY=clamp(explore?viewY:y/941*hh-h*.5,0,hh-h);
      world.style.transform=`translate(${-viewX}px,${-viewY}px)`;
      pair.style.cssText=location([x,y]);pair.classList.toggle('moving',path.length>0&&G.prefs.motion);pair.classList.toggle('left',dir<0);
    }
    const down=new Set(),arrows={w:[0,-1],s:[0,1],a:[-1,0],d:[1,0],arrowup:[0,-1],arrowdown:[0,1],arrowleft:[-1,0],arrowright:[1,0]};
    function step(){
      if(!down.size||path.length||panel.children.length||G.box.open)return;
      const [dx,dy]=[...down].reduce(([a,b],k)=>[a+arrows[k][0],b+arrows[k][1]],[0,0]);
      const score=k=>((nodes[k][0]-x)*dx+(nodes[k][1]-y)*dy)/links[at][k];
      const id=Object.keys(links[at]).sort((a,b)=>score(b)-score(a))[0];
      if(score(id)>.05){manual=true;goal='';path=[id];explore=false}
    }
    on(window,'keydown',e=>{
      if(G.box.open)return;
      const k=e.key.toLowerCase();
      if(arrows[k]){down.add(k);clear();e.preventDefault()}
      if(k==='enter'&&!e.target.closest('button')){
        if($('#join'))$('#join').click();else if(!path.length&&sites[at])choose(at);
      }
    });
    on(window,'keyup',e=>down.delete(e.key.toLowerCase()));
    on(window,'blur',()=>down.clear());
    on(window,'resize',layout);
    on(world,'pointerdown',e=>{
      if(!e.isPrimary||e.button!==0)return;
      dragged=false;
      drag={id:e.pointerId,x:e.clientX,y:e.clientY,ox:viewX,oy:viewY};
    });
    on(world,'pointermove',e=>{
      if(!drag||drag.id!==e.pointerId)return;
      const dx=e.clientX-drag.x,dy=e.clientY-drag.y;
      if(!dragged){
        if(Math.hypot(dx,dy)<8||world.offsetWidth<=scene.clientWidth+1&&world.offsetHeight<=scene.clientHeight+1)return;
        world.setPointerCapture(e.pointerId);dragged=explore=true;
      }
      viewX=drag.ox-dx;viewY=drag.oy-dy;layout();
    });
    const release=e=>{if(drag?.id===e.pointerId)drag=null};
    on(window,'pointerup',release);on(window,'pointercancel',release);
    world.onclick=e=>{
      if(dragged&&e.detail){dragged=false;return}
      if(panel.children.length){clear();return}
      const b=e.target.closest('button');
      if(b){goTo(b.dataset.id||b.dataset.spot);return}
      const r=world.getBoundingClientRect();goTo(near([(e.clientX-r.left)*1672/r.width,(e.clientY-r.top)*941/r.height]));
    };
    $('#camera').onclick=()=>G.photo(sites[at]?.[4]||'bridgeeye');
    $('#garden').onclick=G.garden;
    $('#studio').onclick=G.studio;
    $('#study').onclick=G.study;
    if($('#packed'))$('#packed').onclick=G.pack;
    $('#pickup').onclick=()=>{
      const next=pickups.filter(k=>!s.picked.includes(k)).sort((a,b)=>dist(nodes[a],[x,y])-dist(nodes[b],[x,y]))[0];
      if(next)goTo(next);
      else G.toast('今天的三片银杏都在这里了。明天再找找看。');
    };
    $('#invite').onclick=()=>sug&&!locked(sug)?goTo(sug):$('#spots').click();
    $('#spots').onclick=()=>{
      G.show(`<small>每次出行挑一件事，拍照和散步不占用次数。</small><h2>今天去哪里？</h2><div class="spots">${Object.entries(sites).map(([id,p])=>`<button data-go="${id}">${item(p[3])}<div><b>${p[0]}</b><small>${p[1]}　${locked(id)?'已收齐':id===sug?'有约':G.count(s,id)+' 次'}</small></div></button>`).join('')}</div>`);
      all('[data-go]').forEach(b=>b.onclick=()=>{G.hide();goTo(b.dataset.go)});
    };
    G.back=()=>{if(panel.children.length)clear();else G.menu()};
    layout();loop(dt=>{step();if(path.length){move(dt);layout()}});
    if(first)G.toast(scene.clientWidth<scene.clientHeight?'拖动看地图，点地名一起走，点银杏找落叶。':'点地名一起走，点左上角的银杏找落叶。');
  };
})(JA);
