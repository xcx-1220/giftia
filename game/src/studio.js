'use strict';
// Six independent cues on top of Xiyin's original piano take. Only selected clips are decoded.
((G)=>{
  const {$,all,btn,icon,disc,esc,sites}=G;
  const rate=44100,length=24;
  const library={
    bridge:['车铃','等风的时候，一辆自行车从另一幅桥面经过。两声，很轻。'],
    lake:['鸟鸣','树上有一只鸟。我没拍到它，倒把它的声音带回来了。'],
    tea:['添茶','原来从高处往下倒茶，会多出一串小气泡。'],
    book:['翻页','有一页我来来回回翻了好几次。你听得出来吗？'],
    meal:['瓷勺','第二下是我故意敲的。想试试两个碗是不是一个音。'],
    loom:['窗雨','隔着窗户听雨，像有人在很认真地拆一件毛衣。'],
    play:['回球','一声近，一声远。连眼睛都可以闭起来数。'],
    boat:['水纹','有点像船靠岸。明明那天我们在纸上走了那么远。']
  };
  const cache=new Map();
  function decode(key){
    if(!cache.has(key)){
      const ctx=new OfflineAudioContext(2,rate,rate);
      const bytes=Uint8Array.from(atob(G.clips[key]),c=>c.charCodeAt(0));
      cache.set(key,ctx.decodeAudioData(bytes.buffer));
    }
    return cache.get(key);
  }
  async function mix(tape){
    const ctx=new OfflineAudioContext(2,rate*length,rate);
    async function add(key,start,level){
      const buffer=await decode(key);
      const source=ctx.createBufferSource(),volume=ctx.createGain();
      source.buffer=buffer;volume.gain.value=level;
      source.connect(volume).connect(ctx.destination);
      source.start(start);
    }
    await Promise.all([add('piano',0,.91),...tape.track.map((key,i)=>key?add(key,4*i,.0075*tape.level):null)]);
    return ctx.startRendering();
  }
  // Little-endian interleaved PCM, for playback even without the game folder.
  function wav(buffer){
    const bytes=buffer.length*4,raw=new ArrayBuffer(bytes+44),data=new DataView(raw);
    const tag=(o,str)=>[...str].forEach((c,i)=>data.setUint8(o+i,c.charCodeAt(0)));
    const u32=(o,n)=>data.setUint32(o,n,true),u16=(o,n)=>data.setUint16(o,n,true);
    tag(0,'RIFF');u32(4,36+bytes);tag(8,'WAVEfmt ');u32(16,16);u16(20,1);u16(22,2);
    u32(24,buffer.sampleRate);u32(28,buffer.sampleRate*4);u16(32,4);u16(34,16);tag(36,'data');u32(40,bytes);
    for(let c=0;c<2;c++){
      const samples=buffer.getChannelData(c);
      for(let i=0;i<samples.length;i++)data.setInt16(44+i*4+c*2,Math.round(G.clamp(samples[i],-1,1)*32767),true);
    }
    return new Blob([raw],{type:'audio/wav'});
  }
  const empty=()=>({title:'',track:Array(6).fill(''),level:74});
  const notation=tape=>tape.track.map(k=>library[k]?.[0]||'留白').join(' · ');
  let bus,levelNode,currentStory=null,version=0;
  const stop=()=>{if(bus){bus.onended=null;bus.stop();bus.disconnect();bus=null}};
  async function play(buffer,onended){
    const ctx=G.audio();
    if(!ctx||!G.prefs.sound||!G.prefs.volume)return;
    stop();
    const src=ctx.createBufferSource(),gain=ctx.createGain();bus=src;levelNode=gain;
    src.buffer=buffer;gain.gain.value=G.prefs.volume*.012;src.connect(gain).connect(ctx.destination);
    src.onended=()=>{if(bus===src){bus=null;onended?.()}};
    src.start();return ctx.currentTime;
  }
  // The same cue continues across dialogue redraws and onto the final letter.
  G.storyMix=s=>{
    if(s===currentStory)return;
    currentStory=s;stop();version++;
    if(!s)return;
    G.syncTape();
  };
  G.syncTape=()=>{
    const s=currentStory;
    if(!s?.tape)return;
    const id=++version;
    if(!G.prefs.sound||!G.prefs.volume||document.hidden){stop();return}
    if(bus){levelNode.gain.value=G.prefs.volume*.012;return}
    mix(s.tape).then(buffer=>{
      if(id===version&&s===currentStory)return play(buffer);
    }).catch(()=>{if(id===version)G.toast('这台设备无法播放合奏，故事可以继续。')});
  };
  document.addEventListener('visibilitychange',G.syncTape);
  function studio(){
    const s=G.s,got=new Set(s.pages.map(p=>p.id));
    G.start('studio','piano',null);G.bar.hidden=true;G.music(null);G.unlock('piano');
    const signal=G.signal;
    let tape=JSON.parse(JSON.stringify(s.tape||empty())),index=0,rev=0,started=null;
    const persist=()=>{s.tape=tape;G.save()};
    G.scene.innerHTML=`<section class="studio paper">
      <div class="musichead"><div><small>江安 · 练琴房　/　声音明信片</small>
      <input id="piece" maxlength="18" value="${esc(tape.title)}" aria-label="曲名" placeholder="给小曲起个名字"></div>${disc('close','带上磁带回去','leaveStudio')}</div>
      ${G.online?.quote('studio')||''}<p id="liner">「我弹这二十四秒。你把这一路听到的声音加进来，好不好？」</p>
      <div id="track"></div><div class="keyline"><small>选一格，再点下面的声音放进去。</small><button id="erase">${icon('close')}留白</button></div>
      <div id="library">${Object.entries(library).map(([k,[label]])=>`<button aria-label="${label} · ${sites[k][0]}" data-clip="${k}" class="${got.has(k)?'available':'waiting'}">
        ${G.item(sites[k][3])}<span>${label}<small>${got.has(k)?'已收录':sites[k][0]}</small></span></button>`).join('')}</div>
      <label class="mixlevel">生活声音量<input id="level" aria-label="生活声音量" type="range" min="12" max="100" value="${Number(tape.level)}"><span>${tape.level}%</span></label>
      <div id="spool"><i></i></div>
      <div class="actions">${btn('play','试听','id="listen"','primary')}${btn('save','导出 WAV','id="wave"')}${btn('music','让她试排','id="suggestMix"','bare')}</div>
      <small id="saveHint"></small></section>
      <div class="hud studioright">${disc('music','声音','sound')}${disc('fullscreen','赏景','showKeys')}</div>`;
    G.soundButton();
    $('#showKeys').onclick=()=>G.screen.classList.toggle('listening');
    const leave=()=>{if(G.screen.classList.contains('listening')){G.screen.classList.remove('listening');return}G.render()};
    $('#leaveStudio').onclick=G.back=leave;
    $('#piece').oninput=e=>{tape.title=e.target.value;persist();track()};
    const say=text=>{$('#liner').textContent='「'+text+'」'};
    function hush(){
      stop();started=null;rev++;
      if(signal.aborted)return;
      $('#spool i').style.width='0%';
      $('#listen').innerHTML=icon('play')+'试听';
      all('[data-slotid]').forEach(b=>b.classList.remove('active'));
    }
    G.dispose(()=>{stop();G.screen.classList.remove('listening')});
    G.on(document,'visibilitychange',()=>{if(document.hidden)hush()});
    G.on($('#sound'),'click',()=>{if(!G.prefs.sound)hush()});
    function track(){
      $('#track').innerHTML=tape.track.map((key,i)=>`<button class="${i===index?'here':''}" data-slotid="${i}" aria-pressed="${i===index}"><small>${String(i*4).padStart(2,'0')}″</small>${library[key]?.[0]||'＋'}</button>`).join('');
      all('[data-slotid]').forEach(b=>b.onclick=()=>{hush();index=+b.dataset.slotid;track()});
      const voices=new Set(tape.track.filter(Boolean)).size;
      $('#saveHint').textContent=(s.tape?(G.online?'曲目随进度保存。':'已自动保存。'):'')+(s.ending?'把今天也写进这首小曲。':voices>=3?'拆信时，可以与她分享这盘磁带。':'排入三种不同的声音，会多一种回信方式。');
    }
    track();
    $('#level').oninput=e=>{hush();tape.level=+e.target.value;$('.mixlevel span').textContent=e.target.value+'%';persist();track()};
    $('#erase').onclick=()=>{hush();tape.track[index]='';persist();track();say('这一格只留钢琴。')};
    all('[data-clip]').forEach(b=>b.onclick=async()=>{
      hush();const k=b.dataset.clip;
      if(!got.has(k)){say('在'+sites[k][0]+'一起做完一件小事，就能收下这段声音。');return}
      say(library[k][1]);tape.track[index]=k;index=(index+1)%6;persist();track();
      if(!G.prefs.sound)return;
      try{const version=rev,buffer=await decode(k);if(!signal.aborted&&version===rev)await play(buffer)}catch{G.toast('当前浏览器不能解码这段声音。')}
    });
    $('#suggestMix').onclick=()=>{
      hush();
      if(!got.size){say('先出去一趟吧。哪怕只带回来一声车铃也行。');return}
      const ordered=['bridge','lake','play','meal','tea','book','loom','boat'].filter(k=>got.has(k));
      const proposed=Array(6).fill('');
      ordered.slice(0,5).forEach((k,i)=>proposed[[0,3,1,5,4][i]]=k);
      tape.track=proposed;index=2;persist();track();say('第三格的空白是我故意留的。那里有个和弦，我改了三次。');
    };
    async function listen(){
      if(started!=null){hush();return}
      if(!G.prefs.sound||!G.prefs.volume){G.toast('试听前，请先打开游戏声音并调高音量。');return}
      hush();const version=rev;
      try{
        const buffer=await mix(tape);
        if(signal.aborted||version!==rev||!G.prefs.sound)return;
        started=await play(buffer,()=>{hush();say(tape.track.filter(Boolean).length?'到最后一小节，我好像又看见那天的你了。':'你先听了没有配别的声音的版本呀。')});
        $('#listen').innerHTML=icon('pause')+'停止';
      }catch{G.toast('没有播放成功。请用新版 Edge 或 Chrome 打开。')}
    }
    $('#listen').onclick=listen;
    G.loop(()=>{
      if(started==null)return;
      const pos=G.audio().currentTime-started;
      $('#spool i').style.width=G.clamp(pos/length*100,0,100)+'%';
      all('[data-slotid]').forEach((b,i)=>b.classList.toggle('active',i===Math.floor(pos/4)));
    });
    $('#wave').onclick=async e=>{
      const b=e.currentTarget;b.disabled=true;
      try{
        const output=wav(await mix(tape));if(signal.aborted)return;
        const link=document.createElement('a');link.href=URL.createObjectURL(output);
        link.download=(tape.title.trim().replace(/[\\/:*?"<>|]/g,'')||'江安慢信')+'-汐音.wav';
        link.click();setTimeout(()=>URL.revokeObjectURL(link.href),5000);
        G.toast('已请求保存 24 秒的声音明信片。');
      }catch{G.toast('没有导出成功。请用新版 Edge 或 Chrome 再试。')}
      finally{b.disabled=false}
    };
    G.key=e=>{if(e.key===' '&&!e.target.closest('button')){e.preventDefault();listen()}};
  }
  G.studio=studio;
  G.clipName=key=>library[key][0];
  G.notation=notation;
  G.mix=mix;
  G.wav=wav;
  G.recordings={decode,play,stop};
})(JA);
