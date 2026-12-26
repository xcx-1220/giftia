// node harness/verify_twelfth_pose.js [--geometry]
// Independent hand/prop study. The units follow the 1254-unit window drawing.
// No photographs, textures, SDK, account, application state or network.
'use strict';
const {inBrowser} = require('./verify_eighth_browser');

// Coordinates: the desk is y=0, +y points up, +z towards the partner. Each
// cover has an orthonormal frame (across, up the spine, out of the cover).
// The grip is reduced to a wrist and one three-link finger on either side.
// This does not model the other fingers, sleeves, face or whole body.
function gripStudy(){
  const rad=degrees=>degrees*Math.PI/180;
  const {sin,cos,hypot,min,max,abs}=Math;
  const W=348,H=330,R=8;
  const sum=(a,b,s=1)=>a.map((x,i)=>x+b[i]*s);
  const distance=(a,b)=>hypot(...sum(a,b,-1));
  function smooth(x){
    const t=min(1,max(0,x));
    return t*t*(3-2*t);
  }
  const round=x=>Math.round(x*100)/100;
  function pose(degrees,fixed=false){
    const theta=rad(degrees),fold=rad(28*(90-degrees)/68);
    const turn=fixed ? 0 : rad(80)*smooth((degrees-35)/42);
    const foot=[0,R,0],up=[0,cos(theta),sin(theta)];
    const hands=[];
    for(const side of [-1,1]){
      const across=[side*cos(fold),sin(fold)*sin(theta),-sin(fold)*cos(theta)];
      const normal=[side*sin(fold),-cos(fold)*sin(theta),cos(fold)*cos(theta)];
      const place=(s,t,h)=>sum(sum(sum(foot,across,s),up,t),normal,h);
      // Swivel about the last joint once there is no room beneath the edge.
      // All bones keep their length and the last pad stays on the same leaf.
      const curl=(s,t,h)=>[W+4+s*cos(turn)+h*sin(turn),H-13+t,-12+h*cos(turn)-s*sin(turn)];
      const joints=[curl(33,-116,-14),curl(9,-55,20),curl(20,-21,5),curl(0,0,0),[W-20,H-11,-12]];
      hands.push({side,place,joints,points:joints.map(j=>place(...j)),radii:[11,7,6,4,4]});
    }
    return {foot,top:sum(foot,up,H),hands,degrees,turn:turn*180/Math.PI};
  }
  const clearance=rig=>min(...rig.hands.flatMap(h=>h.points.map((p,i)=>p[1]-h.radii[i])));
  const measure=rig=>{
    const hand=rig.hands[0],wrist=hand.points[0],pad=hand.points.at(-1);
    const home=pose(22).hands[0];
    const front=p=>[730+p[0],1158-p[1]*cos(rad(8.5))+p[2]*sin(rad(8.5))];
    return {pitch:round(rig.degrees),regrip:round(rig.turn),minFingerY:round(clearance(rig)),
      lockedMinFingerY:round(clearance(pose(rig.degrees,true))),
      projectedSpineTop:front(rig.top).map(round),projectedWristShift:round(distance(front(home.points[0]),front(wrist))),
      wristTravel:round(distance(home.points[0],wrist)),padTravel:round(distance(home.points.at(-1),pad))};
  };
  function sweep(){
    const reference=pose(22).hands[0].points;
    const lengths=reference.slice(1).map((p,i)=>distance(p,reference[i]));
    let minTable=Infinity,minFinger=Infinity,minLeaf=Infinity,boneError=0,padError=0,collisionAt;
    for(let tick=0;tick<=240;tick++){
      const degrees=22+68*tick/240,rig=pose(degrees);
      minFinger=min(minFinger,clearance(rig));
      if(!collisionAt && clearance(pose(degrees,true))<0)collisionAt=degrees;
      for(const hand of rig.hands){
        const {place,points,joints,radii}=hand;
        // The low point of a planar leaf is a corner. For round joints and
        // tapered straight bones the minimum height is at an endpoint.
        minTable=min(minTable,rig.foot[1]-R);
        for(const x of [R,W])for(const y of [0,H])for(const z of [-R,R]){
          minTable=min(minTable,place(x,y,z)[1]);
        }
        padError=max(padError,abs(distance(points.at(-1),place(W-20,H-11,-R))-radii.at(-1)));
        for(let bone=0;bone<lengths.length;bone++){
          boneError=max(boneError,abs(distance(points[bone],points[bone+1])-lengths[bone]));
          const a=joints[bone],delta=sum(joints[bone+1],a,-1);
          // Sample centreline clearance in the cover's own coordinates.
          // This is a finite check, not a general collision solver.
          for(let i=0;i<=24;i++){
            const t=i/24,[x,y,z]=sum(a,delta,t),r=radii[bone]+t*(radii[bone+1]-radii[bone]);
            const d=hypot(max(0,R-x,x-W),max(0,-y,y-H),max(0,abs(z)-R));
            minLeaf=min(minLeaf,d-r);
          }
        }
      }
    }
    if(min(minTable,minFinger,minLeaf)<-1e-6 || max(boneError,padError)>1e-6 || !collisionAt){
      throw Error(JSON.stringify({minTable,minFinger,minLeaf,boneError,padError,collisionAt}));
    }
    return {frames:241,handSamplesPerBone:25,bookDesk:round(minTable),fingerDesk:round(minFinger),
      fingerLeaf:round(minLeaf),maxBoneError:round(boneError),maxPadError:round(padError),
      fixedGripFirstCollision:round(collisionAt),steps:[22,35,58,90].map(d=>measure(pose(d)))};
  }
  return {pose,measure,sweep,W,H,R,sum};
}
module.exports={gripStudy};

