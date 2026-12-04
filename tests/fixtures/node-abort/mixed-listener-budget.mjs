import EventEmitter,{EventEmitter as Named} from 'node:events';
import * as events from 'node:events';
import {check} from 'host:abort';
if(EventEmitter!==Named || 'EventTarget' in events)throw new Error('builtin/global identity');
const emitter=new EventEmitter(), target=new EventTarget();if(target instanceof EventEmitter || emitter instanceof EventTarget)throw new Error('contracts were conflated');
let calls=0;const listener=()=>calls++;
emitter.on('one',listener);target.addEventListener('a',listener);target.addEventListener('b',listener);check(3);
let refused;try{emitter.on('two',listener)}catch(error){refused=error}
if(!(refused instanceof RangeError)||refused.code!=='ERR_QAPLET_LIMIT')throw new Error('shared EE/ET limit');check(3);
target.removeEventListener('b',listener);check(2);emitter.on('two',listener);check(3);
emitter.emit('one');target.dispatchEvent(new Event('a'));if(calls!==2)throw new Error('accepted mixed listeners');check(3);
