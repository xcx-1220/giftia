'use strict';
// Check dialogue generation and reachability for each distinct choice path; no browser or user saves.
const fs=require('node:fs'),vm=require('node:vm'),path=require('node:path'),assert=require('node:assert/strict');
const JA=require('../src/story');
JA.clipName=id=>JA.sites[id][0];
for(const file of ['winter','radio']){
  vm.runInNewContext(fs.readFileSync(path.join(__dirname,'../src',file+'.js'),'utf8'),{JA});
}
const W=JA.winter,results={},stats={routes:0,short:Infinity,long:0};
const choices=W.values.reduce((paths,values)=>paths.flatMap(a=>values.map(v=>a.concat(v))),[[]]);
for(const ending of Object.keys(JA.endings)){
  const counts=results[ending]={};
  for(const route of choices)for(const gap of [2,3]){
    const w={ep:0,part:0,matched:0,miss:0,help:false,roll:[],cuts:[],gap};
    const s={day:13,ending,phase:'serial',line:0,winter:w,flags:{},name:'测试昵称',tape:{title:'测试曲目'}};
    if(gap===2){s.botany={gift:{flower:0,word:'测试书签'}};s.flags.bookmark='start'}
    let length=0;
    for(w.ep=0;w.ep<6;w.ep++){
      const ep=w.ep,k=W.keys[ep],value=route[ep];
      for(const part of ([1,3].includes(ep)?[0,1]:[0])){
        w.part=part;
        if(ep===1&&part){w.roll=['lake','meal','book','tea'];w.matched=4}
        if(ep===3&&part)w.cuts=['lake','meal','gap','book','tea'];
        s.line=0;s.reply=null;
        assert.ok(W.valid(s));
        let rows=JA.lines(s);
        const i=rows.findIndex(row=>row.options);
        if(i>=0){
          const option=rows[i].options.find(a=>a[1]===value);
          assert.equal(rows[i].key,k);assert.ok(option);
          s.flags[k]=value;s.line=i;s.reply=option[2];
          assert.ok(W.valid(s));
          const branch=JA.lines(s);
          assert.equal(branch[i].text,rows[i].text);
          rows=branch;
        }
        s.line=rows.length-1;s.reply=null;
        assert.ok(W.valid(s)&&s.line<100);
        for(const line of rows){
          assert.ok(line?.text&&!line.text.includes('undefined'));
          length+=line.text.length;
        }
      }
    }
    s.phase='coda';
    assert.ok(W.valid(s));
    const id=W.outcome(s);assert.ok(W.outcomes[id]);
    counts[id]=(counts[id]||0)+1;stats.routes++;
    stats.short=Math.min(stats.short,length);stats.long=Math.max(stats.long,length);
  }
  assert.equal(Object.keys(counts).length,4);
}
console.log(JSON.stringify({status:'PASS',...stats,autumn:Object.keys(results).length,winter:Object.keys(W.outcomes).length}));
