'use strict';

// The coordinates in this file are in the original painting's 1254-unit square. A joint
// moves a rigid cutout. The eyelashes, lips, flyaway hairs and folded sheet are vector paths.
(() => {
  const clamp = x => Math.max(0, Math.min(x, 1));
  const lerp = (a,b,mix) => a + (b-a)*mix;
  const ease = t => { const u = clamp(t); return u*u*u*(10 + u*(6*u-15)); };
  const n = x => Math.round(x*100)/100;
  const between = (low, high) => lerp(low, high, Math.random());
  const pulse = (t, peak) => ease(t / peak) * (1 - ease((t - peak) / (1 - peak)));

  // Work on a private copy of the current WAV. A quiet reply and a loud reply should
  // both articulate. A short-term relative level estimates jaw opening; changes of sign
  // in the signal give a weak cue for narrower, noisy consonants. This is not lip reading.
  function envelope(bytes) {
    if (!bytes || bytes.byteLength < 48) return null;
    const header = new DataView(bytes);
    if (header.getUint32(0) !== 0x52494646 || header.getUint32(8) !== 0x57415645 ||
        header.getUint16(20, true) !== 1 || header.getUint16(22, true) !== 1 ||
        header.getUint32(24, true) !== 24000 || header.getUint16(34, true) !== 16 ||
        header.getUint32(36) !== 0x64617461) return null;
    const data = new Int16Array(bytes, 44, Math.floor((bytes.byteLength - 44)/2));
    const hop = 480;
    const count = Math.ceil(data.length/hop);
    const levels = new Float32Array(count);
    const edges = new Float32Array(count);
    let peak = 0;
    for (let frame=0; frame<count; frame++) {
      const start = frame*hop;
      const end = Math.min(start + hop, data.length);
      let sum = 0, crossings = 0;
      for (let j=start; j<end; j++) {
        sum += data[j]*data[j];
        if (j>start && (data[j]<0) !== (data[j-1]<0)) crossings++;
      }
      levels[frame] = Math.sqrt(sum/(end-start));
      peak = Math.max(peak, levels[frame]);
      edges[frame] = clamp((crossings-12) / 105);
    }
    data.fill(0);
    const floor = Math.max(28, Math.min(110, peak*.017));
    const full = Math.max(660, Math.min(4600, peak*.75));
    for (let i=0; i<count; i++) levels[i] = clamp((levels[i]-floor)/full)**.59;
    return {levels, edges};
  }

  function destination({look, feeling, tired, activity}) {
    const read = look === 'read' || look === 'write';
    const shy = feeling === 'shy';
    const quiet = look === 'rest';
    const side = look === 'aside';
    const intent = feeling === 'firm' || look === 'steady';
    const aimed = !read && !side && !quiet;
    return {
      x:read ? (activity === 'weave' ? -3 : -1.5) : side ? -5.5 : quiet ? -1 : 0,
      y:read ? (activity === 'solve' ? 7.6 : 6.9) : side ? shy ? 4.2 : -.5 : quiet ? 2.9 : 0,
      lid:read ? (tired ? .34 : .23) : side ? shy ? .21 : .12 : quiet ? tired ? .42 : .23 : intent ? .08 : 0,
      lean:read ? -1.6 : side ? -3.1 : quiet ? -.8 : 0,
      dip:read ? 6.5 : side ? shy ? 4.5 : -.4 : quiet ? 4.2 : 0,
      turn:read ? -.6 : side ? -.78 : quiet ? -.34 : 0,
      cheek:shy ? .86 : feeling === 'bright' ? .58 : 0,
      smile:intent ? -.96 : aimed && feeling === 'bright' ? 1 : aimed && feeling === 'tender' ? .42 : 0,
    };
  }

  function create(art) {
    const nodes = new Map();
    let mirrorArt = null;
    function put(id, attribute, value) {
      let targets = nodes.get(id);
      if (!targets) {
        targets = [id ? art.querySelector('#'+id) : art];
        if (mirrorArt) targets.push(id ? mirrorArt.querySelector('#'+id) : mirrorArt);
        nodes.set(id, targets);
      }
      const str = String(value);
      for (const target of targets) {
        if (target && target.getAttribute(attribute) !== str) target.setAttribute(attribute, str);
      }
    }
    const opacity = (id, value) => put(id, 'opacity', n(clamp(value)));
    const path = (id, value) => put(id, 'd', value);
    const move = (id, value) => put(id, 'transform', value);

    function eyes(x, y, lid) {
      opacity('gaze-rig', Math.max(Math.abs(x), Math.abs(y)) * (1 - ease((lid-.77)/.21)));
      move('pupils', 'translate('+n(x)+' '+n(y)+')');
      opacity('eyelids', lid/.09);
      if (lid < .005) return;
      // The inside and outside corners stay almost fixed. On the downward stroke
      // the lash follows the upper eyelid all the way to the lower rim of each eye.
      const k = (from,to) => n(lerp(from,to,lid));
      const ax=k(738,741), ay=k(438,440), bx=k(822,819), by=k(423,434);
      const cx=k(909,915), cy=k(400,408), dx=k(985,982), dy=k(385,387);
      const left = 'M'+ax+' '+ay+'C755 '+k(421,454)+' 795 '+k(403,447)+' '+bx+' '+by;
      const right = 'M'+cx+' '+cy+'C923 '+k(381,418)+' 961 '+k(369,409)+' '+dx+' '+dy;
      const upperLeft = 'C806 '+k(398,443)+' 757 '+k(406,447)+' '+ax+' '+ay;
      const upperRight = 'C973 '+k(352,403)+' 919 '+k(374,414)+' '+cx+' '+cy;
      path('lid-cover', left+'L827 421C803 395 757 391 733 438Z '+right+'L988 380C972 345 920 360 906 392Z');
      path('lid-crease','M749 425Q780 '+k(391,400)+' 814 411M912 387Q950 '+k(354,361)+' 975 370');
      path('lid-line', left+upperLeft+'Z '+right+upperRight+'Z');
      const point = (t,a,b,c,d) => n(a*(1-t)**3 + 3*b*t*(1-t)**2 + 3*c*t*t*(1-t) + d*t**3);
      let fans = '';
      for (const t of [.13,.2,.32]) {
        const u = 1-t;
        const sweep = k(-3-17*t,8-t*9);
        fans += 'M'+point(t,ax,755,795,bx)+' '+point(t,ay,k(414,450),k(399,445),by)+'q-5 1 -10 '+sweep;
        fans += 'M'+point(u,cx,923,961,dx)+' '+point(u,cy,k(377,416),k(362,405),dy)+'q5 0 9 '+sweep;
      }
      path('lash-fans',fans);
      path('lid-light','M751 '+k(429,442)+'Q765 '+k(415,449)+' 784 '+k(413,445)+
        'M934 '+k(380,412)+'Q954 '+k(369,409)+' 971 '+k(375,397));
    }

    function lips(smile, volume, noise) {
      const voiced = volume > .052;
      put('', 'data-speaking', voiced);
      opacity('jaw', voiced ? 1 : Math.abs(smile)*2);
      if (!voiced && Math.abs(smile) < .005) return;
      const a = voiced ? volume * (1-.23*noise) : 0;
      const w = n(23.5 + smile*2.4 + a*2.4 - noise*5.5);
      const edge = n(-.75 - smile*2.2);
      const ridge = n(1.2 - 3.7*a + smile*.6);
      const floor = n(ridge + a*17 + Math.max(0, smile)*.74);
      const left = 'M-'+w+' '+edge;
      path('lip-sync', left+'Q0 '+n(2*ridge-edge)+' '+w+' '+edge+
        (voiced ? 'Q0 '+n(2*floor-edge)+' -'+w+' '+edge+'Z' : ''));
      opacity('tongue', (a-.15)*1.75);
      const inner = n(floor - (floor-edge)*.24);
      path('tongue','M-'+n(w*.45)+' '+inner+'Q0 '+n(inner-6*a)+' '+n(w*.45)+' '+inner+
        ' Q0 '+n(2*floor-inner)+' -'+n(w*.45)+' '+inner);
      opacity('upper-teeth', (a-.19)*1.45);
      path('upper-teeth','M-'+n(w*.68)+' '+ridge+'Q0 '+n(ridge-.6)+' '+n(w*.68)+' '+ridge+
        'Q0 '+n(ridge+6*a)+' -'+n(w*.68)+' '+ridge);
      path('lower-lip','M4 '+n(floor+3.7)+'l3 -1');
    }

    function head(pose, sway, nod, blink, tilt=0) {
      const {lean, dip, turn} = pose;
      move('head-rig','translate('+n(lean)+' '+n(dip+nod*4.25)+') rotate('+n(turn-nod*.22+tilt*.68)+' 882 574)');
      opacity('red-cheeks', pose.cheek);
      const lag = n(sway*7-tilt*3.6);
      // The hair ends trail the turn, then settle. No part of the face is stretched.
      path('strand-left','M685 521C651 551 702 656 '+n(625+lag)+' 710');
      path('strand-right','M1032 328C1055 406 1019 449 '+n(1014+lag)+' 515');
      path('strand-rim','M1035 493C1059 560 1000 601 '+n(991+lag)+' 690');
      move('ear-light','rotate('+n(-6*sway)+' 714 477)');
      opacity('ear-light', .3+Math.abs(sway)*.48);
      eyes(pose.x, pose.y, clamp(lerp(pose.lid, 1, blink)));
    }
    function hand(side, lift) {
      const left = side === 'left';
      opacity(side+'-hand', lift/.16);
      move(side+'-knuckle', 'rotate('+n(lift*(left?-3.65:3.35))+(left?' 398 878)':' 1069 914)'));
      move(side+'-joint', 'rotate('+n(lift*(left?-5.2:5.65))+(left?' 440 877)':' 991 904)'));
    }
    function bookmark(angle) {
      // Both paper samples are fastened at their top, clear of her knuckles.
      move('book-object','translate(575 795) rotate('+n(10+angle)+')');
      move('book-keepsake','translate(568 805) rotate('+n(12+angle)+')');
    }
    function paper(progress) {
      const t = ease(progress);
      const rise = Math.sin(Math.PI*t);
      opacity('page-rig', rise*8);
      if (rise < .004) return;
      // Project a curled sheet from the reader's right to her left. Integrating the
      // local angle of each strip keeps it connected to the binding. The lower edge
      // always falls behind the front cover and the two fingers release in sequence.
      let x = 726, y = 868;
      const rim = [[x,y]];
      const strips = 26;
      for (let i=1; i<=strips; i++) {
        const u = (i-.5)/strips;
        const angle = Math.PI*(t-.5) - .57*rise*Math.sin(u*Math.PI/2);
        x += (t*35 + 305)*Math.sin(angle)/strips;
        y -= (205 - 216*u + 55*Math.cos(angle) + 32*rise*Math.cos(u*Math.PI))/strips;
        rim.push([n(x), n(y)]);
      }
      const edge = 'M' + rim.join('L');
      const tail = 'l'+n(12*rise)+' 206H726Z';
      path('page-surface', edge+tail);
      put('page-surface','fill', t < .62 ? 'url(#paper-front)' : 'url(#paper-back)');
      path('page-edge', edge);
      path('page-shadow', edge+tail);
      move('page-shadow', 'translate('+n(-13*rise)+' '+n(9*rise)+')');
      let lines = '';
      for (let row=0; row<5; row++) {
        const offset = 20 + row*12;
        const strip = rim.slice(3, row === 3 ? 17 : 24).map(([px,py]) => [n(px+rise*offset*.06), n(py+offset)]);
        lines += 'M'+strip.join('L');
      }
      path('page-grain', lines);
    }

    let state = {active:false};
    let pose = destination({look:'listen'});
    let transition, scan, action;
    let animation = 0, wakeup = 0;
    let nextBlink = 0, scanAt = 0, blinkAt = 0, shut = 0;
    let flipAt = 0, gripAt = 0, markAt = 0, lastFrame = 0;
    let speech, audioTicket = 0;
    const audioEvents = ['play','pause','playing','waiting','volumechange','seeking','ended'];
    const studying = () => state.look === 'read' || state.look === 'write';
    function cancelFrame() {
      cancelAnimationFrame(animation);
      clearTimeout(wakeup);
      animation = wakeup = 0;
    }
    function wake() {
      clearTimeout(wakeup);
      wakeup = 0;
      if (!animation && state.active && !document.hidden) animation = requestAnimationFrame(frame);
    }
    function release() {
      audioTicket++;
      if (!speech) return;
      for (const event of audioEvents) speech.audio.removeEventListener(event, wake);
      speech.levels.fill(0);
      speech.edges.fill(0);
      speech = null;
      lips(pose.smile, 0, 0);
      wake();
    }
    async function speak(audio, blob) {
      release();
      if (!state.active || !blob?.arrayBuffer || !audio?.addEventListener || document.hidden) return;
      const token = audioTicket;
      const bytes = await blob.arrayBuffer().catch(() => null);
      if (token !== audioTicket || !state.active || document.hidden) return;
      const shape = envelope(bytes);
      if (!shape || audio.ended) return;
      speech = {audio, ...shape, index:-1, changed:0};
      for (const event of audioEvents) audio.addEventListener(event, wake);
      wake();
    }
    function articulate(now) {
      if (!speech) { lips(pose.smile, 0, 0); return false; }
      const {audio, levels, edges} = speech;
      const i = Math.floor(audio.currentTime*50);
      if (speech.index !== i) { speech.index = i; speech.changed = now; }
      const playing = !audio.paused && !audio.ended && !audio.muted && audio.volume > 0 &&
        audio.readyState >= 2 && now-speech.changed < 110;
      if (!playing) { lips(pose.smile, 0, 0); return false; }
      const blend = data => (data[i-1]||0)*.23 + (data[i]||0)*.45 + (data[i+1]||0)*.25 + (data[i+2]||0)*.07;
      lips(pose.smile, blend(levels), blend(edges));
      return true;
    }
    function nextGaze(now) {
      // The eyes move first, followed by a small turn at the neck and the loose strands.
      const to = destination(state);
      const returning = studying();
      const duration = returning || state.tired ? 730 : 510;
      transition = {from:{...pose}, to, duration, start:now};
      scan = null;
      scanAt = returning ? now + between(1250,2400) : Infinity;
      if (returning || Math.abs(pose.y-to.y)>3) gripAt = now + (returning ? 250 : 115);
      if (Math.abs(pose.y-to.y)>4 && !blinkAt) {
        blinkAt = now + (returning ? 95 : 1);
        shut = returning ? 82 : 30;
      }
    }
    function track(now) {
      if (transition) {
        const {from,to,start,duration} = transition;
        const elapsed = now - start;
        const body = ease((elapsed - 48)/duration);
        const eye = ease(elapsed/(duration*.35));
        for (const key of Object.keys(to)) {
          pose[key] = lerp(from[key],to[key],key === 'x' || key === 'y' || key === 'lid' ? eye : body);
        }
        if (elapsed > duration+270) transition = null;
        return (to.dip-from.dip)/7.5 * Math.sin((elapsed/duration)*Math.PI*1.52) *
          pulse(elapsed/(duration+270), .57);
      }
      if (studying() && now >= scanAt && !scan) {
        const across = state.activity === 'weave' || state.activity === 'solve';
        const range = across ? 4.5 : 3.8;
        const far = pose.x < -1 || Math.random() > .48;
        scan = {start:now, fromX:pose.x, fromY:pose.y, toX:between(far ? .4 : -range, far ? range : -.2),
          toY:between(6.4,8.3), duration:between(155,285)};
        scanAt = now + between(1400, 4100);
      }
      if (scan) {
        const u = ease((now-scan.start)/scan.duration);
        pose.x = lerp(scan.fromX,scan.toX,u);
        pose.y = lerp(scan.fromY,scan.toY,u);
        if (u === 1) scan = null;
      }
      return 0;
    }
    function blink(now) {
      if (now >= nextBlink && !blinkAt) {
        blinkAt = now;
        shut = state.look === 'rest' && state.tired ? between(260,600) : between(32,93);
      }
      if (!blinkAt || now < blinkAt) return 0;
      const t = now - blinkAt;
      if (t >= 239+shut) {
        blinkAt = 0;
        nextBlink = now + (state.tired ? between(2680,5200) : between(3600,8500));
        return 0;
      }
      return ease(t/91) * (1-ease((t-91-shut)/148));
    }

    function frame(now) {
      animation = 0;
      if (!state.active || document.hidden) return;
      if (now-lastFrame < 17 && !speech && !blinkAt) { wake(); return; }
      lastFrame = now;
      const sway = track(now);
      const shut = blink(now);
      let nod = 0, tilt = 0;
      if (action) {
        const t = (now-action.start) / action.duration;
        if (action.tilt) tilt = pulse(t,.46);
        else nod = action.weight*pulse(t,.39);
        if (t >= 1) action = null;
      }
      head(pose,sway,nod,shut,tilt);
      const speaking = articulate(now);
      if (flipAt || gripAt) {
        const turn = clamp((now-flipAt)/1370);
        if (flipAt) paper(turn);
        const grip = gripAt ? clamp((now-gripAt)/1040) : 1;
        hand('left', Math.max(.43*pulse(grip,.49), flipAt ? pulse(turn/.62,.31) : 0));
        hand('right', Math.max(.25*pulse(grip,.28), flipAt ? pulse((turn-.38)/.62,.68) : 0));
        bookmark((flipAt ? -2.1*pulse(turn,.61)*Math.sin(3*Math.PI*turn) : 0) + .7*pulse(grip,.55));
        if (turn === 1) flipAt = 0;
        if (grip === 1) gripAt = 0;
      }
      if (markAt) {
        const t = clamp((now-markAt)/1270);
        put('rough-notes', 'stroke-dashoffset', n(70*(1-ease(t))));
        if (t === 1) markAt = 0;
      }
      if (transition || blinkAt || scan || action || flipAt || gripAt || markAt || speaking) wake();
      else {
        // There is no permanent character loop. Sleep until the next blink, focus
        // adjustment, voice event or a real change of activity.
        wakeup = setTimeout(wake,Math.max(35, Math.min(nextBlink,scanAt)-now));
      }
    }

    function set(next) {
      if (!next.active) {
        state = {active:false};
        cancelFrame();
        release();
        pose = destination({look:'listen'});
        transition = scan = action = null;
        flipAt = gripAt = markAt = blinkAt = 0;
        put('', 'data-active', false);
        put('', 'data-speaking', false);
        put('rough-notes','stroke-dashoffset',0);
        opacity('left-hand',0);
        opacity('right-hand',0);
        opacity('page-rig',0);
        bookmark(0);
        lips(0,0,0);
        head(pose,0,0,0);
        return;
      }
      if (state.active && state.look === next.look && state.activity === next.activity &&
          state.feeling === next.feeling && state.tired === next.tired) return;
      const now = performance.now();
      if (!state.active) {
        nextBlink = now + between(2400,4900);
        put('', 'data-active', true);
      }
      state = next;
      nextGaze(now);
      wake();
    }
    function gesture(what) {
      if (!state.active) return;
      const now = performance.now();
      if (what === 'blink' && !blinkAt) {
        blinkAt = now+125;
        shut = 65;
      } else if (['nod','lift','tilt','settle'].includes(what)) {
        action = {start:now+100, tilt:what==='tilt', weight:({nod:1,lift:-.68,settle:.38})[what],
          duration:what==='nod' ? 620 : 860};
      }
      wake();
    }
    function page() {
      if (!state.active || !studying() || flipAt) return;
      flipAt = performance.now()+240;
      wake();
    }
    function write() {
      if (!state.active || !studying()) return;
      markAt = performance.now()+340;
      wake();
    }
    function mirror(copy) {
      mirrorArt = copy;
      nodes.clear();
      wake();
    }
    return {set, gesture, speak, release, mirror, page, write};
  }
  window.XiyinWindowMotion = {create};
})();
