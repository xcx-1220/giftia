// node harness/verify_body12_pose.js
// Reuse the exact study geometry. This interrupted path is a numerical
// experiment, not another renderer or a controller for the production art.
'use strict';
const assert=require('node:assert/strict');
const {gripStudy}=require('./verify_twelfth_pose');
const {pose,W,H,R,sum}=gripStudy();
const {abs,hypot,max,min,sign,sqrt}=Math;
const eps=1e-7;
const round=x=>Number(x.toFixed(8));
const distance=(a,b)=>hypot(...sum(a,b,-1));
const dot=(a,b)=>a.reduce((v,x,i)=>v+x*b[i],0);
const leaf=[[R,W],[0,H],[-R,R]],spine=[[0,0],[0,H],[0,0]];

// For a linearly tapered bone, the squared distance of its centre to a
// box minus the squared radius is piecewise quadratic. Split the centre
// line at every box plane. On each interval test both ends and any inner
// minimum. A negative value means penetration, in drawing units squared.
function clearance2(a,b,r,s,box) {
  const v=sum(b,a,-1),dr=s-r,cuts=[0,1];
  for (let i=0;i<3;i++) {
    if (!v[i]) continue;
    for (const face of box[i]) {
      const t=(face-a[i])/v[i];
      if (t>0 && t<1) cuts.push(t);
    }
  }
  cuts.sort((x,y)=>x-y);
  let result=Infinity;
  for (let i=1;i<cuts.length;i++) {
    const lo=cuts[i-1],hi=cuts[i];
    if (lo===hi) continue;
    let A=-dr*dr,B=-2*r*dr,C=-r*r;
    for (let k=0;k<3;k++) {
      const middle=a[k]+v[k]*(lo+hi)/2;
      const [low,high]=box[k];
      if (middle>=low && middle<=high) continue;
      const d=a[k]-(middle<low?low:high);
      A+=v[k]*v[k];
      B+=2*v[k]*d;
      C+=d*d;
    }
    const test=t=>(A*t+B)*t+C;
    result=min(result,test(lo),test(hi));
    const stationary=-B/(2*A);
    if (A>0 && lo<stationary && stationary<hi) result=min(result,test(stationary));
  }
  return result;
}

// A deliberately tiny artificial corner crossing halfway between two
// of the earlier 25 longitudinal samples. It is not a flaw in the book.
const corner=t=>[W+Math.SQRT1_2+t-1/48,H+Math.SQRT1_2-t+1/48,R];
const coarse=min(...Array.from({length:25},(_,i)=>{
  const [x,y]=corner(i/24);
  return max(x-W,0)**2+max(y-H,0)**2-1.0001**2;
}));
const exact=clearance2(corner(0),corner(1),1.0001,1.0001,leaf);
assert(coarse>0 && exact<0 && abs(exact-(1-1.0001**2))<eps);

const home=pose(22);
const points=rig=>[rig.foot,rig.top,...rig.hands.flatMap(h=>h.points)];
const discrepancy=(a,b)=>max(...points(a).map((p,i)=>distance(p,points(b)[i])));
const reference=home.hands[0].points;
const lengths=reference.slice(1).map((p,i)=>distance(p,reference[i]));
const fingerDesk=rig=>min(...rig.hands.flatMap(h=>h.points.map((p,i)=>p[1]-h.radii[i])));
const stats=()=>({poses:0,bones:0,bookDesk:Infinity,fingerDesk:Infinity,
  halfSpace:Infinity,ownLeaf2:Infinity,otherLeaf2:Infinity,spine2:Infinity,
  maxLengthError:0,maxPadError:0,maxFootShift:0});
