import {arm,forbidden} from 'host:allocation';
const callback=()=>forbidden();arm();try{for(;;)queueMicrotask(callback);}catch{}forbidden();
