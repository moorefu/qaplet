import {check,stop,unexpected} from 'host:abort';
const timed=AbortSignal.timeout(60000);timed.addEventListener('abort',unexpected);
const target=new EventTarget();target.addEventListener('work',()=>stop());target.addEventListener('work',unexpected);check(3);
target.dispatchEvent(new Event('work'));unexpected();
