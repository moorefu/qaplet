import {check,unexpected} from 'host:abort';
const timed=AbortSignal.timeout(60000);timed.addEventListener('abort',unexpected);
const target=new EventTarget();target.addEventListener('work',unexpected);check(2);
const retained=[];try{for(;;)retained.push(new Array(8192).fill('held'))}catch{}
unexpected();
