const a=new AbortController(), b=new AbortController();
const composite=AbortSignal.any([a.signal,b.signal]);
b.abort('B');
a.abort('A');
if(!composite.aborted || composite.reason!=='A')throw new Error('unexpected unobserved reason');

const source=new AbortController(), combined=AbortSignal.any([source.signal]);
const target=new EventTarget();let calls=0;
target.addEventListener('work',()=>calls++,{signal:combined});
source.abort('cancel');
target.dispatchEvent(new Event('work'));
if(calls!==0)throw new Error('aborted composite allowed work listener');
if(!combined.aborted || combined.reason!=='cancel')throw new Error('composite abort state missing');
