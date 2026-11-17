import {EventEmitter} from 'node:events';
EventEmitter.defaultMaxListeners=1;
const target=new EventTarget();target.addEventListener('work',()=>{});target.addEventListener('work',()=>{});
