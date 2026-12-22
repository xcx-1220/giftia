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
  const radians = degrees => degrees * Math.PI / 180;
  const xy = (x,y) => n(x)+','+n(y);

  // Only the new paper, top board and sewn binding change projection. The old
  // painting is never stretched. The foot of the spine stays at (730,1158).
  const bookX = (x,drop) => x + (730-x)*.046*drop;
  const bookY = (y,drop) => y + (1158-y)*.152*drop;
  const onBook = (x,y,drop) => xy(bookX(x,drop),bookY(y,drop));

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
    const hop = 240; // Ten milliseconds. Only complete frames behind the playhead are used below.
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
      edges[frame] = clamp((crossings-6) / 52);
    }
    data.fill(0);
    const floor = Math.max(28, Math.min(110, peak*.017));
    const full = Math.max(660, Math.min(4600, peak*.75));
    for (let i=0; i<count; i++) levels[i] = clamp((levels[i]-floor)/full)**.59;
    return {levels, edges};
  }

  // Use the expression supplied with this delivered reply, not the text of a
  // message or a locally guessed emotion. Rest and reading have their own poses.
  const faces = {
    bright: {x:.45, y:-.65, lid:.025, lean:.8, dip:-1.9, turn:.37, brow:-1.7, cheek:.53, smile:1},
    curious:{x:1.8, y:-.5, lean:1.45, dip:-.8, turn:.86, brow:-2.35, smile:.3},
    firm:   {lid:.08, dip:.35, turn:-.18, brow:1.2, smile:-.96},
    shy:    {x:-5.4, y:4.1, lid:.21, lean:-3.1, dip:4.55, turn:-.78, brow:.6, cheek:.86, smile:.28},
    tender: {y:.5, lid:.08, lean:.3, dip:1.4, turn:.46, brow:-.55, cheek:.2, smile:.46},
    quiet:  {x:-1, y:2.45, lid:.2, lean:-.75, dip:3.5, turn:-.3, brow:.35, smile:-.43},
    thoughtful:{x:-3.5, y:1.3, lid:.12, lean:-1.5, dip:1.3, turn:-.55, brow:.75, smile:-.53},
  };
  function destination({look, feeling, tired, activity}) {
    const read = look === 'read' || look === 'write';
    const base = {x:0,y:0,lid:0,lean:0,dip:0,turn:0,cheek:0,smile:0,brow:0};
    if (read) return {...base,x:activity === 'weave' ? -3 : -1.5,y:activity === 'solve' ? 7.6 : 6.9,
      lid:tired ? .34 : .23,lean:-1.6,dip:6.5,turn:-.6,brow:.6};
    if (look === 'rest') return {...base,x:-1,y:2.9,lid:tired ? .42 : .23,lean:-.8,dip:4.2,turn:-.34,brow:.5};
    if (Object.hasOwn(faces,feeling)) return {...base,...faces[feeling]};
    if (look === 'aside') return {...base,x:-5.5,y:-.5,lid:.12,lean:-3.1,dip:-.4,turn:-.78};
    return base;
  }

  // Short fixations in the original eye coordinates. Revisiting a clue has a
  // different rhythm from scanning a sentence. No position is reported as read.
  const paths = {
    read:    [[-3,6.6],[-.4,6.8],[2.6,7.1],[-3.4,7.8],[-.7,8],[1.6,8.2]],
    write:   [[-2.2,7],[-.2,7.3],[1.1,7.4],[2.7,7.6],[-1.9,7.9]],
    compose: [[-3.5,7.4],[-1.5,6.3],[.3,6.8],[3,7.3],[.5,6.8]],
    weave:   [[-3.6,6.5],[.1,6.6],[3.6,6.7],[3.6,7.9],[0,8],[-3.5,7.8]],
    solve:   [[-2.4,6],[1.4,6.2],[1.4,8.1],[-2.7,8.1],[1.4,8.1]],
    sort:    [[-3.7,6.2],[3.6,6.9],[2.8,8.1],[-3.6,7.6]],
  };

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

    function eyes(x, y, lid, brow) {
      opacity('brow-rig',Math.min(1,Math.abs(brow)*1.7));
      move('brow-rig','translate('+n(brow*.08)+' '+n(brow)+')');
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
      const upperLeft = 'C806 '+k(398,443)+' 757 '+k(405,447)+' '+ax+' '+ay;
      const upperRight = 'C973 '+k(351,403)+' 919 '+k(374,414)+' '+cx+' '+cy;
      path('lid-cover', left+'L827 421C803 395 757 391 733 438Z '+right+'L988 380C972 345 920 360 906 392Z');
      path('lid-crease','M749 425Q780 '+k(391,400)+' 814 411M912 387Q950 '+k(354,361)+' 975 370');
      path('lid-line', left+upperLeft+'Z '+right+upperRight+'Z');
      const point = (t,a,b,c,d) => n(a*(1-t)**3 + 3*b*t*(1-t)**2 + 3*c*t*t*(1-t) + d*t**3);
      let fans = '';
      function lash(x,y,span,rise) {
        const mid = n(x+.52*span), lift = n(y+rise*.26);
        return 'M'+x+' '+n(y+1.2)+'Q'+mid+' '+n(lift+1)+' '+n(x+span)+' '+n(y+rise)+
          'Q'+mid+' '+n(lift-1)+' '+n(x-.18*span)+' '+n(y-1.1)+'Z';
      }
      for (const t of [.105,.195,.34,.48]) {
        const u = 1-t;
        const sweep = k(-3.4-10*t,8-t*11);
        const span = n(13-14*t);
        fans += lash(point(t,ax,755,795,bx),point(t,ay,k(414,450),k(399,445),by),-span,sweep);
        fans += lash(point(u,cx,923,961,dx),point(u,cy,k(377,416),k(362,405),dy),span,sweep);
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
      put('lip-sync','fill',voiced ? 'url(#lip-velvet)' : 'none');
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

    // Damped angular joints for the two hair ties, their loose lengths and the
    // earring. Integrate in short steps so a late frame cannot send a tip flying.
    const joints = new Map();
    let stepTime = 0, settling = false;
    function follow(key,target,frequency,loss) {
      if (!state.active) return target;
      const point = joints.get(key) || {value:0, speed:0};
      if (point.value === target && point.speed === 0) return target;
      let dt = stepTime;
      while (dt > 0) {
        const h = Math.min(1/120,dt);
        const acceleration = frequency*frequency*(target-point.value) - 2*frequency*loss*point.speed;
        point.speed += h*acceleration;
        point.value += h*point.speed;
        dt -= h;
      }
      if (Math.abs(target-point.value) < .006 && Math.abs(point.speed) < .04) {
        point.value = target;
        point.speed = 0;
      } else settling = true;
      joints.set(key,point);
      return point.value;
    }
    function posture(pose,sway,nod,tilt,rise) {
      // Press both elbows into the table. Shoulders, collar and its pin share one
      // transform, including the two alternate ribbon colours. The head rises less.
      const lift = state.active ? n(rise + .15*(6.5-pose.dip) - .6*nod - 4.4*leanIn) : 0;
      const shift = n(.22*pose.lean + .16*tilt - 3.5*leanIn);
      const brace = 'translate('+shift+' '+n(-lift)+')';
      for (const id of ['collar-rig','ribbon-rig','clasp-rig']) move(id,brace);
      move('neck-rig','translate('+n(shift*.45)+' '+n(-rise*.64)+')');
      const drive = pose.turn*.32 - .47*nod + .49*tilt - 1.25*sway - .55*leanIn;
      const west = follow('west',drive,17,.66);
      const east = follow('east',drive*.87,15,.72);
      const westTip = follow('westTip',west*.79,10,.48);
      const eastTip = follow('eastTip',east*.95,11,.45);
      const ring = follow('ring',-.56*pose.turn + 3.8*sway - 1.14*tilt + 1.1*nod,21,.37);
      move('lock-west','translate('+shift+' '+n(-rise*.32)+') rotate('+n(west)+' 694 521)');
      move('lock-west-tip','rotate('+n(westTip)+' 601 642)');
      move('lock-east','translate('+shift+' '+n(-rise*.47)+') rotate('+n(east)+' 1038 488)');
      move('lock-east-tip','rotate('+n(eastTip)+' 1035 636)');
      move('ear-rig','rotate('+n(ring)+' 714 476)');
      opacity('ear-light',.25+Math.abs(ring)*.14);
      const a = n(west*3.8 + westTip*6.2);
      const b = n(east*4.2 + eastTip*7.8);
      path('flyaway-west','M679 549C645 611 '+n(522-a)+' 676 '+n(426-a)+' '+n(712-a)+
        'Q'+n(370-a)+' '+n(735-a)+' '+n(375-a)+' '+n(768-a));
      path('flyaway-east','M1047 518C1094 602 '+n(973-b)+' 672 '+n(1006-b)+' 758');
      return westTip*4.5 + eastTip*2.8;
    }
    function head(pose, sway, nod, blink, tilt=0, rise=0, glance=0) {
      const {lean, dip, turn} = pose;
      move('head-rig','translate('+n(lean-5.8*leanIn)+' '+n(dip+nod*4.25+9.6*leanIn)+
        ') rotate('+n(turn-nod*.22+tilt*.68-.94*leanIn)+' 882 574)');
      opacity('red-cheeks', pose.cheek);
      const lag = n(posture(pose,sway,nod,tilt,rise)-tilt*3.6);
      // The hair ends trail the turn, then settle. No part of the face is stretched.
      path('strand-left','M685 521C651 551 702 656 '+n(625+lag)+' 710');
      path('strand-right','M1032 328C1055 406 1019 449 '+n(1014+lag)+' 515');
      path('strand-rim','M1035 493C1059 560 1000 601 '+n(991+lag)+' 690');
      eyes(pose.x*(1-glance),pose.y*(1-glance),clamp(lerp(pose.lid*(1-.62*glance),1,blink)),pose.brow+.52*blink);
    }
    function hand(side, lift, curl, pressure) {
      const left = side === 'left';
      opacity(side+'-hand', left && index > .01 ? 0 : Math.max(lift,curl)/.16);
      opacity(side+'-brace',pressure/.32);
      move(side+'-brace','rotate('+n(pressure*(left?1.06:-.98))+(left?' 432 912)':' 1024 944)'));
      move(side+'-knuckle', 'rotate('+n(lift*(left?-3.65:3.35))+(left?' 398 878)':' 1069 914)'));
      move(side+'-joint', 'rotate('+n(curl*(left?-5.2:5.65))+(left?' 440 877)':' 991 904)'));
      move(side+'-pressure', 'translate(1 '+n(1.2+lift*1.6)+') rotate('+n(lift*(left?-4:3.7))+
        (left?' 398 878)':' 1069 914)'));
      opacity(side+'-pressure',.32-lift*.15);
    }
    function bookmark(angle) {
      const hang = (x,y,tilt) => 'translate('+n(bookX(x,drop))+' '+n(bookY(y,drop))+') rotate('+n(tilt+angle-4.6*drop)+')';
      move('book-object',hang(575,795,10));
      move('book-keepsake',hang(568,805,12));
    }

    function lowerBoard(d) {
      opacity('rest-book',d/.045);
      if (!d) return;
      const p = (x,y) => onBook(x,y,d);
      const rim = z => 'M'+p(416-35*z,770+15*z)+
        'C'+p(532-10*z,765+32*z)+' '+p(690-18*z,803+37*z)+' '+p(725,868+8*z)+
        'C'+p(766+5*z,810+26*z)+' '+p(933,778+27*z)+' '+p(1064+24*z,769+21*z);
      const top = rim(0);
      const fore = 'M'+p(376,786)+'C'+p(495,792)+' '+p(640,833)+' '+p(701,866)+
        'Q'+p(726,878)+' '+p(753,866)+'C'+p(823,837)+' '+p(1012,800)+' '+p(1092,792);
      path('board-back',fore+'H1118V707H344V'+n(bookY(786,d))+'Z');
      path('board-shade',top);
      path('page-block',top+'L'+p(1093,792)+'C'+p(1012,800)+' '+p(823,837)+' '+p(753,866)+
        'Q'+p(726,878)+' '+p(701,866)+'C'+p(640,833)+' '+p(495,792)+' '+p(376,786)+'Z');
      path('page-lines',rim(.19)+rim(.48)+rim(.82));
      path('page-threads',rim(.28)+rim(.54)+rim(.94));
      path('page-light',top);
      path('board-edge',fore);
      path('board-light',fore);
      path('hinge-shadow','M'+p(700,865)+'Q'+p(726,875)+' '+p(753,865)+
        'Q'+p(758,872)+' '+p(753,880)+'Q'+p(726,888)+' '+p(700,879)+'Q'+p(696,872)+' '+p(700,865)+'Z');
      path('hinge-line','M'+p(704,872)+'Q'+p(726,880)+' '+p(749,872));
      // The covers settle onto the surface on either side of the fixed
      // spine. Darken the small contact shadow, well clear of both wrists.
      const l = 'M478 1095L'+xy(482,1102+18*d)+'Q'+xy(482,1107+18*d)+' '+
        xy(489,1108+18*d)+'Q'+xy(601,1129+11*d)+' 706,1152';
      const r = 'M757,1156Q'+xy(887,1132+10*d)+' '+xy(1001,1122+14*d)+'Q'+
        xy(1007,1122+14*d)+' '+xy(1008,1117+14*d)+'L1011 1108';
      path('book-foot',l+'Q599 1123 478 1095Z'+r+'Q863 1132 756 1151Z');
      path('book-piping',l+r);
      path('book-heel',l+'Q553 1145 483 1129Z'+r+'L1007 1141Q845 1148 754 1161Z');
      opacity('book-heel',d*.72);
    }

    // The index finger reaches around the outside corner. Solve the two
    // terminal joints against a slot that travels with the page block. As
    // the book lowers, the joints curl and the tip goes behind the near leaf.
    function slipFinger(t,d) {
      opacity('page-finger',t/.12);
      if (!t) return;
      const root = [394-4*t,879-(6-4*d)*t];
      const end = (p,angle,length) => [p[0]+length*Math.cos(angle),p[1]+length*Math.sin(angle)];
      const a = lerp(radians(-4),radians(-107+3*d),t);
      const p1 = end(root,a,lerp(43,46,t));
      const tx = 398+28*d, ty = bookY(782,d);
      const dx = tx-p1[0], dy = ty-p1[1];
      const distance = Math.max(7,Math.min(53,Math.hypot(dx,dy)));
      const angle = Math.atan2(dy,dx)-Math.acos((distance**2+30**2-23**2)/(60*distance));
      const bend = Math.acos((distance**2-30**2-23**2)/(2*30*23));
      const b = lerp(radians(11),angle,ease(t));
      const c = lerp(radians(16),angle+bend,ease(t));
      const p2 = end(p1,b,lerp(24,30,t));
      const tip = end(p2,c,lerp(14,23,t));
      const at = (origin,theta) => (along,side) => {
        const [x,y] = end(origin,theta,along);
        return xy(x+side*Math.sin(theta),y-side*Math.cos(theta))+' ';
      };
      const A = at(root,a), B = at(p1,(a+b)/2), C = at(p2,(b+c)/2), T = at(tip,c);
      const outside = 'M'+A(-6,14)+'C'+A(6,15)+B(-10,14)+B(0,14)+
        'C'+B(9,14)+C(-8,13)+C(0,13)+'Q'+C(6,13)+T(1,10);
      const shape = outside+'C'+T(14,8)+T(14,-9)+T(0,-10)+
        'Q'+T(-8,-11)+C(-2,-11)+'C'+C(-8,-11)+B(6,-12)+B(0,-12)+
        'C'+B(-11,-12)+A(12,-16)+A(1,-15)+'Q'+A(-10,-16)+xy(393+11*t,892)+'Q387 906 372 892Q369 881 '+A(-6,14)+'Z';
      put('finger-skin','gradientTransform','translate('+xy(...root)+') rotate('+n(a*180/Math.PI)+')');
      put('finger-pad','gradientTransform','translate('+xy(...tip)+')');
      path('finger-outline',shape);
      path('finger-colour',shape);
      path('finger-shadow',shape);
      move('finger-shadow','translate('+xy(1+t*3,2+t*2)+')');
      path('finger-light','M'+A(6,13)+'Q'+A(16,14)+B(-9,12)+'Q'+B(0,14)+B(6,12));
      path('finger-glow','M'+B(-6,13)+'Q'+B(0,12)+B(7,13)+'Q'+C(-7,10)+C(1,12));
      path('finger-folds','M'+B(-4,-7)+'Q'+B(-2,-4)+B(-3,-1)+'M'+C(-2,-9)+'Q'+C(-4,-6)+C(-4,-3));
      path('finger-tip','M'+T(-11,7)+'Q'+T(7,10)+T(8,2)+'Q'+T(8,-7)+T(-10,-6)+
        'Q'+T(-17,-1)+T(-11,7)+'Z');
      const closing = ease((t-.81)/.175);
      const sx = bookX(395,d), sy = bookY(781,d);
      path('slot-gap','M320 700H540V'+n(sy)+'H'+n(sx+(1-closing)*150)+'V'+n(sy+21)+'H540V923H320Z');
      opacity('slot-back',closing);
      opacity('slot-front',closing);
      const p = (x,y) => onBook(x,y,d)+' ';
      path('slot-back','M'+p(401,777)+'Q'+p(408,756)+p(455,770)+'L'+p(487,772)+'Q'+p(426,769)+p(401,780)+'Z');
      path('slot-front','M'+p(395,781)+'C'+p(451,777)+p(479,778)+p(529,789)+
        'Q'+p(435,782)+p(394,787)+'Z');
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
      const tail = 'q'+n(-12*rise)+' 59 '+n(12*rise)+' 206H726Z';
      path('page-surface', edge+tail);
      put('page-surface','fill', t < .62 ? 'url(#paper-front)' : 'url(#paper-back)');
      path('page-sheen',edge+tail);
      opacity('page-sheen',.82*rise);
      path('page-edge', edge);
      path('page-shadow', edge+tail);
      move('page-shadow', 'translate('+n(-9*rise)+' '+n(12*rise)+')');
      opacity('page-shadow',.1+.18*rise);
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
    let savedPoint = null, returningTo = null, nextPoint = 0, pressure = 0;
    let dozing = false, drowseAt = Infinity;
    let flipAt = 0, gripAt = 0, markAt = 0, lastFrame = 0;
    let fold = null, turnPending = false;
    let index = 0, drop = 0, leanIn = 0, longVisit = false, lastAnswer = 0, spoken = 0;
    let speech, audioTicket = 0;
    let inhale, nextBreath = 0, rise = 0;
    const audioEvents = ['pause','playing','waiting','volumechange','seeking','ended','timeupdate'];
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
    function audioEvent(event) {
      if (!speech || speech.audio !== event.currentTarget) return;
      if (event.type === 'playing') speech.held = false;
      else if (['pause','waiting','seeking','ended'].includes(event.type)) speech.held = true;
      if (speech.held || speech.audio.muted || !speech.audio.volume) lips(pose.smile,0,0);
      wake();
    }
    function release() {
      audioTicket++;
      if (!speech) return;
      for (const event of audioEvents) speech.audio.removeEventListener(event,audioEvent);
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
      speech = {audio,...shape,index:-1,changed:0,held:audio.paused};
      for (const event of audioEvents) audio.addEventListener(event,audioEvent);
      wake();
    }
    function articulate(now) {
      if (!speech) { lips(pose.smile, 0, 0); return false; }
      const {audio, levels, edges} = speech;
      const i = Math.floor(audio.currentTime*100)-1;
      if (speech.index !== i) { speech.index = i; speech.changed = now; }
      const playing = !speech.held && !audio.paused && !audio.ended && !audio.muted && audio.volume > 0 &&
        audio.readyState >= 2 && now-speech.changed < 110;
      if (!playing) { lips(pose.smile, 0, 0); return false; }
      // No lookahead. A prefetched clip or an upcoming syllable cannot open her
      // mouth while silent. The trailing 30 ms reduce chatter on quiet consonants.
      const blend = data => (data[i]||0)*.52 + (data[i-1]||0)*.28 + (data[i-2]||0)*.14 + (data[i-3]||0)*.06;
      lips(pose.smile, blend(levels), blend(edges));
      return true;
    }
    function drawBreath(now, interval=0) {
      const rest = state.look === 'rest' || state.tired || state.feeling === 'quiet';
      const span = interval ? Math.max(790,interval*3.7) : rest ? between(3300,4250) : between(2520,3360);
      const height = interval ? .84 : rest ? between(1.55,2.4) : between(1.18,1.82);
      inhale = {start:now,from:rise,height:Math.max(rise+.22,height),span,
        peak:interval ? clamp(interval/span) : between(.31,.42)};
      nextBreath = now+span+(rest ? between(900,1950) : between(730,1540));
    }
    function breath(pause) {
      release();
      // A very short break is usually punctuation, not a new inhalation.
      if (!state.active || pause < 135 || !Number.isFinite(pause) || rise > 1.4) return;
      drawBreath(performance.now(),pause);
      wake();
    }
    function breathe(now) {
      if (!inhale && now >= nextBreath) {
        if (speech) nextBreath = now+950;
        else drawBreath(now);
      }
      if (!inhale) return 0;
      const {start,from,height,span,peak} = inhale;
      const part = clamp((now-start)/span);
      rise = lerp(from,height,ease(part/peak)) * (1-ease((part-peak)/(1-peak)));
      if (part === 1) inhale = null;
      return rise;
    }
    function nextGaze(now) {
      // The eyes move first, followed by a small turn at the neck and the loose strands.
      const to = destination(state);
      const returning = studying();
      const back = returning && savedPoint;
      const rising = !returning && !!savedPoint && pose.y > 4;
      if (back) { returningTo = savedPoint; savedPoint = null; }
      if (returning && returningTo) Object.assign(to,returningTo);
      if (returning) { longVisit = false; spoken = 0; }
      const duration = state.feeling === 'quiet' ? 850 : returning || state.tired ? 730 :
        state.feeling === 'bright' ? 430 : state.feeling === 'tender' ? 665 : 510;
      transition = {from:{...pose}, to, duration, start:now, delay:rising ? 148 : back ? 109 : 65};
      scan = null;
      scanAt = returning ? now + (back ? 2350 : between(1500,2400)) : Infinity;
      if (returning || Math.abs(pose.y-to.y)>3) gripAt = now + (returning ? 250 : 115);
      if (!inhale && (!nextBreath || nextBreath > now+520)) nextBreath = now+between(135,430);
      if (rising) {
        // Leave the first glance visible, even when a reply follows quickly.
        nextBlink = Math.max(nextBlink,now+duration+400);
      } else if (Math.abs(pose.y-to.y)>4 && !blinkAt) {
        blinkAt = now + (returning ? 95 : 1);
        shut = returning ? 82 : 30;
      }
      const sleepy = state.tired && state.look === 'rest' && state.activity === 'rest';
      if (sleepy) drowseAt = now + between(1650,2300);
      else {
        dozing = false;
        drowseAt = Infinity;
      }
    }
    function track(now) {
      if (transition) {
        const {from,to,start,duration,delay} = transition;
        const elapsed = now - start;
        const body = ease((elapsed-delay)/duration);
        const eye = ease(elapsed/(delay>100 ? 144 : duration*.35));
        const muscle = ease((elapsed-85)/(duration*.74));
        for (const key of Object.keys(to)) {
          const u = key === 'x' || key === 'y' || key === 'lid' ? eye :
            key === 'brow' || key === 'smile' ? muscle : body;
          pose[key] = lerp(from[key],to[key],u);
        }
        if (elapsed > duration+270) {
          transition = null;
          returningTo = null;
        }
        return (to.dip-from.dip)/7.5 * Math.sin((elapsed/duration)*Math.PI*1.52) *
          pulse(elapsed/(duration+270), .57);
      }
      if (studying() && now >= scanAt && !scan) {
        const route = paths[state.activity] || paths.read;
        const [x,y] = route[nextPoint++ % route.length];
        const jump = Math.abs(pose.x-x) > 4;
        scan = {start:now, fromX:pose.x, fromY:pose.y, toX:x+between(-.3,.3),
          toY:y+between(-.15,.15), duration:jump ? 135 : between(165,260)};
        scanAt = now + (nextPoint % route.length ? between(720,1560) : between(3000,4700));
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
    function rest(now) {
      if (now >= drowseAt) {
        dozing = !dozing;
        drowseAt = now + (dozing ? between(3200,5100) : between(6300,11500));
        blinkAt = 0;
        nextBlink = dozing ? drowseAt+1300 : now+between(2600,4200);
      }
      const depth = clamp(follow('sleep',dozing ? 1 : 0,dozing ? 5.6 : state.look === 'rest' ? 7.4 : 23,.93));
      put('', 'data-dozing', depth>.93);
      return depth;
    }

    // A second delivered reply on this very sheet, a longer reply or a
    // sustained rendition can give the book time to rest. No text, page
    // number or interaction history is sent to the server or persisted.
    function answer(long) {
      if (!state.active || state.activity !== 'read' || !savedPoint) return false;
      const now = performance.now();
      if (long || (lastAnswer && now-lastAnswer < 18000)) longVisit = true;
      lastAnswer = now;
      wake();
      return longVisit;
    }
    function binding(now,speaking) {
      const holding = state.activity === 'read' && savedPoint;
      if (holding && speaking && (spoken += stepTime) > 4.8) longVisit = true;
      const oldIndex = index, oldDrop = drop;
      // Pinch first, then lower. Returning to the same line reverses the
      // sequence. A new call partway through starts at the current joints.
      const reach = !flipAt && ((holding && now >= gripAt) || drop > .06);
      index = clamp(follow('index',reach ? 1 : 0,14,.94));
      const pitch = clamp(follow('pitch',holding && longVisit && index > .9 ? 1 : 0,6.7,.86));
      drop = (1-Math.cos(radians(32)*pitch))/(1-Math.cos(radians(32)));
      leanIn = follow('lean',ease((drop-.16)/.84),8.3,.9);
      if (drop !== oldDrop) lowerBoard(drop);
      if (drop !== oldDrop || index !== oldIndex) {
        slipFinger(index,drop);
        put('','data-book',drop > .98 ? 'supported' : drop > .003 ? 'tilting' :
          index > .95 ? 'marked' : index > .01 ? 'reaching' : 'upright');
        return true;
      }
      return false;
    }
    function turnFraction(now) {
      if (!flipAt) return 1;
      if (!fold) return clamp((now-flipAt)/1370);
      const u = clamp((now-fold.start)/fold.span);
      const t = lerp(fold.from,fold.to,ease(u));
      if (u === 1) { fold = null; flipAt = 0; }
      return t;
    }

    function frame(now) {
      animation = 0;
      if (!state.active || document.hidden) return;
      if (now-lastFrame < (blinkAt || speech ? 13 : 24)) { wake(); return; }
      stepTime = Math.min(.12,Math.max(0,now-lastFrame)/1000);
      lastFrame = now;
      settling = false;
      const sway = track(now);
      const sleep = rest(now);
      const shut = Math.max(sleep,blink(now));
      let nod = 0, tilt = 0, glance = 0;
      if (action) {
        const t = (now-action.start) / action.duration;
        if (action.kind === 'aside') {
          // A short glance back while the head is still turned.
          glance = ease((t-.26)/.11) * (1-ease((t-.66)/.16));
          tilt = -.38*pulse(t,.3);
        } else if (action.kind === 'tilt') {
          const pause = state.feeling === 'thoughtful';
          tilt = (pause ? -.8 : 1.12)*pulse(t,.37);
          if (pause) glance = .79*ease((t-.44)/.15)*(1-ease((t-.68)/.26));
        } else nod = action.weight*pulse(t,.39);
        if (t >= 1) action = null;
      }
      const speaking = articulate(now);
      const movingBook = binding(now,speaking);
      // Let a half-finished nod or tilt settle even when another turn interrupts it.
      head(pose,sway,follow('nod',nod+sleep*.66,31,.86),shut,follow('tilt',tilt-sleep*.83,23,.74),breathe(now),
        follow('glance',glance,35,.92));
      if (turnPending && studying() && !drop && !index) page();
      // Retain the near fingertip on the page through a brief conversation.
      // Interruption, turning the sheet and releasing it share this same joint.
      const hold = n(clamp(follow('hold',savedPoint ? .57 : 0,12,.87)));
      if (flipAt || gripAt || pressure !== hold || movingBook) {
        pressure = hold;
        const turning = Boolean(flipAt);
        const turn = turnFraction(now);
        if (turning) paper(turn);
        const grip = gripAt ? clamp((now-gripAt)/1040) : 1;
        // Her middle fingers stay braced while the nearer fingertip releases.
        // The distal joint follows its knuckle, then the other hand catches the sheet.
        const left = turn/.63, right = (turn-.36)/.64;
        hand('left',Math.max(.43*pulse(grip,.49),pulse(left,.31),hold*.22),
          Math.max(.45*pulse(grip,.55),pulse(left,.39),hold*.42),
          Math.max(.35*pulse(grip,.41),pulse(left,.25),hold));
        hand('right',Math.max(.25*pulse(grip,.28),pulse(right,.65)),
          Math.max(.23*pulse(grip,.34),pulse(right,.72)),Math.max(.31*pulse(grip,.57),pulse(right,.57)));
        bookmark((flipAt ? -2.1*pulse(turn,.61)*Math.sin(3*Math.PI*turn) : 0) + .7*pulse(grip,.55));
        if (turn === 1) flipAt = 0;
        if (grip === 1) gripAt = 0;
      }
      if (markAt) {
        const t = clamp((now-markAt)/1270);
        put('rough-notes', 'stroke-dashoffset', n(70*(1-ease(t))));
        if (t === 1) markAt = 0;
      }
      if (transition || blinkAt || scan || action || flipAt || gripAt || markAt || speaking || settling) wake();
      else {
        // An isolated breath moves the shoulders by about a pixel at desktop scale.
        // Between those sparse updates we can sleep until a gesture or audio event.
        const quietFrame = inhale ? 86 : Infinity;
        wakeup = setTimeout(wake,Math.max(30,Math.min(quietFrame,nextBlink-now,scanAt-now,nextBreath-now,drowseAt-now)));
      }
    }

    function set(next) {
      if (!next.active) {
        state = {active:false};
        cancelFrame();
        release();
        joints.clear();
        inhale = null;
        rise = nextBreath = lastFrame = 0;
        pose = destination({look:'listen'});
        transition = scan = action = null;
        flipAt = gripAt = markAt = blinkAt = 0;
        savedPoint = returningTo = fold = null;
        turnPending = longVisit = false;
        index = drop = leanIn = lastAnswer = spoken = 0;
        nextPoint = pressure = 0;
        dozing = false;
        drowseAt = Infinity;
        put('', 'data-active', false);
        put('', 'data-dozing', false);
        put('', 'data-speaking', false);
        put('', 'data-book', 'still');
        put('rough-notes','stroke-dashoffset',0);
        hand('left',0,0,0);
        hand('right',0,0,0);
        opacity('page-rig',0);
        lowerBoard(0);
        slipFinger(0,0);
        bookmark(0);
        lips(0,0,0);
        head(pose,0,0,0);
        return;
      }
      if (state.active && state.look === next.look && state.activity === next.activity &&
          state.feeling === next.feeling && state.tired === next.tired && state.place === next.place) return;
      const now = performance.now();
      if (!state.active) {
        nextBlink = now + between(2400,4900);
        put('', 'data-active', true);
        put('', 'data-book', 'upright');
      }
      if (state.look !== next.look || state.feeling !== next.feeling) action = null;
      if (next.place !== state.place || next.activity !== state.activity) {
        savedPoint = returningTo = fold = null;
        turnPending = longVisit = false;
        nextPoint = lastAnswer = spoken = flipAt = 0;
        opacity('page-rig',0);
      } else if (state.place && studying() && !['read','write'].includes(next.look)) {
        savedPoint = returningTo || (pose.y > 4 ? {x:pose.x,y:pose.y} : null);
        returningTo = null;
        turnPending = false;
        if (flipAt && !fold) {
          // Settle a loose leaf to its nearest side before touching the
          // corner. A second interruption never starts another page turn.
          const from = turnFraction(now);
          fold = {start:now,from,to:from < .5 ? 0 : 1,span:120 + Math.min(from,1-from)*480};
        }
      }
      state = next;
      nextGaze(now);
      wake();
    }
    function gesture(what) {
      if (!state.active || !what) return;
      const now = performance.now();
      action = null;
      if (what === 'blink' && !blinkAt) {
        blinkAt = now+125;
        shut = 65;
      } else if (['nod','lift','tilt','settle','aside'].includes(what)) {
        const durations = {nod:680,lift:825,settle:1300,aside:2650,
          tilt:state.feeling === 'thoughtful' ? 1990 : 1010};
        action = {start:now+100, kind:what, weight:({nod:1,lift:-.68,settle:.44})[what],
          duration:durations[what]};
      }
      wake();
    }
    function page() {
      if (!state.active || !studying() || flipAt) return;
      turnPending = Boolean(drop || index);
      if (turnPending) { wake(); return; }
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
    return {set, gesture, speak, release, breath, mirror, page, write, answer};
  }
  window.XiyinWindowMotion = {create};
})();
