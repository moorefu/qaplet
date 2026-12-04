import {mark} from 'host:checkpoints';
import {onEvent} from 'qaplet:events';
const forbidden=()=>mark('forbidden');onEvent(forbidden);
queueMicrotask(()=>{process.nextTick(forbidden);Promise.resolve().then(forbidden);queueMicrotask(forbidden);throw new TypeError('uncaught callback');});
queueMicrotask(forbidden);
await new Promise(()=>{});
