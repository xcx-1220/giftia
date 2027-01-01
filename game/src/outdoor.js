'use strict';
((G)=>{
  const {$,btn,icon,item,clamp}=G;
  G.games.bridge=(v,el,info,hint)=>{
    const needed=5+v;
    info('移动鼠标、手指或按左右键移动书本，接住 '+needed+' 片银杏。错过的叶子会随风再来。');
    el.innerHTML=`<div class="catchfield"><div class="score">${item(0)}<b>0 / ${needed}</b></div>
      <div class="fall"></div><div class="catcher">${item(3)}</div><div class="cue">${btn('wind','等风来','id="begin"','primary')}</div></div>`;
    const field=$('.catchfield'),book=$('.catcher'),width=G.prefs.assist?.36:.22;
    book.style.width=(width*100)+'%';
    let playing=false,x=.5,target=x,t=0,next=0,leaves=[],counter=0,miss=0,facing=0,spawned=0;
    function aim(e){const r=field.getBoundingClientRect();target=clamp((e.clientX-r.left)/r.width,.06,.94)}
    field.onpointermove=aim;
    field.onpointerdown=e=>{if(e.target.closest('button'))return;aim(e);field.setPointerCapture(e.pointerId)};
    $('#begin').onclick=()=>{playing=true;$('.cue').remove();hint('她帮你按着书页。')};
    G.key=e=>{
      if(e.key==='ArrowLeft'||e.key==='a')facing=-1;
      if(e.key==='ArrowRight'||e.key==='d')facing=1;
    };
    G.on(window,'keyup',e=>{if(['ArrowLeft','ArrowRight','a','d'].includes(e.key))facing=0});
    G.on(window,'blur',()=>facing=0);
    function drop(){
      const leaf=document.createElement('div');
      leaf.innerHTML='<svg viewBox="0 0 46 44"><path d="M23 30Q-7 19 5 9L10 6L13 8L14 4Q21 0 22 13Q25 1 33 5L35 9L39 8Q51 16 24 30Q22 36 30 41" fill="#ffcc44" stroke="#995522" stroke-width="1.1"/><path d="M12 12L23 29L33 12M23 29L19 10M24 29L28 10" stroke="#e89228" fill="none"/></svg>';
      $('.fall').append(leaf);
      const seq=[.5,.29,.56,.76,.35,.17,.54,.85,.42,.64,.3];
      leaves.push({el:leaf,x:seq[spawned++%seq.length],y:-.06,phase:t*3});
    }
    G.loop(dt=>{
      if(!playing)return;
      t+=dt;
      if(facing)target=clamp(target+dt*facing*.85,.06,.94);
      x+=(target-x)*Math.min(1,dt*16);book.style.left=x*100+'%';
      if(t>=next){drop();next=t+1.05-v*.08}
      for(const p of [...leaves]){
        p.y+=dt*(.31+v*.04)*(G.prefs.assist?.74:1);
        const u=p.x+Math.sin(3*t+p.phase)*(.05+v*.019);
        p.el.style.cssText=`left:${u*100}%;top:${p.y*100}%;transform:translate(-50%,-50%) rotate(${Math.sin(t*3+p.phase)*42}deg)`;
        const caught=p.y>=.77&&p.y<.935&&Math.abs(x-u)<width*.5+.025;
        if(caught||p.y>1.07){
          p.el.remove();leaves.splice(leaves.indexOf(p),1);
          if(!caught){miss++;hint('「不急，等下一片。」');continue}
          G.fx('leaf');counter++;
          $('.score b').textContent=counter+' / '+needed;
          book.animate([{bottom:'-6%'},{bottom:'-9%'},{bottom:'-6%'}],220);
          hint(counter%2?'「这一片像小扇子。」':'「嘿，接到了！」');
          if(counter>=needed){
            playing=false;
            G.complete({title:needed+' 片银杏',memory:`一共接住了 ${needed} 片银杏，${miss?'还有 '+miss+' 片飞回了风里。':'连最小的那片也没漏掉。'}`,line:miss?'这片在空中转了好几圈，我还以为它不会落下来了。':'你刚才一片都没漏！咦，书里还有一片去年的。',good:true});
            return;
          }
        }
      }
    });
  };
  G.games.play=(v,el,info,hint)=>{
    const aim=4+v;
    info(`看白球落进右边的圆圈时点「接球」或按空格。和汐音合力回球 ${aim} 次，不用连续。`);
    const bat=`<g stroke="#533d34" stroke-width="5" stroke-linecap="round"><path d="M0 0V-45"/><ellipse rx="22" ry="28" cy="-63" fill="url(#mesh)" stroke="#fcf0c9"/><path d="M0 0v-19" stroke="#c76445" stroke-width="8"/></g>`;
    el.innerHTML=`<div class="rally">
      <svg viewBox="0 0 720 340" aria-label="左边是汐音，右边是你"><defs>
        <pattern id="mesh" width="6" height="6" patternUnits="userSpaceOnUse"><path d="M0 6V0H6" stroke="#fff9e8" fill="#36747066"/></pattern>
        </defs>
        <path d="M18 298H702M30 242H690M45 242L22 298M675 242L697 298" fill="none" stroke="#fffff4bd" stroke-width="4"/>
        <path d="M353 275V159M365 275V159" stroke="#273e42" stroke-width="6"/>
        <path d="M345 159H373V234H345Z" fill="url(#mesh)" stroke="#fff" stroke-width="2"/>
        <circle id="zone" cx="608" cy="215" r="48" stroke="#fffbe2" stroke-width="3" stroke-dasharray="5 5" fill="#ffcb4266"/>
        <g id="leftbat" transform="translate(82,260) rotate(27)">${bat}</g>
        <g id="rightbat" transform="translate(646,265) rotate(-30)">${bat}</g>
        <g id="ball"><path d="M0 1L-38-14V14L0 2Z" stroke="#987144" stroke-width="1.3" fill="#fffadc"/><path d="M-33-12L-32 12M-34-5L-7 0L-34 5" fill="none" stroke="#b8a16d" stroke-width="1.5"/><circle r="8" fill="#fff" stroke="#ee754e" stroke-width="3"/></g>
      </svg><div class="score">${item(6)}<b>0 / ${aim}</b></div></div>
      <div class="actions">${btn('play','请她发球','id="hit"','primary')}</div>`;
    let phase='ready',time=0,scored=0,miss=0,swing=0;
    const hit=$('#hit'),ball=$('#ball'),zone=$('#zone');
    const tolerance=()=>G.prefs.assist||miss>=3?.22:.105;
    const paint=(x,y,r)=>ball.setAttribute('transform',`translate(${x},${y}) rotate(${r})`);
    paint(112,204,-45);
    function act(){
      if(phase==='done'||G.box.open)return;
      if(phase==='ready'){
        phase='in';hit.textContent='接球';time=0;hint('等球飞到你面前。');G.fx('hit');return;
      }
      if(phase!=='in')return;
      swing=1;
      if(Math.abs(time-1)<=tolerance()){
        phase='out';scored++;time=0;G.fx('hit');
        hit.textContent='等她回球';hint('好球！');$('.score b').textContent=scored+' / '+aim;
      }else hint('再等一下，球还在路上。');
    }
    hit.onclick=act;
    G.key=e=>{if(e.key===' '){e.preventDefault();if(!e.repeat)act()}};
    $('.rally').onclick=act;
    G.loop(dt=>{
      if(!['in','out'].includes(phase))return;
      const out=phase==='out';
      time+=dt/(out?1.08:((G.prefs.assist?2.1:1.48)-v*.1));
      swing=Math.max(0,swing-dt*3);
      const a=out?1-time:time;
      const y=215-660*a*(1-a);
      paint(112+496*a,y,Math.atan2((2*a-1)*660,496)*57.296+(out?180:0));
      $('#leftbat').setAttribute('transform',`translate(82,260) rotate(${27+(a<.2?150*a:30)})`);
      $('#rightbat').setAttribute('transform',`translate(646,265) rotate(${-30-46*swing})`);
      const catchable=!out&&Math.abs(time-1)<=tolerance();
      zone.setAttribute('fill',catchable?'#61ffd4bf':'#ffcb4266');hit.classList.toggle('now',catchable);
      if(out&&time>=1){
        if(scored>=aim){
          phase='done';G.complete({title:aim+' 次回球',memory:`两个人一起接了 ${aim} 次。${miss?'中途捡球也算运动。':'从发球到最后一下，球没沾过地。'}`,line:miss?'又往草地上跑了。没事，我去捡，这边近。':'接得好！我刚才还以为要跑去隔壁捡球了。',good:true});return;
        }
        phase='in';time=0;hit.textContent='接球';hint('她回球了。');G.fx('hit');
      }else if(!out&&time>1+tolerance()){
        miss++;phase='ready';hit.textContent='再发一球';hint('球掉了，接过的次数还算。');
      }
    });
  };
})(JA);
