'use strict';
const fs=require('node:fs'),vm=require('node:vm'),path=require('node:path'),assert=require('node:assert/strict');
const JA={};
for(const file of ['yard-story','yard-nights','yard-pair','yard']){
  vm.runInNewContext(fs.readFileSync(path.join(__dirname,'../src',file+'.js'),'utf8'),{JA});
}
const Y=JA.yard,B=JA.yardBook,copy=x=>JSON.parse(JSON.stringify(x));
const maps=new Set(),saved=[],last=new Set();
assert.equal(B.chapters.length,12);
assert.equal(new Set(B.pair.flat()).size,36);
assert.equal(new Set(B.nights.flat()).size,84);
assert(B.nights.every(w=>w.length===7));
assert(B.chapters.every((c,i)=>c.length===5&&c[1].split('|').length+1<=10&&c.slice(2).every(o=>o[1]&&(i===11||o[2]))));
function check(w){assert(Y.valid(copy(w)),JSON.stringify(w))}
function open(w,pick){
  assert(Y.pending(w));check(w);
  assert(!Y.night(w)&&!Y.tend(w,0));
  assert(Y.choose(w,pick));check(w);
  assert(!Y.choose(w,pick));w.reply=false;check(w);
}
for(let j=0;j<4;j++){
  let w=Y.fresh(j%3);
  for(let d=0;d<84;d++){
    assert.equal(w.day,d);check(w);
    if(Y.pending(w))open(w,j===3&&d===83?1:j%3);
    if(j===0){
      const {answer,lines,steps,n,clues}=Y.rainMap(d);
      maps.add(answer);
      assert.equal(steps.length,n*n);
      // Check a second implementation of the clues. Verify that every hint is forced.
      const seq=Array.from({length:2**n},(_,i)=>i.toString(2).padStart(n,'0'));
      const label=b=>(b.match(/1+/g)||[]).map(v=>v.length).join(' ')||'0';
      const used=new Set();
      for(const [k,l] of steps){
        const p=lines[l],opts=seq.filter(b=>label(b)===clues[l]&&p.every((a,i)=>!used.has(a)||b[i]===answer[a]));
        assert(opts.length&&opts.every(b=>b[p.indexOf(k)]===answer[k]));
        used.add(k);
        if(!w.done)Y.mark(w,k,true);
        check(w);
      }
      assert(w.done&&!w.grid);assert.equal(used.size,n*n);
      const coins=w.coin;Y.mark(w,0,true);assert.equal(w.coin,coins);
    }
    if(j<3){
      if(d%2===0)Y.help(w,1);
      for(let i=0;i<12&&w.left;i++){
        w.seed=(i+d)%8;
        if(!w.beds[i]&&w.coin<Y.crops[w.seed][2])w.seed=0;
        Y.tend(w,i);check(w);
      }
      Y.help(w,0)||Y.help(w,2);assert(!Y.help(w,2));
      for(let i=0;i<8;i++)if(Y.startWork(w,(d+i)%8)){
        while(Y.helpWork(w))check(w);
        assert(Y.make(w,(d+i)%8,!!(d%2)));break;
      }
      Y.deliver(w);assert(!Y.deliver(w));check(w);
    }
    w=copy(w);assert(Y.night(w));check(w);
  }
  assert(!Y.night(w)&&!Y.choose(w,0));
  assert.equal(Y.ending(w),j);last.add(Y.ending(w));
  assert.equal(Y.tally(w,'rain'),j?0:84);
  saved.push({yard:w,end:B.endings[j][0]});
}
assert.equal(maps.size,84);assert.equal(last.size,4);
const w=Y.fresh();open(w,0);w.coin=0;w.seed=0;
Y.tend(w,1);Y.tend(w,0);assert.equal(w.coin,0);
Y.night(w);Y.help(w,0);Y.night(w);
assert(Y.ready(w.beds[0]));Y.help(w,1);assert.equal(w.stock[0],2);
w.seed=1;Y.tend(w,0);w.seed=4;Y.tend(w,1);
Y.night(w);Y.help(w,0);Y.night(w);
Y.tend(w,0);assert.equal(w.stock[1],2);check(w);
for(const [i,[a,b]] of Y.recipes.entries()){
  const part=copy(w);
  part.stock[a]=part.stock[b]=1;
  assert(Y.startWork(part,i));assert(!Y.make(part,i));check(part);
  assert(Y.swap(part,1,2));assert(!Y.swap(part,0,-1));
  while(Y.helpWork(part))check(part);
  assert(Y.make(part,i));assert(!Y.make(part,i));assert(!part.stock[a]&&!part.stock[b]);check(part);
}
for(const patch of [{grid:'abc'},{day:65},{picks:[7]},{help:'0'},{coin:-1},{stock:[1]},{beds:[{}]},{reports:[{}]}])assert(!Y.valid({...w,...patch}));
assert(Y.valid(undefined));
if(process.argv.includes('--journal'))console.log(JSON.stringify({saved,crops:Y.crops.map(v=>v[0]),crafts:Y.recipes.map(v=>v[2]),chapters:B.chapters.map(v=>v[0])}));
else console.log('84 solvable rain maps, 336 day transitions, four endings, eight crafts, companions and corrupt saves passed.');
