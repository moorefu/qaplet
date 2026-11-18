import {check} from 'host:abort';
// The package-only C Host holds one genuine referenced generic native timer.
const source=new AbortController(), timed=AbortSignal.timeout(2), combined=AbortSignal.any([source.signal,timed]);
const started=new Event('start').timeStamp;let calls=0, reason;
const completed=new Promise(resolve=>combined.addEventListener('abort',function(event){
  if(this!==combined || event.target!==combined || !event.isTrusted || event.timeStamp<started)throw new Error('trusted owner event identity');
  calls++;reason=combined.reason;check(0,2);
  let refused;try{AbortSignal.timeout(1)}catch(error){refused=error}
  if(!(refused instanceof RangeError)||refused.code!=='ERR_QAPLET_LIMIT')throw new Error('in-flight timer retired early');
  resolve();
},{once:true}));
check(3,2);
await completed;
if(calls!==1 || reason!==timed.reason || !(reason instanceof DOMException) || reason.name!=='TimeoutError' || reason.code!==23)throw new Error('actual timeout reason or owner delivery');
source.abort('late');if(calls!==1 || combined.reason!==reason)throw new Error('settled twice');
check(0,1);
const again=AbortSignal.timeout(1);check(0,2);
