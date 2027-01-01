'use strict';
((G)=>{
  const {$,btn,icon,scene,on,clamp,atlas,disc}=G;
  // Load one equirectangular photograph at a time. Embedded JPEGs also work under file://.
  const cache=new Map(),waiting=new Map();
  G.panorama=(id,data)=>{
    const img=new Image();
    img.onload=()=>{cache.set(id,img);if(cache.size>2)cache.delete(cache.keys().next().value);
      waiting.get(id)?.resolve(img);waiting.delete(id)};
    img.onerror=()=>{waiting.get(id)?.reject();waiting.delete(id)};img.src=data;
  };
  function load(id){
    if(!Object.hasOwn(atlas,id)&&!['xiyin','mood'].includes(id))return Promise.reject();
    if(cache.has(id))return Promise.resolve(cache.get(id));
    if(waiting.has(id))return waiting.get(id).p;
    let resolve,reject;
    const p=new Promise((r,f)=>{resolve=r;reject=f});
    waiting.set(id,{p,resolve,reject});
    const tag=document.createElement('script');tag.src='campus/'+id+'.js';
    tag.onload=()=>tag.remove();tag.onerror=()=>{waiting.delete(id);tag.remove();reject()};
    document.head.append(tag);return p;
  }
  function projection(canvas){
    const gl=canvas.getContext('webgl2',{alpha:false,preserveDrawingBuffer:true,antialias:false});
    if(!gl)return null;
    const prog=gl.createProgram();
    function shader(type,code){
      const sh=gl.createShader(type);gl.shaderSource(sh,'#version 300 es\n'+code);gl.compileShader(sh);
      if(!gl.getShaderParameter(sh,gl.COMPILE_STATUS))throw Error(gl.getShaderInfoLog(sh));
      gl.attachShader(prog,sh);gl.deleteShader(sh);
    }
    shader(gl.VERTEX_SHADER,`out vec2 uv;
      void main(){
        uv=vec2(float((gl_VertexID << 1) & 2),float(gl_VertexID & 2))*2.-1.;
        gl_Position=vec4(uv,0.,1.);
      }`);
    shader(gl.FRAGMENT_SHADER,`precision highp float;
      in vec2 uv;
      out vec4 outPixel;
      uniform sampler2D sphere;
      uniform vec4 pose;
      void main(){
        vec2 xy=uv*vec2(pose.w,1.)*tan(pose.z*.5);
        float co=cos(pose.y),si=sin(pose.y);
        vec3 v=normalize(vec3(xy.x,xy.y*co+si,co-xy.y*si));
        float u=(atan(v.x,v.z)+pose.x)/6.28318530718+.5;
        float t=.5-asin(clamp(v.y,-1.,1.))/3.14159265359;
        outPixel=texture(sphere,vec2(u,t));
      }`);
    gl.linkProgram(prog);
    if(!gl.getProgramParameter(prog,gl.LINK_STATUS))throw Error(gl.getProgramInfoLog(prog));
    gl.useProgram(prog);
    const loc=gl.getUniformLocation(prog,'pose');
    const tex=gl.createTexture();gl.bindTexture(gl.TEXTURE_2D,tex);
    gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_WRAP_S,gl.REPEAT);
    gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_WRAP_T,gl.CLAMP_TO_EDGE);
    gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_MIN_FILTER,gl.LINEAR);
    let prev=null;
    G.dispose(()=>{gl.deleteTexture(tex);gl.deleteProgram(prog);gl.getExtension('WEBGL_lose_context')?.loseContext()});
    return (img,yaw,pitch,fov)=>{
      if(prev!==img){
        if(img.width>gl.getParameter(gl.MAX_TEXTURE_SIZE))throw Error('texture size');
        gl.texImage2D(gl.TEXTURE_2D,0,gl.RGB,gl.RGB,gl.UNSIGNED_BYTE,img);prev=img;
      }
      gl.viewport(0,0,canvas.width,canvas.height);
      gl.uniform4f(loc,yaw,pitch,fov,canvas.width/canvas.height);gl.drawArrays(gl.TRIANGLES,0,3);
    };
  }
  function fallback(c){
    const ctx=c.getContext('2d');
    return (img,yaw,pitch,fov)=>{
      const h=c.height,w=c.width,scale=h*Math.PI/fov,span=scale*2;
      const start=w/2-((yaw/(Math.PI*2)+.5)%1+1)%1*span;
      const y=clamp(h/2-scale*(.5-pitch/Math.PI),h-scale,0);
      for(let j=-1;j<=1;j++)ctx.drawImage(img,start+j*span,y,span+1,scale);
    };
  }
  const rad=Math.PI/180;
  const plans=[['图书馆和倒影','lake',0,0,43],['长桥的尽头','bridgeeye',0,0,49],['桥拱下的水','white',0,-7,38]];
  G.camera=(start,mode='free',saved=null)=>{
    const s=G.s,task=mode==='task',read=mode==='read',plan=plans[G.visit(s)];
    const state=saved?{...saved}:{id:start,yaw:task?-.92:0,pitch:.02,fov:62,day:s.day,model:-1,side:2,close:false};
    const hasModel=()=>state.model>=0;
    const shotLabel=()=>atlas[state.id]+(hasModel()?' · 汐音':'');
    G.start('camera','lake',null);G.bar.hidden=true;
    scene.innerHTML=`<div class="camera">
      <header>${disc('back',read?'回到手账':task?'放下相机':'回地图','leave')}
      ${read?`<b>${shotLabel()}　·　${G.days[state.day][0]}</b>`:
        `<label>${icon('pin')}<select id="station" aria-label="机位">${Object.entries(atlas).map(([id,n])=>`<option value="${id}" ${id===state.id?'selected':''}>${n}</option>`).join('')}</select></label>`}
      ${disc('fullscreen','全屏','full')}</header>
      <div class="finder"><canvas id="view" width="1600" height="900"></canvas>
        <canvas id="pose" width="1600" height="900" aria-hidden="true"></canvas>
        <div id="grid" ${read?'hidden':''}><span></span></div>
        <div id="status">正在展开江安校区全景…</div>
        <div id="expos"></div></div>
      ${read?'':`<div class="shoot">
        <button id="inFrame">${icon('heart')}请汐音入镜</button>
        <button id="gesture" hidden>换动作</button><button id="side" hidden>换位置</button><button id="distance" hidden>靠近点</button>
      </div>`}
      <footer><div class="aim">${task?`<strong>汐音想看 · ${plan[0]}</strong><span id="objective"></span>`:read?'已收入手账':'拖动环顾 · 滚轮变焦'}</div>
      ${read?btn('','保存照片到电脑','id="download"','primary'):`<button id="shutter" disabled aria-label="拍照"></button><div class="lens">${disc('undo','正视前方','center')}<label for="zoom" id="fov">62°</label><input aria-label="调整焦距" type="range" id="zoom" min="26" max="85" value="${state.fov}"></div>`}</footer>
      <small class="credit">四川大学江安校区 · 模型全景　地图数据 © OpenStreetMap contributors　·　Poly Haven</small>
    </div>`;
    G.fullButton();
    let img,canvas=$('#view'),draw,target=false,version=0;
    const people=$('#pose'),ctx=people.getContext('2d'),signal=G.signal;
    let posing=false,revision=0;
    function ready(){(read?$('#download'):$('#shutter')).disabled=posing||!img}
    function print(quality){
      if(!hasModel())return canvas.toDataURL('image/jpeg',quality);
      const paper=document.createElement('canvas');paper.width=1600;paper.height=900;
      const ink=paper.getContext('2d');
      ink.drawImage(canvas,0,0);ink.drawImage(people,0,0);
      return paper.toDataURL('image/jpeg',quality);
    }
    async function portrait(){
      const rev=++revision;
      ctx.clearRect(0,0,1600,900);
      posing=hasModel();ready();
      if(!read){
        $('#inFrame').innerHTML=icon('heart')+(hasModel()?'只拍风景':'请汐音入镜');
        for(const id of ['#gesture','#side','#distance'])$(id).hidden=!hasModel();
        $('#distance').textContent=state.close?'退一点':'靠近点';
      }
      if(!posing)return;
      try{
        const sprite=await load(state.model<3?'xiyin':'mood');
        if(signal.aborted||rev!==revision)return;
        const slice=sprite.width/3,height=state.close?1370:980,width=height*2/3;
        ctx.save();ctx.shadowColor='#3a1a0e42';ctx.shadowOffsetX=7;ctx.shadowOffsetY=12;ctx.shadowBlur=24;
        ctx.drawImage(sprite,slice*(state.model%3),0,slice,sprite.height,[408,800,1192][state.side]-width/2,25,width,height);
        ctx.restore();
      }catch{
        if(signal.aborted||rev!==revision)return;
        state.model=-1;portrait();G.toast('汐音的立绘没有加载成功。请检查 campus 文件夹。');
      }
      posing=false;ready();
    }
    if(!read){
      $('#inFrame').onclick=()=>{state.model=hasModel()?-1:0;portrait()};
      $('#gesture').onclick=()=>{state.model=(state.model+1)%6;portrait()};
      $('#side').onclick=()=>{state.side=(state.side+1)%3;portrait()};
      $('#distance').onclick=()=>{state.close=!state.close;portrait()};
    }
    portrait();
    function useFallback(){
      const next=canvas.cloneNode();canvas.replaceWith(next);canvas=next;draw=fallback(canvas);
    }
    try{draw=projection(canvas)}catch{draw=null}
    if(!draw)useFallback();
    function refresh(){
      const {yaw,pitch,fov,id}=state;
      if(img)try{draw(img,yaw,pitch,fov*rad)}catch{useFallback();draw(img,yaw,pitch,fov*rad)}
      if(read)return;
      $('#zoom').value=fov;$('#fov').textContent=Math.round(fov)+'°';
      if(task){
        const dx=Math.atan2(Math.sin(plan[2]-yaw),Math.cos(plan[2]-yaw))/rad,dy=plan[3]-pitch/rad;
        target=!!img&&id===plan[1]&&Math.abs(dx)<13&&Math.abs(dy)<12&&Math.abs(plan[4]-fov)<=11;
        $('#grid').classList.toggle('focus',target);
        $('#objective').textContent=id!==plan[1]?'可换到「'+atlas[plan[1]]+'」':Math.abs(dx)>=13?(dx>0?'镜头朝右转 →':'← 镜头朝左转'):Math.abs(dy)>=12?(dy>0?'镜头抬高 ↑':'镜头压低 ↓'):!target?(plan[4]<fov?'拉近一点 · 减小角度':'退远一些 · 增大角度'):'对好了，按快门吧';
      }
    }
    async function station(id,reset){
      const seq=++version;img=null;state.id=id;
      if(reset)Object.assign(state,{yaw:0,pitch:0,fov:60});
      const loading=$('#status');loading.textContent='正在展开江安校区全景…';loading.hidden=false;
      if(!read)$('#shutter').disabled=true;
      try{
        const loaded=await load(id);
        if(seq!==version||!scene.contains(canvas))return;
        img=loaded;refresh();loading.hidden=true;ready();
      }catch{if(seq===version){loading.textContent='机位未能载入。可以换一处，或检查 campus 文件夹。';loading.hidden=false}}
    }
    function leave(){
      if(task)G.go('walk');
      else {G.render();if(read)G.journal('photos')}
    }
    G.back=leave;$('#leave').onclick=leave;
    station(state.id,false);
    if(read){
      $('#download').onclick=()=>{
        if(!img)return;
        const link=document.createElement('a');link.href=print(.96);
        link.download=`江安慢信-${G.days[state.day][0]}-${shotLabel()}.jpg`;link.click();
      };
      return;
    }
    $('#station').onchange=e=>station(e.target.value,true);
    $('#center').onclick=()=>{state.yaw=0;state.pitch=0;refresh()};
    $('#zoom').oninput=e=>{state.fov=+e.target.value;refresh()};
    let hold=null;
    const finder=$('.finder');
    finder.onpointerdown=e=>{finder.setPointerCapture(e.pointerId);hold=[e.clientX,e.clientY,state.yaw,state.pitch]};
    finder.onpointermove=e=>{
      if(!hold)return;
      const scale=rad*state.fov/finder.clientHeight;
      state.yaw=hold[2]+(hold[0]-e.clientX)*scale;
      state.pitch=clamp(hold[3]+(e.clientY-hold[1])*scale,-1.35,1.35);refresh();
    };
    finder.onlostpointercapture=()=>hold=null;
    on(finder,'wheel',e=>{e.preventDefault();state.fov=clamp(state.fov+Math.sign(e.deltaY)*3,26,85);refresh()},{passive:false});
    G.key=e=>{
      if(e.target.matches('select,input'))return;
      const {key}=e;
      if(key==='ArrowLeft')state.yaw-=.1;else if(key==='ArrowRight')state.yaw+=.1;
      else if(key==='ArrowUp')state.pitch=clamp(state.pitch+.07,-1.35,1.35);
      else if(key==='ArrowDown')state.pitch=clamp(state.pitch-.07,-1.35,1.35);
      else if(key===' '){e.preventDefault();$('#shutter').click();return}else return;
      e.preventDefault();refresh();
    };
    $('#shutter').onclick=()=>{
      if(!img||posing||G.box.open)return;
      G.fx('photo');$('#expos').animate([{opacity:.85},{opacity:0}],220);
      const shot={...state};
      G.show(`<div class="print"><img alt="刚拍下的${atlas[shot.id]}" src="${print(.86)}"><span>${shotLabel()}　·　${G.days[s.day][0]}</span></div>
        <p>${hasModel()?'「我一直在等你说三、二、一。原来已经拍好了呀。」':task?(target?'「就是这里！你怎么一下就找到了。」':'「这张像你的眼睛。也可以留下呀。」'):'收进这次散步的手账里。'}</p>
        <div class="actions">${btn('undo','再拍一张','id="again"')}${btn('check','留下这张','id="keep"','primary')}</div>`,'printsheet');
      $('#again').onclick=G.hide;
      $('#keep').onclick=()=>{
        G.hide();s.photos.push(shot);G.save();
        if(task)G.complete({good:target,title:hasModel()?atlas[state.id]+'的汐音':atlas[state.id]+'的底片',line:hasModel()?'照片也给我一张吧。我想看看，今天在你眼里我是什么样子。':target?'正是我想拍的那个角度。快让我看看！':'我大概不会选这个角度，但很喜欢你留的这一格。',memory:hasModel()?`在${atlas[shot.id]}，汐音把落在眼前的碎发拨到一旁。你按下了快门。`:`快门咔哒一声。你在${atlas[shot.id]}按下快门，取景角度是 ${Math.round(shot.fov)}°。`,photo:s.photos.length-1});
        else {G.render();G.toast('照片收进了手账，可以在那里查看和下载。')}
      };
    };
  };
  G.photo=id=>G.camera(id,'free');
  G.cameraTask=()=>G.camera(plans[G.visit(G.s)][1],'task');
})(JA);
