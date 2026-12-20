// Independent graphics study, never shipped as a website asset. Layer the same window and desk
// around a small original 3D bust. All coordinates are in the 500 x 640 illustration's units.
function spatial(canvas) {
  const gl = canvas.getContext('webgl2', {antialias: true, alpha: true, powerPreference: 'low-power'});
  if (!gl) return null;
  function shader(kind, source) {
    const s = gl.createShader(kind);
    gl.shaderSource(s, '#version 300 es\n'+source);
    gl.compileShader(s);
    if (!gl.getShaderParameter(s, gl.COMPILE_STATUS)) throw Error(gl.getShaderInfoLog(s));
    return s;
  }
  const program = gl.createProgram();
  gl.attachShader(program, shader(gl.VERTEX_SHADER, `
    layout(location=0) in vec3 point;
    uniform vec3 center, size;
    uniform mat3 pivot, roll;
    uniform vec2 drift;
    out vec3 normal;
    void main() {
      vec3 v = center+roll*(point*size);
      v = pivot*(v-vec3(250.,291.,0.))+vec3(250.,291.,0.);
      normal = pivot*roll*(point/size);
      vec2 plane = v.xy+drift;
      gl_Position = vec4(plane.x/250.-1.,1.-plane.y/320.,-v.z/320.,1.);
    }
  `));
  gl.attachShader(program, shader(gl.FRAGMENT_SHADER, `
    precision highp float;
    in vec3 normal;
    uniform vec3 tone;
    out vec4 pixel;
    void main() {
      vec3 n = normalize(normal);
      float light = max(0., dot(n,normalize(vec3(-0.56,-.79,1.25))));
      float rim = 1.-smoothstep(0.,.17,n.z);
      vec3 shade = mix(vec3(.69,.66,.78),vec3(1.05,1.01,.98),smoothstep(0.,.86,light));
      pixel = vec4(mix(tone*shade+vec3(.04,.031,.02)*pow(light,8.),tone*.47,rim*.75),1.);
    }
  `));
  gl.linkProgram(program);
  if (!gl.getProgramParameter(program,gl.LINK_STATUS)) throw Error(gl.getProgramInfoLog(program));
  gl.useProgram(program);
  const U = Object.fromEntries(['center','size','roll','pivot','tone','drift']
    .map(key=>[key,gl.getUniformLocation(program,key)]));
  const {sin, cos, PI} = Math;
  const shape = [], indices = [];
  const wide = 24, high = 16;
  for(let y=0;y<=high;y++){
    const t = PI*y/high;
    for(let x=0;x<=wide;x++){
      const a = PI*2*x/wide;
      shape.push(sin(t)*cos(a),cos(t),sin(t)*sin(a));
      if(y>=high || x>=wide)continue;
      const i = y*(wide+1)+x;
      indices.push(i,i+1,i+wide+1,i+1,i+wide+2,i+wide+1);
    }
  }
  const upload = (target, data) => {
    const buf = gl.createBuffer();
    gl.bindBuffer(target,buf);
    gl.bufferData(target,data,gl.STATIC_DRAW);
  };
  upload(gl.ARRAY_BUFFER,new Float32Array(shape));
  upload(gl.ELEMENT_ARRAY_BUFFER,new Uint16Array(indices));
  gl.enableVertexAttribArray(0);
  gl.vertexAttribPointer(0,3,gl.FLOAT,false,0,0);
  gl.enable(gl.DEPTH_TEST);
  const I = [1,0,0,0,1,0,0,0,1], palette = {};
  let draws = 0;
  function part(color, x,y,z, a,b,c, angle=0) {
    const col = palette[color] ||= color.match(/../g).map(token=>parseInt(token,16)/255);
    gl.uniform3fv(U.tone,col);
    gl.uniform3f(U.center,x,y,z);
    gl.uniform3f(U.size,a,b,c);
    gl.uniformMatrix3fv(U.roll,false,angle?[cos(angle),sin(angle),0,-sin(angle),cos(angle),0,0,0,1]:I);
    gl.drawElements(gl.TRIANGLES,indices.length,gl.UNSIGNED_SHORT,0);
    draws++;
  }
  const cream = 'fff1d9', skin = 'ffe0c7', hair = 'eae0e4', pearl = 'fff9ed',
    shadow = 'b5b4cf', ribbon = '14667a', gold = 'fcc470', coat = '213953', liner = '4a2837';
  function draw(t,face) {
    if (gl.isContextLost()) return null;
    gl.clear(gl.COLOR_BUFFER_BIT|gl.DEPTH_BUFFER_BIT);
    draws = 0;
    const breath = sin(t*1.36)*1.6;
    gl.uniformMatrix3fv(U.pivot,false,I);
    gl.uniform2f(U.drift,0,breath);
    part(cream,250,479,0,140,114,77);
    part(skin,250,362,10,38,61,34);
    for(const side of [-1,1]){
      const x = 250+side*87;
      part(cream,x+side*24,464,0,53,76,55,-side*.37);
      part(coat,250+side*61,398,35,72,30,31,-side*.36);
      part(cream,250+side*61,403,58,63,3,14,-side*.37);
      part(ribbon,250+side*25,441,77,32,18,14,-side*.55);
    }
    part(gold,250,433,93,12,12,12);
    const yaw = -.14*face + .018*sin(t*.54);
    const pitch = -.10+.16*face;
    gl.uniform2f(U.drift,0,breath+5-8*face);
    gl.uniformMatrix3fv(U.pivot,false,[cos(yaw),0,-sin(yaw),sin(yaw)*sin(pitch),cos(pitch),
      cos(yaw)*sin(pitch),sin(yaw)*cos(pitch),-sin(pitch),cos(yaw)*cos(pitch)]);
    part(shadow,250,254,-43,155,152,100);
    part(skin,250,264,8,126,115,113);
    for(const side of [-1,1]){
      const at = v=>250+side*v;
      part(skin,at(124),287,22,19,29,14);
      part(hair,at(138),435,-78,37,95,36,-side*(.25+.04*sin(t)));
      part(ribbon,at(143),366,-23,41,15,33,side*.46);
      part(ribbon,at(143),373,-23,22,32,26,side*.56);
      part(gold,at(143),364,12,10,10,10);
      part(hair,at(128),258,6,36,112,73,side*.11);
      part(hair,at(82),166,35,66,82,75,-side*.87);
      part(hair,at(39),160,59,46,78,55,-side*.68);
      part(pearl,at(78),149,103,18,3.8,5,side*.57);
      part('f8b9ab',at(77),309,85,21,8,5);
      const blink = 1-.96*Math.pow(Math.max(0,cos(t*1.5-2)),160);
      const y = 273, x = at(53), offset = (1-face)*6;
      part(liner,x,y-4*blink,107,30,29*blink,9,-side*.09);
      part('fffbf7',x,y+2*blink,110,28,26*blink,10);
      part('92464e',x-1,y+offset*blink,118,19,23*blink,6);
      part('f4a571',x-1,y+(14+offset)*blink,121,15,8*blink,4);
      part(liner,x-1,y+(offset-4)*blink,124,13,17*blink,4);
      if(blink>.35) {
        part('ffffff',x-8,y+(offset-12)*blink,130,6,6*blink,3);
        part(cream,x+9,y+(offset+8)*blink,129,3.5,3.5*blink,3);
      }
      part('966b64',x,233-face*3,104,25,3,5,side*.06);
      part('a35253',at(7),330,103,9,2.2,5,-side*.32);
    }
    part('e0a291',249,308,116,2,3,3.1,-.5);
    part(hair,248,160,35,96,81,54);
    part(hair,248,167,90,28,76,41,.33);
    part(pearl,235,134,127,4,16,4,.57);
    part(gold,120,250,81,9,19,9,-.18);
    part(gold,130,309,67,8,13,7);
    part(cream,132,308,72,5,7,5);
    return {draws, triangles:draws*indices.length/3};
  }
  return draw;
}
