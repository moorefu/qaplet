import {arm,forbidden} from 'host:allocation';
const callback=()=>forbidden();arm();try{process.nextTick(callback);}catch{}forbidden();
