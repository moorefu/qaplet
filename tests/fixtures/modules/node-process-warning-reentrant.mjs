import process from 'node:process';
import EventEmitter from 'node:events';
const printer=process.rawListeners('warning')[0];
if(typeof printer!=='function') throw new Error('actual printer');
const first=new EventEmitter(),second=new EventEmitter();first.setMaxListeners(1);second.setMaxListeners(1);
let count=0,inside=false;
const delivered=new Promise(resolve=>process.on('warning',function(warning){
  if(this!==process || inside) throw new Error('warning receiver or reentrant delivery');
  inside=true;++count;
  if(count===1){
    if(warning.emitter!==first) throw new Error('first queue identity');
    second.on('second',()=>{});second.on('second',()=>{});
  }else{
    if(count!==2 || warning.emitter!==second) throw new Error('nested queue identity');
    resolve();
  }
  inside=false;
}));
first.on('first',()=>{});first.on('first',()=>{});
process.removeListener('warning',printer);process.on('warning',printer);
await delivered;if(count!==2) throw new Error('warning queue count');
