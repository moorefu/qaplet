import {check} from 'host:abort';
const target=new EventTarget(), source=new AbortController(), listener=()=>{};
target.addEventListener('work',listener,{signal:source.signal});check(2);
target.addEventListener('work',listener,{signal:source.signal});check(2);
let refused;try{target.addEventListener('other',()=>{throw new Error('refused listener ran')},{signal:source.signal})}catch(error){refused=error}
if(!(refused instanceof RangeError)||refused.code!=='ERR_QAPLET_LIMIT')throw new Error('signal link admission');check(2);
target.removeEventListener('work',listener);check(0);
target.addEventListener('work',listener,{signal:AbortSignal.abort()});check(0);
target.addEventListener('once',()=>check(0),{once:true,signal:source.signal});check(2);target.dispatchEvent(new Event('once'));check(0);
const attribute=new AbortController();attribute.signal.onabort=null;check(1);attribute.signal.onabort=()=>{};attribute.signal.onabort=null;check(1);attribute.abort();check(1);