function verify(rig,report) {
  assert(rig.degrees>=22-eps && rig.degrees<=90+eps);
  report.poses++;
  report.fingerDesk=min(report.fingerDesk,fingerDesk(rig));
  report.bookDesk=min(report.bookDesk,rig.foot[1]-R,rig.top[1]-R);
  report.maxFootShift=max(report.maxFootShift,distance(rig.foot,home.foot));
  for (const hand of rig.hands) {
    const {place,points:p,radii:r,joints:j,side}=hand;
    for (const x of leaf[0]) for (const y of leaf[1]) for (const z of leaf[2])
      report.bookDesk=min(report.bookDesk,place(x,y,z)[1]);
    const pad=place(W-20,H-11,-R);
    report.maxPadError=max(report.maxPadError,abs(distance(p.at(-1),pad)-r.at(-1)));
    // Project into the other leaf's frame as well. Its unit basis comes
    // from the model rather than an independent copy of its angle formula.
    const other=rig.hands.find(h=>h.side!==side);
    const basis=[[1,0,0],[0,1,0],[0,0,1]].map(a=>sum(other.place(...a),rig.foot,-1));
    const q=p.map(point=>basis.map(axis=>dot(sum(point,rig.foot,-1),axis)));
    for (let i=0;i<p.length;i++) report.halfSpace=min(report.halfSpace,side*p[i][0]-r[i]);
    for (let i=0;i<lengths.length;i++) {
      report.bones++;
      report.maxLengthError=max(report.maxLengthError,abs(distance(p[i],p[i+1])-lengths[i]));
      report.ownLeaf2=min(report.ownLeaf2,clearance2(j[i],j[i+1],r[i],r[i+1],leaf));
      report.otherLeaf2=min(report.otherLeaf2,clearance2(q[i],q[i+1],r[i],r[i+1],leaf));
      report.spine2=min(report.spine2,clearance2(j[i],j[i+1],R+r[i],R+r[i+1],spine));
    }
  }
  assert(min(report.fingerDesk,report.bookDesk,report.ownLeaf2,report.otherLeaf2,report.spine2)>=-eps);
  assert(report.halfSpace>0);
  assert(max(report.maxLengthError,report.maxPadError,report.maxFootShift)<eps);
}
const sweep=stats();
let crossing;
for (let i=0;i<=1360;i++) {
  const degrees=22+i/20;
  verify(pose(degrees),sweep);
  if (!crossing && fingerDesk(pose(degrees,true))<0) crossing=degrees;
}
assert(crossing && fingerDesk(pose(90,true))<0);
let low=crossing-.05,high=crossing;
for (let i=0;i<36;i++) {
  const mid=(low+high)/2;
  if (fingerDesk(pose(mid,true))<0) high=mid;
  else low=mid;
}

// A reversal brakes along the same arc, then starts towards its new end.
// Freeze keeps both the current pose and the remaining segment times. No
// elapsed wall time is applied on resume. Rates are test inputs only.
const acceleration=120,speed=34;
function track() {
  let angle=22,velocity=0,paused=false;
  const queue=[];
  function go(target) {
    queue.length=0;
    const brake=abs(velocity)/acceleration;
    const stop=angle+velocity*brake/2;
    if (brake) queue.push({seconds:brake,a:-sign(velocity)*acceleration});
    const arc=abs(target-stop),direction=sign(target-stop);
    if (arc>eps) {
      const peak=min(speed,sqrt(acceleration*arc)),rise=peak/acceleration;
      const flat=arc/peak-rise;
      queue.push({seconds:rise,a:direction*acceleration});
      if (flat>0) queue.push({seconds:flat,a:0});
      queue.push({seconds:rise,a:-direction*acceleration});
    }
  }
  function tick(seconds) {
    if (!paused) while (queue.length && seconds>0) {
      const part=queue[0],dt=min(seconds,part.seconds);
      angle+=velocity*dt+part.a*dt*dt/2;
      velocity+=part.a*dt;
      seconds-=dt;
      part.seconds-=dt;
      if (part.seconds<=1e-12) queue.shift();
    }
    if (!queue.length) velocity=0;
    assert(abs(velocity)<=speed+eps);
    return pose(angle);
  }
  return {go,tick,freeze:value=>{paused=value;},idle:()=>!queue.length};
}
const paths=stats(),cases=[];
for (const [clock,steps] of Object.entries({regular:[1/60],irregular:[.011,.034,.12,.026,.051,.19]})) {
  for (const interrupt of [.22,.65,1.26,1.78,2.16,2.5]) {
    const trial=track(),events=[];
    let last=home,n=0,maxJump=0;
    const step=seconds=>{
      const rig=trial.tick(seconds);
      verify(rig,paths);
      assert(abs(rig.degrees-last.degrees)<=speed*seconds+eps);
      last=rig;
    };
    const run=duration=>{
      while (duration>1e-10) {
        const dt=min(duration,steps[n++%steps.length]);
        step(dt);
        duration-=dt;
      }
    };
    const change=(name,action)=>{
      const before=last;
      action();
      step(0);
      maxJump=max(maxJump,discrepancy(before,last));
      events.push([name,round(last.degrees),round(last.turn)]);
    };
    trial.go(90);
    run(interrupt);
    change('freeze',()=>trial.freeze(true));
    const frozen=last;
    step(30);
    assert.equal(discrepancy(frozen,last),0);
    change('return',()=>{trial.freeze(false);trial.go(22);});
    run(.45);
    change('lower-again',()=>trial.go(90));
    run(3);
    assert(trial.idle() && abs(last.degrees-90)<eps);
    trial.go(22);
    run(3);
    const returnError=discrepancy(last,home);
    assert(trial.idle() && returnError<eps && maxJump<eps);
    cases.push({clock,interrupt,events,maxJump:round(maxJump),returnError:round(returnError)});
  }
}
console.log(JSON.stringify({status:'PASS',angleStep:.05,tolerance:eps,sweep,paths,
  controls:{fixedGripCrossingDegrees:round(high),fixedGripAt90:fingerDesk(pose(90,true)),
    artificialCorner:{sampledClearance2:round(coarse),exactClearance2:round(exact)}},
  speed,acceleration,frozenSeconds:30,cases}));