// This is an orthographic WebGL depth test. Each view uses exactly the same
// vertices. The second camera makes out-of-plane movement visible.
function tableView(study){
  const {W,H,R,pose,measure,sum}=study;
  const get=id=>document.getElementById(id);
  const canvas=get('view');
  const gl=canvas.getContext('webgl2',{alpha:false,antialias:true,preserveDrawingBuffer:true});
  if(!gl)throw Error('WebGL2 unavailable');
  const program=gl.createProgram();
  const shader=(kind,source)=>{
    const part=gl.createShader(kind);
    gl.shaderSource(part,source);gl.compileShader(part);
    if(!gl.getShaderParameter(part,gl.COMPILE_STATUS))throw Error(gl.getShaderInfoLog(part));
    gl.attachShader(program,part);
  };
  shader(gl.VERTEX_SHADER,`#version 300 es
    layout(location=0) in vec3 pos;
    layout(location=1) in vec3 tone;
    uniform vec3 right,up,look;
    out vec3 paint;
    void main(){
      vec3 p=pos-vec3(0.,164.,100.);
      gl_Position=vec4(dot(right,p)/480.,dot(up,p)/280.,-dot(look,p)/1000.,1.);
      paint=tone;
    }`);
  shader(gl.FRAGMENT_SHADER,`#version 300 es
    precision highp float;
    in vec3 paint;
    out vec4 pixel;
    void main(){pixel=vec4(paint,1.);}`);
  gl.linkProgram(program);
  if(!gl.getProgramParameter(program,gl.LINK_STATUS))throw Error(gl.getProgramInfoLog(program));
  gl.useProgram(program);
  gl.bindBuffer(gl.ARRAY_BUFFER,gl.createBuffer());
  for(let i=0;i<2;i++){
    gl.enableVertexAttribArray(i);
    gl.vertexAttribPointer(i,3,gl.FLOAT,false,24,i*12);
  }
  gl.enable(gl.DEPTH_TEST);
  gl.clearColor(.062,.151,.21,1);
  const mesh=[];
  const unit=v=>{
    const length=Math.hypot(...v);
    return v.map(n=>n/length);
  };
  const cross=([x,y,z],[a,b,c])=>[y*c-z*b,z*a-x*c,x*b-y*a];
  const palette={};
  function triangle(a,b,c,ink){
    const n=unit(cross(sum(b,a,-1),sum(c,a,-1)));
    const brightness=.74+.34*Math.abs(-.48*n[0]+.79*n[1]+.37*n[2]);
    const rgb=palette[ink]??=ink.match(/../g).map(pair=>parseInt(pair,16)/255);
    const paint=rgb.map(channel=>channel*brightness);
    for(const p of [a,b,c])mesh.push(...p,...paint);
  }
  function panel(a,b,c,d,ink){
    triangle(a,b,c,ink);triangle(a,c,d,ink);
  }
  function tube(a,b,r,s,ink){
    const axis=unit(sum(b,a,-1));
    const i=unit(cross(axis,Math.abs(axis[0])<.8?[1,0,0]:[0,1,0])),j=cross(axis,i);
    const around=(p,size,k)=>{
      const alpha=2*Math.PI*k/16;
      return sum(sum(p,i,Math.cos(alpha)*size),j,Math.sin(alpha)*size);
    };
    for(let k=0;k<16;k++){
      panel(around(a,r,k),around(a,r,k+1),around(b,s,k+1),around(b,s,k),ink);
    }
  }
  function sphere(center,r,ink){
    const point=(i,j)=>{
      const a=Math.PI*i/10,b=Math.PI*j/8;
      return sum(center,[Math.sin(a)*Math.cos(b),Math.cos(a),Math.sin(a)*Math.sin(b)],r);
    };
    for(let i=0;i<10;i++)for(let j=0;j<16;j++){
      const a=point(i,j),b=point(i+1,j),c=point(i+1,j+1),d=point(i,j+1);
      if(i<9)triangle(a,b,c,ink);
      if(i)triangle(a,c,d,ink);
    }
  }
  function draw(degrees){
    mesh.length=0;
    const rig=pose(degrees);
    // Horizontal table and rulers, all at or below the base plane.
    panel([-900,-1,-600],[-900,-1,740],[900,-1,740],[900,-1,-600],'27475a');
    for(let n=-800;n<=800;n+=80){
      panel([n,0,-600],[n,0,740],[n+1,0,740],[n+1,0,-600],'426471');
      if(n>=-600 && n<740)panel([-900,0,n],[900,0,n],[900,0,n+1],[-900,0,n+1],'426471');
    }
    tube(rig.foot,rig.top,R,R,'bd895c');
    for(const point of [rig.foot,rig.top])sphere(point,R,'e6a569');
    for(const {place:p,points,radii} of rig.hands){
      const surface=(x,y,w,h,z,c)=>panel(p(x,y,z),p(w,y,z),p(w,h,z),p(x,h,z),c);
      // Split coplanar strips so paint never protrudes into a contact plane.
      const stripe=(y,end,z,ink,border,margin)=>{
        surface(R,y,R+margin,end,z,ink);
        surface(R+margin,y,W-margin,end,z,border);
        surface(W-margin,y,W,end,z,ink);
      };
      for(const y of [0,H-17]){
        const lower=y?H-14:0;
        surface(R,lower,W,lower+14,R,'26647a');
        const edge=y||14;
        stripe(edge,edge+3,R,'26647a','d09a60',14);
      }
      for(const x of [R,W-17]){
        const side=x===R?x:W-14,line=x===R?x+14:x;
        surface(side,17,side+14,H-17,R,'26647a');
        surface(line,17,line+3,H-17,R,'d09a60');
      }
      surface(R+17,17,W-17,H-17,R,'26647a');
      let cursor=0;
      for(let t=31;t<H-26;t+=17){
        surface(R,cursor,W,t,-R,'fff2d6');
        stripe(t,t+1.4,-R,'fff2d6','cbb395',32);
        cursor=t+1.4;
      }
      surface(R,cursor,W,H,-R,'fff2d6');
      for(const at of [0,H])panel(p(R,at,-R),p(W,at,-R),p(W,at,R),p(R,at,R),'f2c597');
      for(const edge of [R,W])panel(p(edge,0,-R),p(edge,H,-R),p(edge,H,R),p(edge,0,R),'d8ad88');
      for(let i=0;i<points.length;i++){
        sphere(points[i],radii[i],i===4?'fff4d4':'ffd7a3');
        if(i)tube(points[i-1],points[i],radii[i-1]*.82,radii[i]*.82,'ff885a');
      }
    }
    gl.bufferData(gl.ARRAY_BUFFER,new Float32Array(mesh),gl.DYNAMIC_DRAW);
    gl.clear(gl.COLOR_BUFFER_BIT|gl.DEPTH_BUFFER_BIT);
    const camera=(x,yaw,elevation,scale)=>{
      const a=yaw*Math.PI/180,b=elevation*Math.PI/180;
      const right=[Math.cos(a),0,-Math.sin(a)];
      const look=[Math.cos(b)*Math.sin(a),Math.sin(b),Math.cos(b)*Math.cos(a)];
      const up=cross(look,right);
      for(const [key,v] of Object.entries({right,look,up})){
        gl.uniform3fv(gl.getUniformLocation(program,key),v.map(n=>n*scale));
      }
      gl.viewport(x,0,960,560);gl.drawArrays(gl.TRIANGLES,0,mesh.length/6);
    };
    camera(0,0,8.5,1);camera(960,-70,24,.76);
    get('pitch').value=degrees;
    const m=measure(rig);
    get('angle').textContent=m.pitch+'°';
    get('joint').textContent=m.regrip+'°';
    get('shift').textContent=m.projectedWristShift;
    get('risk').textContent=m.lockedMinFingerY;
    get('risk').classList.toggle('warning',m.lockedMinFingerY<0);
    for(const b of document.querySelectorAll('button'))b.setAttribute('aria-pressed',Number(b.value)===degrees);
    document.documentElement.dataset.pitch=degrees;
    if(gl.getError()!==gl.NO_ERROR || !mesh.every(Number.isFinite))throw Error('bad geometry');
  }
  get('pitch').oninput=e=>draw(Number(e.target.value));
  for(const button of document.querySelectorAll('button'))button.onclick=()=>draw(Number(button.value));
  draw(22);
}

