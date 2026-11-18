import {EventEmitter} from 'node:events';
for(const maximum of [0,Infinity]){EventEmitter.defaultMaxListeners=maximum;const target=new EventTarget();for(let index=0;index<12;index++)target.addEventListener('work',()=>{});}
EventEmitter.defaultMaxListeners=1;const signal=new AbortController().signal;for(let index=0;index<12;index++)signal.addEventListener('abort',()=>{});
