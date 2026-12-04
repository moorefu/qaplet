import {EventEmitter} from 'node:events';
import {check,role} from 'host:abort';
if(EventEmitter.defaultMaxListeners!==10)throw new Error('per-Runtime default leaked');
if(role===0){
 function limit(fn){let error;try{fn()}catch(value){error=value}if(!(error instanceof RangeError)||error.code!=='ERR_QAPLET_LIMIT')throw new Error('warning default bypassed hard cap');}
 const listener=()=>{};EventEmitter.defaultMaxListeners=0;
 const target=new EventTarget();target.addEventListener('a',listener);target.addEventListener('b',listener);limit(()=>target.addEventListener('c',listener));check(2);
 target.removeEventListener('a',listener);target.removeEventListener('b',listener);check(0);
 EventEmitter.defaultMaxListeners=Infinity;const emitter=new EventEmitter();if(emitter.getMaxListeners()!==Infinity)throw new Error('EE shared accessor');
 emitter.on('a',listener);emitter.on('b',listener);limit(()=>emitter.on('c',listener));check(2);emitter.removeAllListeners();check(0);
}else{if(role!==1)throw new Error('Host role');check(0);}
