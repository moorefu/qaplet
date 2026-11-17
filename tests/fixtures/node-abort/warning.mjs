const target=new EventTarget(), signal=new AbortController().signal;
const listeners=[];let calls=0;
for(let index=0;index<12;index++) {
 const listener=()=>calls++;listeners.push(listener);
 target.addEventListener('change',listener);signal.addEventListener('abort',()=>{});
}
target.dispatchEvent(new Event('change'));
if(calls!==12)throw new Error('warning threshold became a hard cap');
for(const listener of listeners)target.removeEventListener('change',listener);
