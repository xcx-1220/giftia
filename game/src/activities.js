'use strict';
((G)=>{
  const {$,all,icon,item,btn,disc,scene,clamp,sites}=G;
  const games={lake:G.cameraTask};
  const notes=[
    ['一页秋天','那阵风过去，汐音拾起栏杆旁一小串叶子，分了一片给你。'],
    ['一幅水波','汐音替你描下湖上的几圈涟漪，没用掉胶卷。'],
    ['汐音的淡茶','汐音揭开壶盖，把第二泡分了一半给你。'],
    ['一张借书条','汐音念完最后一页，你们用纸夹把它别在封底。'],
    ['食堂的小票','汐音跑去窗口点菜，你守着靠窗的两个座。'],
    ['一小团彩线','你挑了线的颜色，汐音收好最后一针。'],
    ['球筒的标签','你们靠着球网坐下来，隔壁场地传来一阵欢呼。'],
    ['纸上的河湾','她补上最后一个弯道。你提起纸的一角，小船滑了过去。']
  ];
  function assist(){
    const [title,memory]=notes[sites[G.s.place][3]];
    G.ask('让汐音接着做完？','交给她',()=>G.complete({title,memory,good:false,line:'看好啦。我可不保证一次就能做好。',helped:true}));
  }
  G.games=games;G.assist=assist;
  G.game=()=>{
    const s=G.s,id=s.place;
    if(id==='lake'){games.lake();return}
    G.start('game',id,null);
    const [place,name,info,i]=sites[id];
    scene.innerHTML=`<section class="board paper ${id}board"><div class="gamehead">${item(i)}<h2>${name}</h2>
      <button id="helpme">${icon('heart')}交给汐音</button></div>
      <div class="instruct"></div><div id="game"></div>
      <div class="gamefoot"><button id="return">${icon('back')}回地图</button><span id="hint" aria-live="polite"></span>
      ${btn('undo','重来','id="resetmini"','bare')}</div></section>`;
    const leave=()=>G.ask('离开这次活动？当天还可以重新选。','回地图',()=>G.go('walk'));
    $('#return').onclick=G.back=leave;$('#helpme').onclick=assist;$('#resetmini').onclick=G.game;
    games[id](G.visit(s),$('#game'),txt=>$('.instruct').textContent=txt,txt=>$('#hint').textContent=txt);
  };
  const tales=[
    ['《只在周三靠岸》','周一，老人把家门钥匙交给码头上的猫。','第二天，猫把钥匙藏进空罐头盒，坐在上面。','周三傍晚，一艘亮着厨房灯的船靠了岸。','猫叼着盒子上船。老人问它，这次愿意跟房子一起走了吗？'],
    ['《第七个抽屉》','搬家那天，木匠送来一张只有六个抽屉的桌子。','放好桌子的第一晚，她听见有人在第七个抽屉里敲门。','她趴下来，也对着那块光溜溜的木板敲了两下。','木板后面弹出一封信，写着「楼下听得见，轻点」。'],
    ['《迟到的雪》','第一片雪花落下来时，车站的钟刚好停在六点。','站长怕耽误末班车，扛着梯子爬上钟楼。','他拨快了分针。地上的雪一下子深到膝盖。','第二天的报纸上说，昨天六点到六点零一分之间，成都过完了整个冬天。']
  ];
  games.book=(v,el,info,hint)=>{
    info('依次点选散页，按故事顺序装订。点已选的一句可以抽出来。');
    const [title,...lines]=tales[v],order=[[2,0,3,1],[3,2,0,1],[1,3,2,0]][v],chosen=[];
    function draw(){
      el.innerHTML=`<div class="readtitle">${title}<small>汐音 · 手稿 ${v+1}</small></div><div class="scraps">${[...chosen,...order.filter(i=>!chosen.includes(i))].map(i=>{
        const j=chosen.indexOf(i);
        return `<button data-page="${i}" class="${j>=0?'used':''}"><span>${j>=0?j+1:'·'}</span>${lines[i]}</button>`;
      }).join('')}</div><div class="actions">${btn('help','一起想','id="peek"')}${btn('book','装订这四页','id="bind" '+(chosen.length<4?'disabled':''),'primary')}</div>`;
      all('[data-page]').forEach(b=>b.onclick=()=>{const i=+b.dataset.page,j=chosen.indexOf(i);if(j>=0)chosen.splice(j,1);else chosen.push(i);G.fx();draw()});
      const wrong=()=>{const i=chosen.findIndex((a,j)=>a!==j);return i<0?chosen.length:i};
      $('#peek').onclick=()=>{const i=wrong();if(i===4){hint('四页都排好了。');return}chosen.splice(i);chosen.push(i);draw();hint(`她帮你按住了第 ${i+1} 页。`)};
      $('#bind').onclick=()=>{
        if(wrong()!==4){hint(`从第 ${wrong()+1} 页起，前后好像接不上。`);return}
        G.complete({title,memory:'四张纸装订在一起。末尾写着「'+lines[3]+'」',line:'正好是我原来写的顺序。你读到哪里猜到结局的？',good:true,story:lines});
      };
    }draw();
  };
  const dishes=[['麻婆豆腐',5],['清炒西兰花',3],['萝卜鸡汤',6],['番茄炒蛋',4],['宫保鸡丁',7],['白米饭',1],['土豆烧牛肉',9],['小汤圆',4],['拍黄瓜',3]];
  games.meal=(v,el,info,hint)=>{
    const budget=[13,15,16][v],want=['想喝鸡汤，再点一道绿色的菜。','一份米饭，一道辣菜，最后来点甜的。','今天想吃牛肉，再来一荤一素。'][v];
    const pick=[];
    info(`挑三样，合计不超过 ${budget} 元。汐音说「${want}」`);
    function draw(){
      const money=pick.reduce((a,k)=>a+dishes[k][1],0);
      const any=(...ids)=>ids.some(i=>pick.includes(i));
      const good=[any(2)&&any(1,8),any(5)&&any(0,4)&&any(7),any(6)&&any(2,3,4)&&any(1,8)][v];
      el.innerHTML=`<div class="dishes">${dishes.map(([d,m],i)=>`<button class="${any(i)?'chosen':''}" data-dish="${i}" aria-pressed="${any(i)}">${item(i,'food')}<span>${d}<small>¥ ${m}</small></span></button>`).join('')}</div>
      <div class="actions"><b>${pick.length} / 3　·　¥ ${money} / ${budget}</b>${btn('check','端去窗边','id="tray" '+(pick.length<3?'disabled':''),'primary')}</div>`;
      el.querySelector('[data-dish="'+G.online?.prefs.meal+'"]')?.classList.add('fromChatPick');
      all('[data-dish]').forEach(b=>b.onclick=()=>{
        const i=+b.dataset.dish;
        if(any(i))pick.splice(pick.indexOf(i),1);
        else if(pick.length===3){hint('先点一道已选的菜，把它换下来。');return}
        else if(money+dishes[i][1]>budget){hint('超出预算了，先换下一样。');return}
        else pick.push(i);
        if(!pick.length||pick.length<3)hint(pick.length===2&&money>=budget?'钱不够第三样了，换一道吧。':'');
        else hint(good?'「就是想吃这几样！」':'「换个口味也行呀。」');
        draw();
      });
      $('#tray').onclick=()=>G.complete({title:`${money} 元的午餐`,line:good?'我刚才就想点这个。你怎么挑得这么准？':'呀，跟我想象的有点不一样。先尝一口。',good,memory:`${pick.map(i=>dishes[i][0]).join('、')}。两个人花了 ${money} 元，坐了大半个小时。`,dishes:pick});
    }draw();
  };
  games.tea=(v,el,info,hint)=>{
    const teas=['竹叶青','茉莉花茶','红茶'],extras=['原味','桂花','方糖'];
    if(G.s.bloom>=4)extras.push('窗台薄荷');
    const pref=G.online?.prefs||{};
    let type=pref.tea??v,extra=extras[pref.extra]?pref.extra:0,time=0,phase=0;
    const ready=pref.tea!=null||extras[pref.extra];
    info((ready?'按聊过的口味备好了，还可以换。':'选茶和配料。')+'注水后，等指针进入青色区域，点「出汤」倒进杯子。');
    const target=()=>[.36,.5,.65][type],slack=()=>G.prefs.assist?.22:.105;
    const opts=(arr,sel,group)=>arr.map((a,i)=>`<button data-${group}="${i}" class="${i===sel?'chosen':''}" aria-pressed="${i===sel}">${a}</button>`).join('');
    function draw(){
      el.innerHTML=`<div class="teaset"><div class="pot">${item(2)}<div class="steam"></div></div>
      <div class="ingredients"><small>茶底</small><div>${opts(teas,type,'tea')}</div><small>加一点</small><div>${opts(extras,extra,'extra')}</div></div></div>
      <div class="steep"><div class="strip"><div style="left:${(target()-slack())*100}%;width:${slack()*200}%"></div><i></i></div>
      <div class="labels"><span>清淡</span><span>浓酽</span></div></div>
      <div class="actions">${btn('cup','注水','id="brew"','primary')}</div>`;
      all('[data-tea]').forEach(b=>b.onclick=()=>{type=+b.dataset.tea;draw()});
      all('[data-extra]').forEach(b=>b.onclick=()=>{extra=+b.dataset.extra;draw()});
      $('#brew').onclick=()=>{
        G.fx('drop');
        if(phase===0){
          phase=1;all('.ingredients button').forEach(b=>b.disabled=true);$('.pot').classList.add('hot');
          $('#brew').textContent='出汤';hint('越靠近青色中央，茶汤越合口。');
        }else if(phase===1){
          phase=2;const hit=Math.abs(time-target())<=slack()+.001;
          const body=hit?'恰好的':time<target()?'清清的':'偏浓的';
          const good=extra!==2&&hit;
          const line=extra===2?'有点甜。我加点水，你先别笑。':good?(extra===3?'是我们种的薄荷。揉过的叶子，闻起来比早晨还清凉。':'嗯，这一口有回甘。再让我喝一小口。'):time<target()?'淡了点，正好能尝出茶叶本来的味道。':'好浓。下次我数三声，你就把它倒出来。';
          G.complete({title:teas[type]+' · '+extras[extra],memory:`两只杯子里都有${body}茶汤。窗外的车铃响了两声。`,line,good});
        }
      };
    }
    draw();G.loop(dt=>{
      if(phase!==1)return;
      time=clamp(time+dt/(G.prefs.assist?8:4.8),0,1);
      $('.strip i').style.left=time*100+'%';
      if(time===1)$('#brew').click();
    });
  };
  const patterns=[
    ['心形',['01010','11111','11111','01110','00100']],
    ['小茶杯',['00000','11111','11101','11111','01100']],
    ['小银杏',['11111','11111','01110','00100','00100']]
  ];
  const clue=b=>b.join('').split('0').filter(Boolean).map(a=>a.length).join(' ')||'0';
  games.loom=(v,el,info,hint)=>{
    const [title,rows]=patterns[v],bits=rows.join('').split('').map(Number),a=bits.map(()=>0);
    const row=(b,i)=>b.slice(i*5,i*5+5),col=(b,i)=>b.filter((_,j)=>j%5===i),seq=[0,1,2,3,4];
    info('每行、每列的数字表示连续绣几格。两组之间至少空一格。点一下绣上，再点拆线。');
    function draw(){
      const line=(fn,i)=>`<span class="${clue(fn(bits,i))===clue(fn(a,i))?'right':''}">${clue(fn(bits,i))}</span>`;
      el.innerHTML=`<div class="loom"><span>${icon('star')}</span>${seq.map(i=>line(col,i)).join('')}
      ${seq.map(i=>line(row,i)+seq.map(j=>`<button data-bit="${i*5+j}" aria-label="第${i+1}行 第${j+1}列" aria-pressed="${!!a[i*5+j]}" class="${a[i*5+j]?'filled':''}"></button>`).join('')).join('')}</div>
      <div class="actions">${btn('help','请她绣一针','id="stitch"')}${btn('check','收针','id="finish"','primary')}</div>`;
      all('[data-bit]').forEach(b=>b.onclick=()=>{const i=+b.dataset.bit;a[i]^=1;draw()});
      const done=seq.every(i=>[row,col].every(fn=>clue(fn(a,i))===clue(fn(bits,i))));
      if(done)hint('所有行列都对上了！');else hint('淡绿色的数字已经对上了。');
      $('#stitch').onclick=()=>{const i=a.findIndex((n,i)=>n!==bits[i]);if(i>=0)a[i]=bits[i];draw()};
      $('#finish').onclick=()=>{
        if(!done){hint('还有数字没对上，可以请她帮一针。');return}
        G.complete({title:title+'书签',memory:`她把绣着${title}的那一端露在书外。藏在书里的那一端，缝着一小截绿线。`,line:'我还在想会被你猜成什么呢。看得出是'+title+'吗？',good:true,pattern:a.join('')});
      };
    }draw();
  };
  // A tile connects two compass edges, in clockwise order from north.
  const paths=[[0,1,5,6,7,11,10,14,15],[0,4,8,9,5,1,2,6,10,11,15],[0,4,5,1,2,3,7,6,10,9,8,12,13,14,15]];
  games.boat=(v,el,info,hint)=>{
    const path=paths[v],edge={1:1,4:2,'-1':3,'-4':0};
    const desired=Array.from({length:16},(_,i)=>{
      const k=path.indexOf(i);
      if(k<0)return i%2?[0,2]:[0,1];
      return [k?edge[path[k-1]-i]:3,k===path.length-1?1:edge[path[k+1]-i]];
    });
    const rot=desired.map((_,i)=>(i*7+3+v+Math.floor(i/4))%4),dir=i=>desired[i].map(d=>(d+rot[i])%4);
    const aligned=i=>dir(i).every(d=>desired[i].includes(d));
    info('点击方格顺时针旋转，把左上方的小船送到右下方的旗子。蓝色是连通的水道。');
    function trace(){
      let k=0,inlet=3;const wet=[];
      while(k>=0&&k<16&&!wet.includes(k)){
        const ds=dir(k);if(!ds.includes(inlet))break;
        wet.push(k);const out=ds.find(a=>a!==inlet);
        if(k===15&&out===1)return {wet,ok:true};
        if((k%4===3&&out===1)||(k%4===0&&out===3))break;
        k+=[-4,1,4,-1][out];inlet=(out+2)%4;
      }
      return {wet,ok:false};
    }
    function draw(){
      const {wet,ok}=trace();
      const xy=['25 0','50 25','25 50','0 25'];
      el.innerHTML=`<div class="river">${item(7)}<i class="flag">⚑</i>${desired.map((_,i)=>{
        const [a,b]=dir(i);return `<button data-river="${i}" aria-label="转动第 ${i+1} 块河道" class="${wet.includes(i)?'wet':''}"><svg viewBox="0 0 50 50"><path d="M${xy[a]} Q25 25 ${xy[b]}"/></svg></button>`;
      }).join('')}</div><div class="actions">${btn('help','帮我接一格','id="canal"')}${btn('wind','放船','id="float"','primary')}</div>`;
      hint(ok?'靠岸的路通了。':'从左上角开始，水在找路。');
      all('[data-river]').forEach(b=>b.onclick=()=>{rot[+b.dataset.river]++;G.fx('drop');draw()});
      $('#canal').onclick=()=>{const i=path.find(i=>!aligned(i));if(i!=null)rot[i]=0;draw()};
      $('#float').onclick=()=>{
        if(!ok){hint('有一处没有连上。顺着蓝色再找找。');return}
        const end=()=>G.complete({title:['小纸船','课表渡轮','银杏号'][v],memory:`拐过 ${wet.length} 格水路，纸船停在白石桥的影子里。`,line:'靠岸了！等等，我先把走过的那条线描下来。',good:true});
        if(!G.prefs.motion){end();return}
        all('#game button').forEach(b=>b.disabled=true);
        const boat=$('.river .item'),side=$('.river').clientWidth/4;
        const signal=G.signal;
        const anim=boat.animate(wet.map(i=>({transform:`translate(${side*(i%4+1)}px,${side*Math.floor(i/4)}px)`})),{duration:wet.length*110,fill:'forwards'});
        anim.onfinish=()=>{if(!signal.aborted)end()};
      };
    }draw();
  };
})(JA);
