'use strict';
// Little coloured print blocks. The same drawing is used for the pattern, cut pieces and diary.
((G)=>{
  const Y=G.yard,{$,all,btn}=G;
  const palette=['#d17d53','#609982','#b25e4c','#689899','#448779','#c57160','#6d9692','#897295'];
  const stories=[
    ['“便当吃掉了，还能把兔子留下。”她把小画夹在餐卡背面，明天打饭给一餐厅的嬢嬢看。','她给你画了一双筷子，分别落在纸的两侧。合上画面时，两根刚好碰在一起。'],
    ['她把冰饮的拼贴压进透明手机壳里。碰巧有一粒草莓籽正好盖住前置镜头。','“我负责把真的那杯喝完。”汐音眯起眼，一口，两口，又忍不住把吸管往你这边推了推。'],
    ['“这个小小的太阳，以后归我管了。”她用指甲轻轻压过每一条拼缝，好让光不从缝里漏走。','在相框翻过来以前，汐音偷偷在背面画了一个人。背着光，认不出是谁。书包上别着你昨天找了半天的徽章。'],
    ['她把纸折成一只很小的信封，把向日葵收进胸前的口袋。“这一次它终于抬得起头了。”','汐音把一粒种子用胶带贴在纸的背面。“送你明年的一小部分。”'],
    ['“你先闭眼，我找个不会忘记它的地方。”你听见书包拉链的声音。睁眼，她正把画放进随身那本词典的「香」字旁边。','她帮你把纸压在枕头下面。你说这回该轮到你做一场薄荷味的梦了。'],
    ['汐音给自己的新印章找了一份工作。每收到你一封信，就在拼贴的背面添一扇小窗。','她把印章盖在你的拇指上。窗户缩成一小格，顺着你掌心的纹路悄悄开着。'],
    ['她坚持给那碗面起个名字。最后把你们两个的姓都划掉，写下“长桥亮灯前五分钟”。','汐音把这张画折成菜单的形状。“凭这个来找我，免费加一次花生。”'],
    ['她先在空白处写了今天的天气，然后把笔递给你。“轮到你留一笔。可以画一条只在这里下的雨。”','她约你从两头往中间写信。写到相遇的地方，纸翻过来，继续说。']
  ];
  const edge=(x,y,r,c)=>`<circle cx="${x}" cy="${y}" r="${r}" fill="${c}"/>`;
  function daisy(x,y,r,c='#fffbea'){
    const p=Array.from({length:10},(_,i)=>`<ellipse rx="6" ry="13" cy="-12" transform="rotate(${36*i})" fill="${c}"/>`).join('');
    return `<g transform="translate(${x} ${y}) scale(${r})">${p}<circle r="9" fill="#c47d32"/><circle cx="-3" cy="-2" r="3" fill="#ffe290"/></g>`;
  }
  function herb(x,y,a){
    return `<g transform="translate(${x} ${y}) rotate(${a})"><path d="M0 0Q-18 -22 7 -43Q25 -13 0 0" fill="#447c5b"/><path d="M0 0L6 -31" stroke="#bbd676" stroke-width="2"/></g>`;
  }
  function print(k){
    const c=palette[k];
    const motif=[
      `<rect x="32" y="43" width="176" height="158" rx="28" fill="#a95a43"/><rect x="39" y="50" width="162" height="142" rx="20" fill="#f7c673"/>
      <path d="M99 111Q54 34 94 58L121 101Q151 29 158 66L139 110" fill="#fff9e1"/>
      <ellipse cx="120" cy="136" rx="51" ry="42" fill="#fff9e1"/>
      ${edge(98,135,4,c)}${edge(142,135,4,c)}${edge(89,147,5,'#ffac95')}${edge(151,147,5,'#ffac95')}
      <path d="M114 147l6 5 6-5" fill="none" stroke="#7e563a" stroke-width="3"/>
      ${herb(66,120,-26)}${daisy(65,86,.72,'#e36d56')}${daisy(179,159,.65,'#ed7257')}`,
      `<path d="M64 70H177L161 204H79Z" fill="#fff6db" stroke="white" stroke-width="6"/><path d="M71 97H170L157 198H83Z" fill="#f2a098"/>
      <path d="M116 153L161 32L202 24" stroke="#a85948" fill="none" stroke-width="7"/>${herb(93,86,-61)}${herb(96,85,-16)}
      ${[[118,96],[99,147],[139,165],[151,122]].map(([x,y])=>`<g transform="translate(${x} ${y})"><path d="M0 19Q-35 -16 0 -11Q33 -16 0 19" fill="#c54647"/><path d="M-8 -13L0 -8L8 -15" stroke="#618458" stroke-width="5"/><path d="M-5 1l1 2m6 3 1 2m2-10v3" stroke="white" stroke-width="2"/></g>`).join('')}`,
      `<path d="M38 52H207V196H38Z" fill="#ad7648"/><path d="M48 62H197V186H48Z" fill="#f3ac75"/>
      ${edge(132,123,43,'#fff09b')}<path d="M48 136L72 111L155 152L197 107V186H48Z" fill="#ac7d76"/>
      <path d="M48 151Q123 127 197 145V186H48Z" fill="#5c8d8f"/><path d="M106 151l32 1m-40 9h27m-16 8h19" stroke="#ffe5a4" stroke-width="4"/>
      ${herb(55,167,-22)}${daisy(59,186,1)}${daisy(90,193,.73,'#fcbd42')}${daisy(187,62,1.12,'#ffb140')}`,
      `<path d="M75 69L121 193L165 76" fill="none" stroke="#49725b" stroke-width="6"/>${herb(118,135,-60)}${herb(112,157,61)}
      ${daisy(94,71,1.55,'#ffbc37')}${daisy(150,98,1.17,'#c1a1ea')}${daisy(160,53,.72,'#fff5bd')}${daisy(59,116,.84,'#bd90e1')}
      <path d="M63 116L169 151L118 211Z" fill="#faf0c7"/><path d="M179 113L84 149L118 211Z" fill="#f3d79c"/>
      <path d="M98 166Q67 128 119 164Q168 123 141 166L98 166L82 196M139 165L159 190" fill="none" stroke="#b75748" stroke-width="6"/>`,
      `<path d="M109 93Q33 8 119 42Q202 9 132 93" fill="none" stroke="#ab5833" stroke-width="6"/>
      <path d="M82 77L76 45Q126 59 160 44L153 77Q235 190 136 203Q-4 219 82 77" fill="#f2c975"/>
      <path d="M81 76L155 75L130 69L72 70" fill="none" stroke="#bd614e" stroke-width="8"/>
      <path d="M91 88Q20 191 117 190Q209 189 145 87" fill="none" stroke="#996040" stroke-dasharray="5 4" stroke-width="3"/>
      ${herb(121,171,-68)}${herb(121,166,54)}${daisy(118,136,1.12)}${daisy(138,112,.53)}`,
      `<rect x="39" y="48" width="164" height="146" fill="#fff8e0" transform="rotate(7 120 120)"/>
      <g transform="rotate(-8 120 120)" fill="none" stroke="#d65e65" stroke-width="7"><rect x="69" y="69" width="104" height="100" rx="7"/><path d="M80 157V106A40 28 0 0 1 161 106V157ZM121 80V156M82 113H160"/></g>
      ${herb(57,194,-16)}${daisy(64,182,.8,'#e87b89')}${daisy(178,62,.93,'#ef9e99')}`,
      `<path d="M37 118Q49 206 124 206Q191 206 203 118" fill="#47778a"/><ellipse cx="120" cy="117" rx="85" ry="39" fill="#fff9df"/><ellipse cx="120" cy="118" rx="75" ry="32" fill="#eebc69"/>
      <path d="M67 120Q99 68 153 116Q171 150 103 129Q79 120 122 99L126 62Q134 43 145 62L147 127Q87 160 77 113" stroke="#fff2c3" fill="none" stroke-width="6"/>
      <path d="M111 66L207 28M109 72L214 48" stroke="#94512d" stroke-width="5"/>
      ${edge(79,123,14,'#e66b53')}${edge(101,107,12,'#d95b43')}${herb(160,132,50)}${herb(168,134,-12)}${daisy(124,179,.55)}`,
      `<path d="M47 57L198 42L210 175L58 202Z" fill="#e8b480"/><path d="M43 53L188 61L183 194L33 177Z" fill="#fff7de"/>
      <path d="M61 93l79 5m-82 10 98 6m-101 8 74 4m-77 9 53 3" stroke="#c9a8a0" stroke-width="4"/>
      ${daisy(69,62,.98,'#f8b542')}${herb(160,181,-71)}${daisy(166,151,1.35,'#b494d9')}${daisy(130,166,.67,'#f3b13a')}`
    ][k];
    return `<svg viewBox="0 0 240 240" class="yPrint" aria-hidden="true"><rect width="240" height="240" fill="#fff1cc"/>
      <rect x="8" y="8" width="224" height="224" rx="26" fill="${c}" opacity=".28"/>
      <rect x="15" y="15" width="210" height="210" rx="21" fill="none" stroke="${c}" stroke-width="3" stroke-dasharray="3 5"/>
      ${edge(45,45,12,c)}${edge(207,194,7,c)}${edge(31,104,5,c)}${edge(190,28,4,c)}
      ${motif}<path d="M59 211H183M29 28l5-6 5 6" fill="none" stroke="${c}" stroke-width="2"/></svg>`;
  }
  function table(showSheet,refresh,select){
    const w=G.s.yard,{id,tiles}=w.work,side=Math.sqrt(tiles.length),sample=print(id);
    const key=Y.recipes[id][2],ok=Y.finished(w);
    const tile=(v,i)=>`<button data-piece="${i}" aria-label="第${i+1}格，画片${v+1}" aria-pressed="false" ${i===v?'disabled':''}>
      <div style="width:${side*100}%;left:-${v%side*100}%;top:-${Math.floor(v/side)*100}%">${sample}</div>${i===v?'<b>✓</b>':''}</button>`;
    const paper=ok?`<div class="yWhole">${sample}</div><p>“先说好，真的归我们两个。”汐音把纸上的${key}递过来。“那这张小画挂谁那边？”</p>
      <div class="actions">${btn('','挂我那儿','id="yKeep"')}${btn('heart','挂汐音那儿','id="yGive"','primary')}</div>`:
      `<div class="yDraft"><div>${sample}</div><p>照着小画，依次点两片交换位置。拼好的会打勾。做好后才用掉材料。</p></div>
      <div class="yJigsaw" style="--cols:${side}">${tiles.map(tile).join('')}</div><div class="actions">${btn('','换一种','id="yCancel"')}${btn('','汐音帮我拼一片','id="yPiece"','primary')}</div>`;
    showSheet('动手做一张纸拼贴　·　'+tiles.filter((v,i)=>v===i).length+' / '+tiles.length,key,paper,'yCraft');
    if(ok){
      const finish=give=>{if(Y.make(w,id,give)){refresh();select()}};
      $('#yKeep').onclick=()=>finish(false);$('#yGive').onclick=()=>finish(true);return;
    }
    const redraw=()=>{const top=G.box.scrollTop;G.save();table(showSheet,refresh,select);G.box.scrollTop=top};
    let first;
    all('[data-piece]').forEach((el,i)=>el.onclick=()=>{
      if(first==null){first=i;el.setAttribute('aria-pressed','true');return}
      Y.swap(w,first,i);redraw();
    });
    $('#yPiece').onclick=()=>{Y.helpWork(w);redraw()};
    $('#yCancel').onclick=()=>G.ask('把这幅拼贴拆开重新选？材料都会留下。','重新选',()=>{w.work=null;refresh();select()});
  }
  Object.assign(Y,{table,print,stories});
})(JA);
