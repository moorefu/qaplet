import process from 'node:process';
import EventEmitter from 'node:events';
import {observe} from 'host:process07';
const emitter=new EventEmitter();emitter.setMaxListeners(1);
const delivered=new Promise(resolve=>process.once('warning',warning=>{
  if(warning.name!=='MaxListenersExceededWarning' || warning.emitter!==emitter || warning.count!==2) throw new Error('IGNORE warning event');
  resolve();
}));
emitter.on('event',()=>{});emitter.on('event',()=>{});await delivered;observe();
