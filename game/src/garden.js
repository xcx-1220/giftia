'use strict';
((G)=>{
  const {$,all,esc,show,btn,icon,flowers,days,sites}=G;
  const nature=i=>G.item(i,'botanical');
  const color=['松绿','姜黄','蔷薇','湖蓝'];
  const quotes=['今天也在想，故事会怎么继续','春天到了就一起去读下一本','晚一点合上书，等一等我'];
  const watering=['她从 i 创街带来一小枝薄荷。旁边还空着一只花盆。','叶片比上次舒展。她拿铅笔在花盆上记了一道。','「我数过了，真的长出了一对新叶。」','汐音把花盆转了半圈，让背光的叶子也晒一晒。','薄荷长好了。到 i 创街泡茶时，可以摘两片放进茶壶。','「你闻，刚才我的袖子碰到了一下。现在整条袖子都是薄荷味。」'];
  function garden(){
    const s=G.s,b=s.botany??={seed:-1,origin:0,pressed:[],gift:null};
    const day=s.day+s.extra,done=s.water===day,seed=b.seed;
    const age=Math.max(0,s.bloom-b.origin),ready=seed>=0&&age>=3;
    const options=flowers.map((_,i)=>i).filter(i=>!b.pressed.includes(i));
    const pick=seed<0&&options.length>0;
    const plant=seed<0?(pick?'<span class="plantpot">'+icon('plant')+'</span>':nature(3+b.pressed.at(-1))):nature(ready?3+seed:age===2?1:0);
    const tip=ready?'花开了。点「压一朵花」就可以做书签。':seed>=0?`再照料 ${3-age} 次，就能把花压进书里。`:pick?'挑一盆幼苗。浇水时也会照料薄荷。':'三种花都收进了压花册。';
    show(`<small>一起照料　·　一天一次</small><h2>窗边的小花园</h2>${G.online?.quote('garden')||''}
      <div class="sill"><div>${nature(s.bloom>=4?2:0)}<b>薄荷　${Math.min(s.bloom,4)} / 4</b></div><div>${plant}<b>${seed>=0?flowers[seed]+'　'+Math.min(age,3)+' / 3':pick?'空花盆':'压花册已满'}</b></div></div>
      <p class="waterline">${watering[Math.min(s.bloom,5)]}</p><small>${tip}</small>
      ${pick?`<div class="seedset">${options.map(i=>`<button data-seed="${i}">${nature(i+3)}种${flowers[i]}</button>`).join('')}</div>`:''}
      <div class="actions">${btn('plant',done?'今天浇过了':'浇一点水','id="water" '+(done?'disabled':''),'primary')}
      ${ready?btn('leaf','压一朵花','id="press"'):''}
      ${b.pressed.length?btn('book',b.gift?'她的书签':'做一枚书签','id="makeGift"'):''}</div>
      <small>${b.gift?'她已经收下了这枚书签。':b.pressed.length?'已压好 '+b.pressed.map(i=>flowers[i]).join('、')+'。每段故事能送一枚书签。':'等花开满，可以选一朵做成书签送给汐音。'}</small>`,'gardensheet');
    const refresh=()=>{G.save();garden()};
    G.box.querySelector('[data-seed="'+G.online?.prefs.seed+'"]')?.classList.add('fromChatPick');
    all('[data-seed]').forEach(el=>el.onclick=()=>{b.seed=+el.dataset.seed;b.origin=Math.max(0,s.bloom-Number(done));refresh()});
    $('#water').onclick=()=>{s.water=day;s.bloom++;G.fx('drop');refresh()};
    if($('#press'))$('#press').onclick=()=>{
      b.pressed.push(b.seed);b.seed=-1;refresh();
      G.toast('收好了。可以现在做书签，也可以等别的花开。');
    };
    if($('#makeGift'))$('#makeGift').onclick=()=>b.gift?G.seeGift(true):craft(b);
  }
  const mark=g=>`<div class="giftcard c${g.color}"><i></i>${nature(6+g.flower)}<b>${esc(g.word||quotes[g.flower])}</b><small>给汐音</small></div>`;
  function craft(b){
    const s=G.s;
    const draft={flower:b.pressed[0],color:s.cover,word:'',day:s.day,from:s.phase};
    show(`<small>手作　·　给她的一份礼物</small><h2>压花书签</h2>
      <div class="craft"><div id="mycard"></div>
      <div><small>压好的花</small><div class="seedset">${b.pressed.map(i=>`<button data-petal="${i}" aria-label="${flowers[i]}">${nature(6+i)}</button>`).join('')}</div>
      <small>书签绳</small><div class="cords">${color.map((v,i)=>`<button class="c${i}" data-cord="${i}" aria-label="${v}"></button>`).join('')}</div>
      <label>想留的一行字<input maxlength="16" id="inscribe" value="" autocomplete="off"></label>
      <small>留空就用卡面上的句子。每段故事能送一枚。</small></div></div>
      <div class="actions">${btn('back','再等等','id="notyet"')}${btn('heart','送给汐音','id="sendGift"','primary')}</div>`,'gardensheet');
    const input=$('#inscribe');
    function display(){
      $('#mycard').innerHTML=mark(draft);input.placeholder=quotes[draft.flower];
      all('[data-petal]').forEach(el=>el.classList.toggle('chosen',+el.dataset.petal===draft.flower));
      all('[data-cord]').forEach(el=>el.setAttribute('aria-pressed',+el.dataset.cord===draft.color));
    }
    all('[data-petal]').forEach(el=>el.onclick=()=>{draft.flower=+el.dataset.petal;display()});
    all('[data-cord]').forEach(el=>el.onclick=()=>{draft.color=+el.dataset.cord;display()});
    input.oninput=()=>{draft.word=input.value.trim();display()};
    $('#notyet').onclick=garden;
    $('#sendGift').onclick=()=>{draft.word=draft.word||quotes[draft.flower];b.gift=draft;G.go('giving')};
    display();
  }
  G.seeGift=(inGarden=false)=>{
    const s=G.s,g=s.botany.gift;
    const lines=G.lines({...s,phase:'giving'}),choice=lines.find(l=>l.options).options.find(o=>o[1]===s.flags.bookmark);
    show(`<h2>她收下的书签</h2><div class="craft">${mark(g)}
      <div><small>${days[g.day][0]}　·　${flowers[g.flower]}</small><p class="waterline">${lines[3].text}</p>
      <p>${choice?.[0]||''}</p><blockquote>${choice?.[2]||''}</blockquote></div></div>
      <div class="actions">${btn('back',inGarden?'回到窗台':'回手账','id="backGift"')}</div>`);
    $('#backGift').onclick=inGarden?garden:()=>G.journal();
  };
  G.windowsill=garden;

  // Her own view of the season, tied to the original twelve afternoons.
  function compose(s){
    const f=s.flags,p=s.pages[s.pick],first=s.pages[0],end=s.ending;
    const opening={
      wind:'那天你往旁边让了一步，桥上的风就小了。我说第一行有了，其实那时已经想好了最后一行。后来写了又划掉，总觉得还有点早。',
      tile:'我偷偷回长桥数过两回地砖。第一回一百零五，第二回一百零九。只好取中间那个数。你是不是早就知道会这样？',
      paper:'九月你撕给我的半张纸，我后来一直没舍得用。每次想写点什么，又想再等等。总觉得下一回见你，还会有更想记下来的事。'
    }[f.start];
    const recalls={
      bridge:'你还记得那阵风吗？我后来在夹叶子的那一页看见一行铅笔字，是我自己写的。「旁边多了一个人。」我写那行字的时候，一点也没觉得有什么特别。',
      tea:'两只杯子挨得很近，我拿错了一回。你要是没发现，就当我现在才敢告诉你。',
      lake:p.photo!=null&&s.photos[p.photo].model>=0?'按下快门之前的那几秒，我其实在看镜头后面的你。现在你知道那张照片里我为什么是那个表情了。':'有些地方我常常走过，直到你停下来取景，才觉得应该多看一眼。',
      book:'那几页稿纸还在我桌上。我一直没拆开重订。那道有点斜的折痕让我想起你读到最后一行时停了一下。',
      meal:'食堂里有很多空桌。可你一坐下来，我就觉得坐在这里最合适。后来我又去过一回，菜没怎么变，靠窗的位置却显得有点宽。',
      loom:'你低头看那几格图样，我看着你。你一抬头，我就开始假装理线。怪不得一下午总在打结。',
      play:'有一球明明可以直接打过去，我偏要先喊你的名字。我那天特别想听你应一声。',
      boat:'那条纸上的河我一直没收起来。觉得沿着它走一走，就能走到一个我们还没去过的地方。'
    };
    const tails={
      date:'在桥头答应你的时候，我还有半句没来得及说。绕湖那七分钟，是我多要的。等到下一次，就请你光明正大地牵我的手吧。',
      wait:'星期三的饭，我会去。关于那个问题，我还想慢慢想。谢谢你在我没说完的时候，愿意坐下来和我一起把信看完。',
      zine:'印厂问这本书有几个作者。我第一次在表格里填了个二。填完才发现，我在对着一个数字笑。下一本，开头给我，最后一行给你。',
      inside:'那两本书，纸是一样的，最后一页不一样。你那本底下有一处很浅的压痕。我在另一张纸上写你名字时，手上用了点力。',
      pals:'课表要是又改了，提前告诉我一声。我有个很喜欢的朋友，读到一半愿意合上书，陪我认真猜一个荒唐的结尾。我想一直给这个朋友留个座位。',
      letter:'寒假不必天天寄信。等到有一天，你出门遇见一件小事，想，要是汐音也在这里就好了。那天再给我写吧。',
      duet:'我把那二十四秒又听了一遍。最后一点声音停下来的时候，我好像还能听见你在旁边打拍子。下一首曲子开头我会空两小节，先让你来。'
    };
    const gift=s.botany?.gift;
    return [s.name+'，',opening||'那天长桥上的风真大。',`第一次一起去${sites[first.id][0]}那天，我回去在信封上补了一个很小的「收」。我忽然知道这封信要交到谁手里了。`,
      `今天把「${p.title}」那一页抽出来看，${recalls[p.id]}`,
      gift&&gift.day<13?`${flowers[gift.flower]}还夹在书里。「${gift.word}」这行字，我已经背下来了。`:
        f.orange&&s.saves[12]?.basket?'那天没记进手账里的野餐，我还是偷偷记下了。在格子布的背面，缝了一小瓣橘子。':
        s.saves[12]?.bloom>=4?'最早种的那盆薄荷长高了。今天去浇水，发现靠窗的那一枝长出了两片一模一样的叶子。':'明年秋天，我想请你再走一次长桥。换我从另一头出发，看我们会在哪里遇见。',
      tails[end],'汐音','十二月六日　江安'].filter(Boolean);
  }
  G.letter=()=>{
    const s=G.s,lines=compose(s);
    show(`<article class="replyletter"><small>写给冬天的十二个下午　·　${G.endings[s.ending][0]}</small>
      <h2>给${esc(s.name)}的信</h2>${lines.map(l=>`<p>${esc(l)}</p>`).join('')}</article>
      <div class="actions">${btn('save','把两封信存到电脑','id="takeLetter"','primary')}${btn('close','收好','id="foldLetter"')}</div>`,'letterbox');
    $('#foldLetter').onclick=G.hide;
    $('#takeLetter').onclick=()=>{
      const content=['江安慢信　·　'+G.endings[s.ending][0],s.note,'—— '+s.name,'＊',...lines].join('\r\n\r\n');
      const link=document.createElement('a');
      link.href=URL.createObjectURL(new Blob(['\ufeff',content],{type:'text/plain;charset=utf-8'}));
      link.download='江安慢信-'+G.endings[s.ending][0]+'.txt';link.click();setTimeout(()=>URL.revokeObjectURL(link.href),4000);
    };
  };
})(JA);
