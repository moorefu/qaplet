import process from 'node:process';
import EventEmitter from 'node:events';
const defaults=process.listeners('warning');
if(defaults.length!==1)throw new Error('actual default warning listener');
let resolve,received=0,adding=false,expected;
process.on('warning',function(warning){
  if(this!==process || adding || warning.emitter!==expected || warning.name!=='MaxListenersExceededWarning' || warning.type!=='event' || warning.count!==2)throw new Error('warning event metadata');
  ++received;resolve();
});
function warn(){expected=new EventEmitter();expected.setMaxListeners(1);adding=true;expected.on('event',()=>{});expected.on('event',()=>{});adding=false;}
let pending=new Promise(r=>{resolve=r;});warn();await pending;
process.removeListener('warning',defaults[0]);
pending=new Promise(r=>{resolve=r;});warn();await pending;
if(received!==2 || process.listeners('warning').includes(defaults[0]))throw new Error('warning listener removal');
