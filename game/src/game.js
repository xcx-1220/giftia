'use strict';
((G)=>{
  const {$,all,esc,btn,disc,icon,item,screen,scene,bar,box,show,hide,ask,toast,prefs,read,write,sites,days,endings}=G;
  const shelf=read('shelf',null);
  const W=G.winter,S=G.spring;
  const stampDate=s=>s.yard?.inside?(s.yard.day===84?'花圃终信':'花圃第'+(s.yard.day+1)+'天'):S.active(s)?S.stamp(s):W.stamp(s);
  const meta={lamps:{},summers:{},volumes:{},ends:{},scenes:['cover','bridge','map']};
  if(Array.isArray(shelf?.scenes)){
    for(const id of ['lantern','april','seedling','platform','radio','farewell','rain','winter','night','piano','date','quiet','picnic','gift',...Object.keys(sites)])if(!meta.scenes.includes(id)&&shelf.scenes.includes(id))meta.scenes.push(id);
  }
  for(const id of Object.keys(endings))if(shelf?.ends?.[id]===true)meta.ends[id]=true;
  for(const id of Object.keys(W.outcomes))if(shelf?.volumes?.[id]===true)meta.volumes[id]=true;
  for(const id of Object.keys(S.endings))if(shelf?.summers?.[id]===true)meta.summers[id]=true;
  for(const id of Object.keys(S.library.over))if(shelf?.lamps?.[id]===true)meta.lamps[id]=true;
  const stages=[...S.phases,...W.phases,'intro','walk','before','game','after','desk','chapter','outing','giving','seal','finale','epilogue','end'];
  function valid(s){
    const has=(obj,key)=>typeof key==='string'&&Object.hasOwn(obj,key);
    const int=(n,max=1000000,min=0)=>Number.isInteger(n)&&n>=min&&n<=max;
    const str=(v,n=400)=>typeof v==='string'&&v.length<=n;
    const flags=f=>f&&typeof f==='object'&&!Array.isArray(f)&&Object.values(f).every(v=>str(v,32));
    const day=n=>int(n,13);
    const basket=b=>Array.isArray(b)&&b.length===3&&new Set(b).size===3&&b.every(i=>int(i,8));
    const plants=f=>f==null||int(f.seed,2,-1)&&int(f.origin)&&Array.isArray(f.pressed)&&f.pressed.length<=3&&
      f.pressed.every(i=>int(i,2))&&(f.gift==null||int(f.gift.flower,2)&&f.pressed.includes(f.gift.flower)&&int(f.gift.color,3)&&
      str(f.gift.word,20)&&day(f.gift.day)&&['desk','walk'].includes(f.gift.from));
    const progress=x=>x&&day(x.day)&&has(sites,x.place)&&G.onPath(x.at)&&flags(x.flags)&&
      plants(x.botany)&&int(x.leaves)&&int(x.bloom)&&int(x.cover,3)&&int(x.water);
    if(!progress(s)||s.version!==1||!stages.includes(s.phase)||!int(s.line,99)||!str(s.name,12)||
       !int(s.extra)||typeof s.free!=='boolean'||s.reply!=null&&!str(s.reply)||s.note!=null&&!str(s.note,180))return false;
    if(!['pages','photos','log','picked','saves'].every(k=>Array.isArray(s[k])))return false;
    if((s.day===0)!==(s.phase==='intro')||s.picked.length>3||!s.picked.every(G.onPath))return false;
    const serial=W.phases.includes(s.phase),spring=S.active(s),direct=!!s.spring?.start;
    try{if(!G.yard.valid(s.yard)||!G.validWeekend(s.weekend)||!W.valid(s)||!S.valid(s))return false}catch{return false}
    const last=(serial||spring)&&!s.free||['seal','finale','epilogue','end'].includes(s.phase);
    if(last!==(s.day===13&&!s.free)||s.free&&(s.day!==13||s.extra<1||last))return false;
    if(s.basket!=null&&!basket(s.basket)||s.phase==='outing'&&(!s.basket||s.day<4))return false;
    if(s.phase==='chapter'&&(!G.special.includes(s.day)||s.free))return false;
    if(s.phase==='giving'&&!s.botany?.gift)return false;
    const completed=['chapter','desk'].includes(s.phase)||s.phase==='giving'&&s.botany.gift.from==='desk';
    const pages=direct?0:s.free?11+s.extra:s.day===13?12:Math.max(0,s.day-1);
    if(s.pages.length!==pages+Number(completed))return false;
    if(!direct&&(last||s.free)&&(!int(s.pick,11)||!str(s.note,180)))return false;
    if(s.ending!=null&&!has(endings,s.ending))return false;
    if((s.free||serial||spring&&!direct||['epilogue','end'].includes(s.phase))!==!!s.ending||s.ending==='duet'&&!s.tape)return false;
    if(s.log.some(l=>!Array.isArray(l)||l.length!==3||(!day(l[0])&&!(s.winter&&int(-l[0],W.episodes.length,1))&&!(s.spring&&int(-l[0],30,7)))||!str(l[1],30)||!str(l[2],1000)))return false;
    if(s.photos.some(p=>!p||!has(G.atlas,p.id)||!day(p.day)||![p.yaw,p.pitch,p.fov].every(Number.isFinite)||
      Math.abs(p.pitch)>1.36||p.fov<26||p.fov>85||p.model!=null&&(!int(p.model,5,-1)||!int(p.side,2)||typeof p.close!=='boolean')))return false;
    const record=p=>p&&str(p.title,110)&&str(p.memory)&&str(p.line)&&typeof p.good==='boolean'&&
      (p.story==null||Array.isArray(p.story)&&p.story.length===4&&p.story.every(l=>str(l)))&&
      (p.pattern==null||str(p.pattern,25)&&/^[01]{25}$/.test(p.pattern))&&
      (p.dishes==null||Array.isArray(p.dishes)&&p.dishes.length===3&&p.dishes.every(i=>int(i,8)))&&
      (p.photo==null||int(p.photo,s.photos.length-1));
    if(s.pages.some((p,i)=>!record(p)||!has(sites,p.id)||p.day!==Math.min(i+1,13)||!str(p.quote)||!str(p.response)||!['near','make'].includes(p.moment)))return false;
    if(s.phase==='after'&&!record(s.result))return false;
    const tape=(t,pages)=>t==null||str(t.title,18)&&Array.isArray(t.track)&&t.track.length===6&&
      int(t.level,100,12)&&t.track.every(k=>k===''||has(sites,k)&&s.pages.slice(0,pages).some(p=>p.id===k));
    if(!tape(s.tape,s.pages.length)||s.saves.length!==(direct?0:s.day))return false;
    if(s.saves.some((t,i)=>!progress(t)||t.basket!=null&&!basket(t.basket)||t.day!==i+1||t.pages!==i||!int(t.photos,s.photos.length)||
      !int(t.log,s.log.length)||!tape(t.tape,i)||s.pages.slice(0,i).some(p=>p.photo!=null&&p.photo>=t.photos)))return false;
    if(['lampTalk','spring','serial','before','after','chapter','outing','giving','intro','finale','epilogue'].includes(s.phase)){
      try{
        const line=G.lines(s)[s.line];
        if(!line||s.reply!=null&&!line.options?.some(o=>o[1]===s.flags[line.key]&&o[2]===s.reply))return false;
      }catch{return false}
    }
    return true;
  }
  let recent=read('auto',null);
  if(!valid(recent))recent=null;
  const clone=o=>JSON.parse(JSON.stringify(o));
  function save(){
    if(!G.s)return;
    recent=clone(G.s);write('auto',recent);
  }
  function load(s){
    if(!valid(s)){toast('没有读到完整的游戏存档。');return}
    G.s=clone(s);save();render();
  }
  function unlock(bg){
    if(!meta.scenes.includes(bg)){meta.scenes.push(bg);write('shelf',meta)}
  }
  function go(phase){
    const s=G.s;
    s.line=0;s.phase=phase;s.reply=null;
    save();render();
  }
  function newState(){
    return {version:1,day:0,phase:'intro',line:0,place:'bridge',at:'bridge',name:'',flags:{},pages:[],log:[],saves:[],photos:[],picked:[],leaves:0,cover:0,bloom:0,water:0,free:false,extra:0};
  }
  function fresh(){
    G.s=newState();go('intro');
  }
  function morning(day){
    const s=G.s;s.day=day;s.picked=[];s.result=null;s.walked=day>1;
    s.saves.push({day,flags:clone(s.flags),pages:s.pages.length,log:s.log.length,photos:s.photos.length,leaves:s.leaves,bloom:s.bloom,cover:s.cover,water:s.water,at:s.at,place:s.place,botany:clone(s.botany||null),basket:clone(s.basket||null),tape:clone(s.tape||null)});
    if(day===13){s.pick=0;s.note='';go('seal')}else go('walk');
  }
  function rewind(day){
    const s=G.s,t=s.saves.find(t=>t.day===day);
    if(!t)return;
    ask('回到 '+days[day][0]+' 的开头？之后的自动进度会改写，手动存档和已收录的结局保留。','翻回这页',()=>{
      s.saves=s.saves.filter(q=>q.day<day);s.log=s.log.slice(0,t.log);s.photos=s.photos.slice(0,t.photos);s.pages=s.pages.slice(0,t.pages);
      for(const key of ['leaves','bloom','cover','water','at','place','flags'])s[key]=clone(t[key]);
      if(day!==13||s.free)s.tape=clone(t.tape||null);
      s.botany=clone(t.botany||null);s.basket=clone(t.basket||null);
      delete s.note;delete s.pick;delete s.winter;S.drop(s);
      s.ending=null;s.free=false;s.extra=0;morning(day);
    });
  }
  function home(){
    G.s=null;
    G.start('title','april','sun');
    scene.innerHTML=`<section class="titlepage">
      <div class="eyebrow"><i></i>汐 音　·　等 风 的 人<i></i></div>
      <h1>江安<span>慢信</span><svg viewBox="0 0 380 42" aria-hidden="true"><path d="M6 31Q144 4 295 26T367 13M180 33Q280 22 337 33"/></svg>${item(0)}</h1>
      <button id="yardTitle">${icon('leaf')}${recent?.yard?'回到花圃':'新篇'}　·　窗下有块地 ${icon('arrow')}</button>
      <nav>${recent?btn('play','继续故事　<small>'+stampDate(recent)+'</small>','id="resume"','primary titlebtn'):''}
        ${btn('mail',recent?'从头相识':'开始故事','id="newgame"',recent?'light titlebtn':'primary titlebtn')}
        ${btn('leaf','从春天开始　<small>全十二话</small>','id="springStart"','light titlebtn')}
        <div class="subnav">${btn('save','读档','id="load"','bare')}<i></i>${btn('book','回忆','id="album"','bare')}<i></i>${btn('gear','设置','id="prefs"','bare')}</div>
      </nav>
    </section><div class="corner">${icon('pin')} 四川大学 · 江安校区</div>
    <button id="about">制作手记</button>`;
    bar.innerHTML=`<div></div><div class="hud">${disc('music','声音','sound')}${disc('fullscreen','全屏','full')}</div>`;
    G.soundButton();G.fullButton();
    $('#springStart').onclick=()=>S.newStory(recent);
    $('#yardTitle').onclick=()=>{G.s=recent?clone(recent):newState();G.yard.launch()};
    if(recent)$('#resume').onclick=()=>load(recent);
    $('#newgame').onclick=()=>recent?ask('重新相识会替换自动进度。手动存档和回忆仍会保留。','开始新故事',fresh):fresh();
    $('#load').onclick=slots;$('#album').onclick=()=>gallery();$('#prefs').onclick=settings;$('#about').onclick=about;
  }
  function about(){
    show(`<small>江安慢信　·　窗下有块地 1.5</small><h2>风从长桥来</h2>
      <p>九月到十二月。你和汐音留出十二个下午，把两个人做过的小事放进信封。拆信以后，她还想给三月打个电话。冬日篇共六话，接续七种回信。春季篇《等风的人》十二话，从一扇窗写到开学前的两张票。续篇《借一盏灯》里，和她再约十二次图书室晚班。打开菜单的「周六不用打卡」，还能一起去共享厨房做八顿饭。「窗下有块地」里有十二周、八十四天的种植与手工，和四封写在暑假前的终信。</p>
      <p>这是汐音的独立校园故事。图书馆、长桥与明远湖取材于四川大学江安校区。手绘地图压缩了路程，室内、活动、菜品与故事均为创作。相机里的 21 个站点来自本地校园模型渲染。</p>
      <p>汐音的形象来自 Giftia。插画由 ChatGPT 内置图像工具绘制。日间曲《一百零七块地砖》、夜间曲《还没用过的开场白》、冬日曲《第七秒》、春季曲《窗台以南》、琴房钢琴和八段生活声音由 Sound 生成。</p>
      <p>模型地图数据 © <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noopener noreferrer">OpenStreetMap contributors</a>，表面与天空素材来自 <a href="https://polyhaven.com/license" target="_blank" rel="noopener noreferrer">Poly Haven</a>。</p>
      <small>${G.online?'当前是搭档服务器版。游戏单独存档，记忆互通可在菜单中选择。':'故事离线运行。称呼、文字与照片只保存在本浏览器，和原聊天账号分开。'}</small>`);
  }
  function settings(){
    show(`<h2>偏好设置</h2><div class="options">
      <label>背景音乐与音效<input type="checkbox" id="audio" ${prefs.sound?'checked':''}></label>
      <label>音量<input type="range" min="0" max="100" value="${prefs.volume}" id="vol"></label>
      <label>文字速度<select id="type"><option value="1">逐字</option><option value="2">快速</option><option value="0">整句显示</option></select></label>
      <label>飘叶与转场<input type="checkbox" id="motion" ${prefs.motion?'checked':''}></label>
      <label>放宽小游戏时机<input type="checkbox" id="easy" ${prefs.assist?'checked':''}></label></div>
      <p>点对话框或按空格继续。选择时可按数字键。按 H 隐藏界面，Esc 打开菜单或返回。</p>
      <small>可以在活动里点「交给汐音」。放宽时机从下次进入活动起完全生效。</small>`);
    $('#type').value=prefs.slow;
    const bind=(id,k,get)=>$(id).oninput=e=>{prefs[k]=get(e.target);G.change();G.soundButton()};
    bind('#type','slow',e=>+e.value);bind('#vol','volume',e=>+e.value);
    bind('#audio','sound',e=>e.checked);bind('#motion','motion',e=>e.checked);bind('#easy','assist',e=>e.checked);
  }
  function menu(){
    show(`<small>江安慢信　·　自动记录进度</small><h2>歇一会儿</h2><div class="menuitems">${[
      ['book','你们的手账'],['save','存档与读档'],['log','回看对话'],['gear','偏好设置'],['star','回忆与结局'],['fullscreen','全屏'],['home','回到标题'],['play','继续']
    ].map(([k,n],i)=>btn(k,n,'id="m'+i+'"',i===7?'primary':'light')).join('')}</div>`);
    $('.menuitems').insertAdjacentHTML('afterend','<div class="actions"><button id="satOpen" class="btn primary">周六不用打卡 · 八周厨房</button><button id="yardOpen" class="btn primary">窗下有块地 · 十二周花圃</button></div>');
    $('#satOpen').onclick=G.weekend;
    $('#yardOpen').onclick=G.s.yard?.inside?()=>{G.s.yard.inside=false;save();render()}:G.yard.launch;
    if(G.s.yard?.inside){
      $('#yardOpen').textContent='离开花圃 · 回原故事';
      $('#m0').lastChild.textContent='花圃手账';
      $('#m2').lastChild.textContent='回看原故事';
    }
    if(G.online){$('.menuitems').insertAdjacentHTML('afterend',G.online.button());G.online.refresh()}
    [G.s.yard?.inside?G.yard.diary:()=>journal(),slots,history,settings,()=>gallery(),async()=>{try{document.fullscreenElement?await document.exitFullscreen():await document.documentElement.requestFullscreen()}catch{toast('请使用浏览器的全屏功能。')}},home,hide].forEach((fn,i)=>$('#m'+i).onclick=fn);
  }
  function history(){
    show(`<h2>回看对话</h2><div class="history">${G.s.log.map(([day,name,line])=>`<p><small>${day<=-19?S.library.shifts[-day-19][0]:day<=-7?S.chapters[-day-7][0]:day<0?W.episodes[-day-1][0]:days[day]?.[0]}　${esc(name)}</small>${esc(line)}</p>`).join('')||'<p>还没写下第一句。</p>'}</div>`);
    box.scrollTop=box.scrollHeight;
  }
  function slots(){
    const now=G.s;
    const arr=[recent,...[1,2,3,4].map(i=>read('save'+i,null))];
    show(`<h2>存档与读档</h2><div class="slots">${arr.map((a,i)=>{
      const ok=valid(a);return `<div><b>${i?'0'+i:'自动'}</b><span>${ok?esc(a.name||'初见')+'　'+stampDate(a):'未使用'}<small>${ok?(S.active(a)?S.caption(a):W.phases.includes(a.phase)?(W.episodes[a.winter.ep]?.[1]||'冬日终章'):a.ending?endings[a.ending]?.[0]:days[a.day][1]):''}</small></span>
        ${now&&i?btn('','保存','data-save="'+i+'"'):''}${ok?btn('','读取','data-slot="'+i+'"','primary'):''}</div>`;
    }).join('')}</div><div class="actions">${now||recent?btn('save','导出当前进度','id="export"'):''}${btn('book','导入存档','id="import"')}<input type="file" id="file" accept=".json" hidden></div>
      <small>秋日小游戏从该项活动开头恢复，听音和剪辑会保留进度。移动文件夹或清理浏览器前，请先导出进度。</small>`);
    all('[data-save]').forEach(b=>b.onclick=()=>{
      const i=+b.dataset.save,run=()=>{if(write('save'+i,now)){slots();toast((G.online?'已选择 0':'已存到 0')+i+' 号位'+(G.online?'，正在同步。':''))}};
      arr[i]?ask('替换 0'+i+' 号位的进度？','替换',run):run();
    });
    all('[data-slot]').forEach(b=>b.onclick=()=>{
      const fn=()=>load(arr[+b.dataset.slot]);
      if(now)ask('用这个存档继续？当前自动进度会被替换。','读取',fn);else fn();
    });
    if($('#export'))$('#export').onclick=()=>{
      const a=document.createElement('a');a.href=URL.createObjectURL(new Blob([JSON.stringify(now||recent)],{type:'application/json'}));
      a.download='江安慢信-'+stampDate(now||recent)+'.json';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),4000);
    };
    $('#import').onclick=()=>$('#file').click();
    $('#file').onchange=async e=>{
      const f=e.target.files[0];if(!f)return;
      try{
        if(f.size>8e6)throw Error();
        const s=JSON.parse(await f.text());if(!valid(s))throw Error();
        ask('导入 '+stampDate(s)+' 的进度并替换自动存档？','导入',()=>load(s));
      }catch{toast('存档不完整，或不属于本版本的《江安慢信》。')}
    };
  }
  const artNames={lantern:'借一盏灯',april:'等风的人',seedling:'借我半扇窗',platform:'两张返程票',cover:'湖边的她',bridge:'第一百零七块',map:'金秋江安',book:'借来的下午',lake:'明远湖',tea:'临窗茶座',boat:'白石桥',loom:'一教连廊',meal:'青春广场',play:'最后一球',rain:'半页雨声',night:'天黑以后',winter:'拆信的人',piano:'合写一段小曲',date:'多走的七分钟',picnic:'第十三个下午',quiet:'靠窗的座位',gift:'舍不得夹进书里',radio:'请在嘀声后留言',farewell:'行李里有一扇窗'};
  function gallery(tab='art'){
    show(`<h2>回忆</h2><div class="tabs">${btn('','插画 '+meta.scenes.length+' / '+Object.keys(artNames).length,'id="arttab"',tab==='art'?'primary':'light')}${btn('','结局 '+(Object.keys(meta.ends).length+Object.keys(meta.volumes).length+Object.keys(meta.summers).length+Object.keys(meta.lamps).length)+' / '+(Object.keys(endings).length+Object.keys(W.outcomes).length+Object.keys(S.endings).length+Object.keys(S.library.over).length),'id="endtab"',tab==='ends'?'primary':'light')}</div>
       ${tab==='art'?`<div class="gallery">${Object.entries(artNames).map(([id,label])=>meta.scenes.includes(id)?`<button data-art="${id}">${G.scenic(id)}<span>${label}</span></button>`:'<div class="unseen">'+icon('mail')+'</div>').join('')}</div>`:
        `<div class="ends"><h3>秋日篇　·　七封回信</h3>${Object.entries(endings).map(([id,[name,desc,hint]],i)=>`<details><summary>0${i+1}　${meta.ends[id]?name:'未拆的信　·　查看线索'}</summary><p>${meta.ends[id]?desc:hint}</p></details>`).join('')}<h3>冬日篇　·　四种余音</h3>${W.details()}<h3>春季篇　·　暑假来信</h3>${S.details()}<h3>借一盏灯　·　晚班记事</h3>${S.library.details()}</div>`}`);
    $('#arttab').onclick=()=>gallery();$('#endtab').onclick=()=>gallery('ends');
    all('[data-art]').forEach(b=>b.onclick=()=>{show(`<button id="viewart" aria-label="回到回忆">${G.scenic(b.dataset.art)}</button>`,'artfull');$('#viewart').onclick=()=>gallery()});
  }
  const stamp=p=>item(sites[p.id][3]);
  function journal(tab='days',old=false){
    if(!old&&S.library.active(G.s))return S.library.diary();
    if(!old&&S.active(G.s))return S.diary();
    const s=G.s;
    show(`<small>${esc(s.name||'你')} 与 汐音　·　${Math.min(s.pages.length,12)} / 12</small><h2>一起走过的秋天</h2>
      <div class="tabs">${[['days','手账'],['photos','相册 '+s.photos.length],['back','回到某天'],['cover','封皮']].map(([k,n])=>btn('',n,'data-tab="'+k+'"',tab===k?'primary':'light')).join('')}</div>
      <div id="journalbody"></div>`,'journal c'+Number(s.cover));
    all('[data-tab]').forEach(b=>b.onclick=()=>journal(b.dataset.tab,old));
    const root=$('#journalbody');
    if(tab==='days'){
      root.innerHTML=`<div class="shelf">${s.pages.map((p,i)=>`<button data-pageid="${i}">${stamp(p)}<span>${esc(p.title)}<small>${days[p.day][0]}　${sites[p.id][0]}</small></span></button>`).reverse().join('')}</div>`;
      if(s.botany?.gift&&s.flags.bookmark){
        root.insertAdjacentHTML('afterbegin',`<button class="keepsake" id="myGift">${icon('heart')}送给汐音的压花书签${icon('arrow')}</button>`);
        $('#myGift').onclick=G.seeGift;
      }
      if(s.ending&&s.phase!=='epilogue'){
        root.insertAdjacentHTML('afterbegin',`<button class="keepsake" id="myLetter">${icon('mail')}汐音写给你的回信${icon('arrow')}</button>`);
        $('#myLetter').onclick=G.letter;
      }
      if(s.free&&s.phase==='walk'||s.phase==='end'){
        root.insertAdjacentHTML('afterbegin',`<button class="keepsake" id="winterBook">${icon('music')}冬日篇 · 请在嘀声后留言${icon('arrow')}</button>`);
        $('#winterBook').onclick=W.enter;
      }
      if(s.winter?.ep===6&&['walk','end','season','coda'].includes(s.phase)){
        root.insertAdjacentHTML('afterbegin',`<button class="keepsake" id="springBook">${icon('leaf')}春季篇 · 等风的人${icon('arrow')}</button>`);
        $('#springBook').onclick=S.enter;
      }
      if(s.basket&&s.flags.orange){
        const names=s.basket.map(i=>G.tokens[i][0]).join('、');
        root.insertAdjacentHTML('afterbegin',`<button class="keepsake" id="picnicPage">${icon('bag')}明远湖边的野餐　·　${names}${icon('arrow')}</button>`);
        $('#picnicPage').onclick=()=>{
          const lines=G.lines({...s,phase:'outing'});
          show(`<div class="entry"><div class="postview">${G.scenic('picnic')}</div><small>手账夹页　·　${names}</small>
            <h2>第十三个下午</h2><p>${esc(lines[3].text)}</p><blockquote>「${esc(lines[4].text)}」</blockquote>
            <p>${esc(lines[5].text)}</p><p>汐音　${esc(lines[6].options.find(o=>o[1]===s.flags.orange)?.[2])}</p></div>
            <div class="actions">${btn('back','回手账','id="list"')}</div>`);
          $('#list').onclick=()=>journal();
        };
      }
      if(!s.pages.length)root.innerHTML='<p>还没有收进信封的小事。出门逛逛吧。</p>';
      all('[data-pageid]').forEach(b=>b.onclick=()=>{
        const p=s.pages[+b.dataset.pageid];
        show(`<div class="entry">${stamp(p)}<small>${days[p.day][0]}　·　${sites[p.id][0]}</small><h2>${esc(p.title)}</h2>
          <p>${esc(p.memory)}</p><blockquote>「${esc(p.quote)}」</blockquote><p>汐音　${esc(p.response)}</p>
          ${p.story?'<hr>'+p.story.map(l=>'<p>'+esc(l)+'</p>').join(''):''}
          ${p.dishes?p.dishes.map(i=>item(+i,'food')).join(''):''}
          ${p.pattern?'<div class="miniemb">'+p.pattern.split('').map(n=>'<i class="b'+Number(n)+'"></i>').join('')+'</div>':''}</div>
          <div class="actions">${btn('back','手账','id="list"')}${p.photo!=null?btn('camera','看照片','id="myphoto"'):''}</div>`);
        $('#list').onclick=()=>journal();if($('#myphoto'))$('#myphoto').onclick=()=>G.camera(null,'read',s.photos[p.photo]);
      });
    }else if(tab==='photos'){
      root.innerHTML=`<div class="shelf">${s.photos.map((p,i)=>`<button data-view="${i}">${item(1)}<span>${G.atlas[p.id]}${p.model>=0?' · 汐音':''}<small>${days[p.day][0]} · #${i+1}</small></span></button>`).reverse().join('')}</div>`;
      if(!s.photos.length)root.innerHTML='<p>还没有照片。地图右下角的相机可以随时拍照。</p>';
      all('[data-view]').forEach(b=>b.onclick=()=>G.camera(null,'read',s.photos[+b.dataset.view]));
    }else if(tab==='back'){
      root.innerHTML='<p>重走一天会改写之后的自动进度。想保留某条分支，可以先手动存档。</p><div class="shelf">'+s.saves.map(q=>`<button data-rewind="${Number(q.day)}">${icon('undo')}${days[q.day][0]}　${days[q.day][1]}</button>`).join('')+'</div>';
      all('[data-rewind]').forEach(b=>b.onclick=()=>rewind(+b.dataset.rewind));
    }else{
      root.innerHTML=`<p>在路上捡到的银杏可以夹在封皮里。已经捡到 ${Number(s.leaves)} 片。</p><div class="covers">${['松绿','杏黄','烟粉','湖蓝'].map((color,i)=>`<button class="c${i}" data-color="${i}" ${s.leaves<i*3?'disabled':''}>${icon(s.cover===i?'check':'book')}${color} · ${i*3} 片</button>`).join('')}</div>`;
      all('[data-color]').forEach(b=>b.onclick=()=>{s.cover=+b.dataset.color;save();journal('cover')});
    }
  }
  const garden=()=>G.windowsill();
  Object.assign(G,{newState,loadGame:load,save,go,menu,journal,garden,history,home,unlock,valid,rewind,meta});
  G.boot=()=>{home()};
  G.render=render;
  G.complete=result=>{G.s.result=result;go('after')};
  function render(){
    const s=G.s;
    if(s.yard?.inside){G.yard.render();return}
    switch(s.phase){
      case 'library':S.library.room();break;
      case 'borrow':S.library.borrow();break;
      case 'orchard':case 'springPlay':case 'springEnd':case 'club':S.render();break;
      case 'season':case 'pairs':case 'splice':case 'coda':W.render(s.phase);break;
      case 'walk':G.walk();break;
      case 'game':G.game();break;
      case 'desk':G.desk();break;
      case 'seal':G.seal();break;
      case 'end':G.end();break;
      default:G.story();
    }
  }
  G.advance=()=>{
    const s=G.s;
    if(++s.line<G.lines(s).length){save();G.story();return}
    switch(s.phase){
      case 'lampTalk':S.library.next();break;
      case 'spring':S.next();break;
      case 'serial':W.next();break;
      case 'intro':morning(1);break;
      case 'before':go('game');break;
      case 'after':{
        const opt=G.lines(s).at(-1).options.find(o=>o[1]===s.flags.moment);
        s.pages.push({...s.result,day:s.day,id:s.place,moment:opt[1],quote:opt[0],response:opt[2]});
        delete s.flags.moment;
        if(!s.free&&G.special.includes(s.day))go('chapter');else go('desk');
        break;
      }
      case 'chapter':go('desk');break;
      case 'outing':s.at='lake';go('walk');break;
      case 'giving':go(s.botany.gift.from);break;
      case 'finale':s.ending=G.decide(s,s.flags.last);go('epilogue');break;
      case 'epilogue':meta.ends[s.ending]=true;write('shelf',meta);go('end');break;
    }
  };
  G.nextDay=()=>{
    if(G.s.free){G.s.extra++;G.s.picked=[];go('walk')}else morning(G.s.day+1);
  };
})(JA);
