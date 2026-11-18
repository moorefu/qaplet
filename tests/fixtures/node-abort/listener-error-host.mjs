import {check,unexpected} from 'host:abort';
const target=new EventTarget(), error=new TypeError('listener failure');error.code='ERR_EVENT_FIXTURE';
target.addEventListener('work',()=>{throw error});target.addEventListener('work',()=>check(2));
try{target.dispatchEvent(new Event('work'))}catch{unexpected()}
check(2);
