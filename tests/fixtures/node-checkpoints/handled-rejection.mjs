import {mark} from 'host:checkpoints';
const rejected=Promise.reject(42);queueMicrotask(()=>rejected.catch(()=>{mark('handled');process.nextTick(()=>mark('tail'));}));
