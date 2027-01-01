'use strict';
// No browser, user files or live service. Sample complete routes, then prove access to each individual ending.
const fs=require('node:fs'),vm=require('node:vm'),path=require('node:path'),assert=require('node:assert/strict');
const JA=require('../src/story');
for(const file of ['winter','radio','spring','term','workshop','club','board','lamp','borrow']){
 vm.runInNewContext(fs.readFileSync(path.join(__dirname,'../src',file+'.js'),'utf8'),{JA});
}
const S=JA.spring,L=S.library;
const ids=new Set(),repeated=[],outcomes=new Set(),epilogues=new Set(),art=new Set(),speakers=new Set();
let moves=0,active=0;
for(let ep=0;ep<12;ep++)for(let level=0;level<=([5,7,9].includes(ep)?60:0);level++){
 const d=S.describe(ep,level),t=S.newTask(ep,{},level);
 let id=JSON.stringify([d.kind,d.art,d.marks,d.order?.at(-1),t]);
 if(ids.has(id))repeated.push([ep,level]);ids.add(id);
 assert.ok(S.validTask(ep,t,level));assert.equal(S.solved(ep,t,level),ep===11);
 let k=0;
 while(!S.solved(ep,t,level)){
   S.assist(ep,t,level);moves++;
   assert.ok(S.validTask(ep,t,level),JSON.stringify([ep,t]));assert.ok(++k<100);
 }
 if(level){
   const g={open:{type:d.kind,level,task:t}};
   assert.ok(S.clubValid(g,true));assert.ok(!S.clubValid(g,false));
 }
 active++;
}
for(const d of L.visits){
 assert.equal(new Set(d.map(a=>a[1])).size,3);
 assert.equal(new Set(d.map(a=>a[0])).size,3);
}
for(let g=0;g<6;g++)assert.equal(L.visits.flat().filter(v=>v[0]===g).length,6);
const stats={spring:[Infinity,0],lampTalk:[Infinity,0]},seen=new Set();
let paths=0,profiles=0;
const han=str=>(str.match(/\p{Script=Han}/gu)||[]).length;
let random=27;
const toss=()=>((random=(Math.imul(random,1664525)+1013904223)>>>0)%3);
function read(s,pick,choice=true){
 const lines=JA.lines(s),q=lines.findIndex(l=>l.options);
 assert.ok(lines[0].bg);assert.equal(lines.filter(l=>l.options).length,choice?1:0);
 if(choice){
   const line=lines[q];assert.equal(line.options.length,3);
   const [label,key,reply]=line.options[pick];assert.equal(key,String(pick));
   s.flags[line.key]=key;s.line=q;s.reply=reply;assert.ok(S.valid(s));
   assert.equal(JA.lines(s)[q].options[pick][2],reply);
   s.line=0;s.reply=null;
 }
 let length=0;
 for(const line of JA.lines(s)){
   assert.ok(line.speaker&&line.text&&!line.text.includes('undefined')&&!line.text.includes('NaN'),JSON.stringify(line));
   if(line.bg)art.add(line.bg);
   speakers.add(line.speaker);seen.add(line.text);length+=han(line.text);
   if(line.options){
     assert.equal(line.options.length,3);
     for(const [k,,v] of line.options){assert.ok(k&&v&&!v.includes('undefined'));seen.add(k);seen.add(v)}
     length+=han(line.options[pick][0]+line.options[pick][2]);
   }
 }
 return length;
}
for(const past of Object.keys(S.label))for(const rel of Object.keys(S.relations))for(const meet of Object.keys(S.meets)){
 profiles++;
 for(let run=0;run<18;run++){
   paths++;
   const w={ep:0,part:0,start:{past,rel,meet},records:[],games:{},read:[],work:null};
   const s={spring:w,flags:{},phase:'orchard',day:13,name:'青禾',pages:[],saves:[],line:0};
   assert.ok(S.valid(s));
   let n=0;
   for(;w.ep<12;w.ep++){
     s.phase='spring';w.part=0;
     n+=read(s,w.ep===11?run%3:toss());
     s.phase='springPlay';w.work=S.newTask(w.ep,s);assert.ok(S.valid(s));
     w.records.push({help:!!(run%2),moves:0,names:['一','二','三'],note:'雨停以后',ink:2,stamp:3});
     w.work=null;w.part=1;s.phase='spring';
     n+=read(s,w.ep===11?Math.floor(run/3)%3:toss());w.part=0;
   }
   s.phase='springEnd';assert.ok(S.valid(s));outcomes.add(S.ending(s));
   stats.spring=[Math.min(stats.spring[0],n),Math.max(stats.spring[1],n)];
   n=0;
   const room=w.room={day:0,post:false,past:[],tray:[-1,-1,-1],project:-1};
   for(;room.day<12;room.day++){
     const d=room.day;s.phase='lampTalk';n+=read(s,0,false);
     s.phase='borrow';
     const books=run%2?L.visits[d].map(v=>v[1]):[d,(d+1)%12,(d+2)%12];
     assert.ok(S.valid(s));room.past.push({books,project:Math.floor(run/3)%3});room.post=true;
     s.phase='lampTalk';n+=read(s,d===11?run%3:toss());room.post=false;
   }
   s.phase='library';assert.ok(S.valid(s));epilogues.add(L.closeId(s));
   if(process.argv.includes('--journal')){
     console.log(JSON.stringify({flags:s.flags,rel,room,summer:S.endings[S.ending(s)][0],lamp:L.over[L.closeId(s)][0]}));
   }
   stats.lampTalk=[Math.min(stats.lampTalk[0],n),Math.max(stats.lampTalk[1],n)];
   room.past[0].books=[0,0,1];assert.ok(!S.valid(s));
 }
}
for(const bg of art)assert.ok(['lake','boat','meal','tea','book','loom','play','night'].includes(bg)||fs.existsSync(path.join(__dirname,'../art/'+bg+'.png')),bg);
console.log(JSON.stringify({profiles,paths,active,moves,repeated,stats,uniqueSamples:han([...seen].join('')),outcomes:[...outcomes],epilogues:[...epilogues],speakers:[...speakers]}));
assert.equal(outcomes.size,6);assert.equal(epilogues.size,4);assert.equal(repeated.length,0);
