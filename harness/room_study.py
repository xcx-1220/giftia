"""Build an offline comparison from the original web illustration and the WebGL bust."""
from argparse import ArgumentParser
from pathlib import Path
from zlib import compress

HERE = Path(__file__).resolve().parent


def build():
    # Keep the original two test subjects independent of the live window artwork.
    source = HERE / "evaluation/room"
    svg = (source / "window-v16.svg").read_text(encoding="utf8")
    end = svg.index('<path d="M-40 520')
    body = svg[svg.index('<g class="sitter">'):end]
    canvas = ('<foreignObject width="500" height="640" id="gl-layer" style="display:none">'
              '<canvas xmlns="http://www.w3.org/1999/xhtml" width="500" height="640"></canvas></foreignObject>')
    scene = svg[:end]+canvas+svg[end:]
    css = (source / "window-v16.css").read_text(encoding="utf8")
    spatial = (source / "spatial.js").read_text(encoding="utf8")
    print("Additional compressed bytes ignoring common scenery, controls and runtime",
          len(compress(body.encode(), 9)), len(compress(spatial.encode(), 9)))
    template = """<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>汐音 · 窗边试样</title>
<style>__RULES__
* {box-sizing:border-box}
body {margin:0; padding:16px 12px 32px; font:15px/1.65 system-ui; color:#163f54; background:#f2f8fa}
main {max-width:500px; margin:auto}
#room {aspect-ratio:500/640; border-radius:22px; overflow:hidden; box-shadow:0 6px 24px #07475d1a}
#window-art {width:100%; height:100%; overflow:visible}
#room-drawing {z-index:0}
button {border:1px solid #1b6b80; font:inherit; font-size:14px; color:inherit; background:white;
        border-radius:18px; padding:5px 13px; cursor:pointer}
[aria-pressed=true] {background:#175b72; color:white}
header,nav {display:flex; align-items:center; flex-wrap:wrap; gap:7px; margin:0 0 10px}
h1 {font:600 19px serif; margin:0 auto 0 0}
p {font-size:13px; color:#4e6670}
nav {margin-top:14px}
output {font-variant-numeric:tabular-nums}
</style></head><body>
<main><header><h1>汐音在窗边</h1><button id="flat" aria-pressed="true">分层插画</button>
<button id="solid" aria-pressed="false">立体试样</button></header>
<aside id="room" class="window-seat" data-look="read" data-still="false">
<div class="view-sky"><i></i><b></b></div><div id="room-drawing">__ART__</div></aside>
<nav><button id="look">叫她一声</button><button id="light">昼夜</button>
<button id="pause">静止</button><button id="bench">测一段</button></nav>
<output id="score"></output>
<p>离线造型试样 · 同一扇窗，同一本书。切换后可以观察她抬头、低头和眨眼。
计时包含浏览器安排的画面更新，设备电量和系统负载会影响结果。这一页不联网、不录音，也不接触聊天。</p>
</main><script>__SCENE__
const id = k=>document.getElementById(k);
let renderer = null, state = 'flat', still = matchMedia('(prefers-reduced-motion: reduce)').matches;
let pose = 0, target = 0, previous = 0, frame = 0, initialized = null, tick = 0;
const room = id('room');
function animate(t) {
  const dt = Math.min(65,Math.max(0,t-previous));
  previous = t;
  if (!still) tick += dt;
  pose += (target-pose)*(still?1:Math.min(1,dt/130));
  if(state === 'solid' && renderer) window.work = renderer(tick/1000,pose);
  if(!still && state === 'solid') frame = requestAnimationFrame(animate);
}
function switchView(key) {
  const solid = key === 'solid';
  if(solid && !renderer) {
    const start = performance.now();
    renderer = spatial(document.querySelector('canvas'));
    if(!renderer) {id('score').textContent='此浏览器不支持立体试样，已保留插画。';return false}
    initialized = performance.now()-start;
  }
  state = key;
  cancelAnimationFrame(frame);
  document.querySelector('.sitter').style.display = solid?'none':'';
  id('gl-layer').style.display = solid?'':'none';
  room.dataset.still = String(still);
  id('pause').textContent = still?'继续':'静止';
  id('solid').setAttribute('aria-pressed',solid);
  id('flat').setAttribute('aria-pressed',!solid);
  if(solid)animate(performance.now());
  return true;
}
function look() {
  target = 1-target;
  room.dataset.look=target?'listen':'read';
  id('look').textContent=target?'继续读书':'叫她一声';
  if(still) switchView(state);
}
for(const key of ['solid','flat'])id(key).onclick=()=>switchView(key);
id('light').onclick=()=>room.dataset.dusk=String(room.dataset.dusk!=='true');
id('look').onclick=look;
id('pause').onclick=()=>{still=!still;switchView(state)};
switchView('flat');
window.runStudy=async (frames=120)=>{
  const list = [];
  const next = ()=>new Promise(ok=>requestAnimationFrame(ok));
  if (still) return {paused:true};
  for(const key of ['flat','solid','solid','flat']) {
    if(!switchView(key))return {webgl:false};
    for(let n=0;n<10;n++)await next();
    let t = await next();
    const delays = [];
    for(let n=0;n<frames;n++){
      if(n===0 || n===Math.floor(frames/2)) look();
      const now = await next();
      delays.push(now-t);
      t=now;
    }
    delays.sort((a,b)=>a-b);
    list.push({key, frames, median:+delays[frames>>1].toFixed(2), p95:+delays[Math.ceil(frames*.95)-1].toFixed(2),
      over33:delays.filter(x=>x>33.5).length});
  }
  return {list, work:window.work, setupMs:+initialized.toFixed(2), ratio:devicePixelRatio};
};
id('bench').onclick=async()=>{
  const buttons=[...document.querySelectorAll('button')];
  buttons.forEach(b=>b.disabled=true);
  id('score').textContent='请保留这个窗口，正在交替计时…';
  try {
    const result=await runStudy();
    id('score').textContent=result.paused?'静止模式下不测动画。':!result.list?'当前环境无法完成立体对照。':
      result.list.map(s=>(s.key==='flat'?'插画':'立体')+' '+s.p95+' 毫秒').join(' · ')+'（每帧第 95 百分位）';
  } finally {buttons.forEach(b=>b.disabled=false)}
};
</script></body></html>"""
    return template.replace("__ART__", scene).replace("__RULES__", css).replace("__SCENE__", spatial)


if __name__ == "__main__":
    arg = ArgumentParser(description=__doc__)
    arg.add_argument("--output", type=Path, default=HERE.parent/"output/playwright/window-study.html")
    path = arg.parse_args().output
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(build(), encoding="utf8")
