import {EventEmitter} from 'node:events';
const target=new EventTarget();EventEmitter.defaultMaxListeners=1;target.addEventListener('work',()=>{});target.addEventListener('work',()=>{});

for(const value of [NaN,-1,'1',null]){let error;try{EventEmitter.defaultMaxListeners=value}catch(caught){error=caught}const numeric=typeof value==='number';if(!(error instanceof (numeric ? RangeError : TypeError)) || error.code!==(numeric ? 'ERR_OUT_OF_RANGE' : 'ERR_INVALID_ARG_TYPE') || EventEmitter.defaultMaxListeners!==1)throw new Error('default validation or mutation');}
