'use strict';
const fs=require('node:fs'),vm=require('node:vm'),path=require('node:path'),assert=require('node:assert/strict');
const JA={spring:{}};
vm.runInNewContext(fs.readFileSync(path.join(__dirname,'../src/board.js'),'utf8'),{JA});
const S=JA.spring,{position,play,think,list,scores}=S.board;
assert.equal(list(position('flip')).join(','),'19,26,37,44');
const first=position('flip');assert.ok(play(first,19));assert.equal(scores(first).join(','),'4,1');
assert.ok(!play(first,19)&&!play(first,0));
for(const step of [1,11,12,10]){
 const b=position('five');
 for(let i=0;i<4;i++){
   assert.ok(play(b,16+i*step));assert.ok(play(b,105+i));
 }
 assert.ok([16-step,16+4*step].includes(think(b,true,0)));
 assert.ok(play(b,16+4*step));assert.equal(b.win,1);assert.equal(b.line.length,5);
}
let count=0,skips=0,moves=0;
for(const kind of ['five','flip'])for(let seed=0;seed<12;seed++){
 const b=position(kind),board={kind,me:1,hard:true,moves:[],seed};
 while(!b.win){
   const side=b.turn;
   const i=think(b,!!((seed+side)%3),seed*177+b.last*31);
   assert.ok(play(b,i));board.moves.push(i);moves++;
   if(!b.win&&b.turn===side)skips++;
 }
 assert.ok(S.boardValid({board,atTable:true},true));
 assert.ok(!S.boardValid({board,atTable:true},false));
 assert.ok(!S.boardValid({board:{...board,moves:[...board.moves,0]}},true));
 if(kind==='flip'){
   const [x,y]=scores(b);assert.equal(b.win,x===y?3:x>y?1:2);
 }
 count++;
}
console.log({count,moves,skips});