function pageMarkup(){
  return `<!doctype html><html lang="zh-CN"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'">
<title>书脊与指尖 · 汐音窗边动作试样</title>
<style>
  *{box-sizing:border-box}body{margin:0;background:#f5f2ec;color:#153850;font:15px/1.6 system-ui}
  main{margin:auto;padding:27px 34px 23px;max-width:1060px}
  header,nav,dl,.views{display:flex;align-items:center;gap:12px}
  header,.views{justify-content:space-between}
  h1{font:600 28px/1.3 serif;margin:0}header small{letter-spacing:.14em;color:#34606e}
  .study{border-radius:15px;overflow:hidden;background:#102736;color:#e7eee9;margin:22px 0}
  .views{padding:15px 21px 0;gap:0;letter-spacing:.07em;font-size:14px}
  .views div{width:50%}.views div+div{padding-left:22px}
  canvas{display:block;width:100%}.layer{position:relative}.layer:after{content:"";position:absolute;inset:-22px auto 0 50%;width:1px;background:#abc4bd33}
  button{padding:8px 13px;min-height:44px;font:inherit;cursor:pointer;border:1px solid #6f9898;background:transparent;color:#154e56;border-radius:9px}
  button[aria-pressed=true]{background:#146375;color:white;border-color:#146375}
  input{flex:1;min-width:0;accent-color:#156275}dl{padding:20px 1px 10px;margin:20px 0 0;border-top:1px solid #c4d3d1}
  dl div{flex:1}dt,p{font-size:13px;color:#4d656a}dd{font:600 23px/1.6 system-ui;margin:0;font-variant-numeric:tabular-nums}
  dd.warning{color:#b83e23}p{margin:2px 0}strong{font-weight:600}nav{flex-wrap:wrap}
  @media(max-width:650px){main{padding:16px}nav input{flex-basis:100%}dl{flex-wrap:wrap}dl div{flex-basis:43%}button{font-size:13px;padding:6px}.views{padding:8px 6px 0;font-size:12px}}
</style>
<main><header><h1>书脊与指尖</h1><small>汐音 · 窗边动作试样</small></header>
<section class="study"><div class="views"><div>正面 · 书的高度</div><div>侧面 · 指节与桌面</div></div>
<div class="layer"><canvas id="view" width="1920" height="560" aria-label="同一本书和左右两侧的食指关节，从正面和侧面观察"></canvas></div></section>
<nav><button value="22">捧书</button><button value="35">放低一些</button><button value="58">换握</button><button value="90">平放</button>
<input id="pitch" type="range" min="22" max="90" value="22" aria-label="书脊偏离竖直方向的角度"></nav>
<dl role="status"><div><dt>书脊倾角</dt><dd id="angle"></dd></div><div><dt>换握转角</dt><dd id="joint"></dd></div>
<div><dt>正面腕部位移</dt><dd id="shift"></dd></div><div><dt>原握法下指节距桌面</dt><dd id="risk"></dd></div></dl>
<p>以窗边原画的坐标计量。负数表示如果一直沿用最初的握法，指节会穿过桌面。</p>
<p>每侧只画一根食指和腕部。用来检查关节长度、纸面接触和桌面遮挡，完整的手臂、衣袖与身体尚未建模。</p>
</main><script>(${tableView.toString()})((${gripStudy.toString()})());</script></html>`;
}
const browser=async page=>{
  const base='__ORIGIN__',errors=[];
  const c=await page.context().browser().newContext({viewport:{width:1040,height:750},deviceScaleFactor:1,serviceWorkers:'block'});
  try{
    const p=await c.newPage();
    p.on('pageerror',error=>errors.push(error.message));
    await c.route('**/*',route=>route.request().url()===base+'/study'?
      route.fulfill({path:'pose.html',contentType:'text/html'}):route.abort());
    await p.goto(base+'/study');
    const steps=[];
    for(const d of [22,35,58,90,35,22]){
      await p.locator('button[value="'+d+'"]').click();
      if(errors.length)throw Error(errors[0]);
      const step=await p.evaluate(()=>({degrees:Number(document.documentElement.dataset.pitch),
        warning:document.getElementById('risk').classList.contains('warning')}));
      if(step.degrees!==d || step.warning!==(d===90))throw Error('unexpected posture');
      if(steps.length<4)await p.locator('main').screenshot({path:'pose-'+d+'.png'});
      steps.push(step);
    }
    return {status:'PASS',geometry:__GEOMETRY__,steps};
  }finally{await c.close();}
};
if(require.main===module){
  const geometry=gripStudy().sweep();
  if(process.argv.includes('--geometry')){
    console.log(JSON.stringify({status:'PASS',geometry}));
    return;
  }
  const fs=require('node:fs'),path=require('node:path');
  const folder=path.resolve(__dirname,'../output/playwright/twelfth-pose');
  fs.mkdirSync(folder,{recursive:true});
  fs.writeFileSync(path.join(folder,'pose.html'),pageMarkup());
  inBrowser(browser.toString().replace('__GEOMETRY__',()=>JSON.stringify(geometry)),'twelfth-pose')
    .catch(error=>{console.error(error.stdout||error.message);process.exitCode=1;});
}
