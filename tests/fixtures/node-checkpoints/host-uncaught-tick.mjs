import {mark} from 'host:checkpoints';
import {onEvent} from 'qaplet:events';
const forbidden=()=>mark('forbidden');onEvent(forbidden);
process.nextTick(()=>{process.nextTick(forbidden);Promise.resolve().then(forbidden);queueMicrotask(forbidden);throw new TypeError('uncaught callback');});
process.nextTick(forbidden);
await new Promise(()=>{});
