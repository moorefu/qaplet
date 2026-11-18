// Constructor/prestate only: actual held-ref timeout delivery uses the public C host.
const timed=AbortSignal.timeout(2);if(timed.aborted || timed.reason!==undefined)throw new Error('timeout initial state');
const reason={identity:1}, c=new AbortController(), a=AbortSignal.any([c.signal]), b=AbortSignal.any(new Set([a]));
const order=[];
a.addEventListener('abort',()=>order.push('a'));b.addEventListener('abort',()=>order.push('b'));
c.signal.addEventListener('abort',()=>{if(!a.aborted || !b.aborted)throw new Error('dependent state');order.push('source')});
c.abort(reason);
if(a.reason!==reason || b.reason!==reason || order.join(',')!=='source,a,b')throw new Error('dependent order');
const first=AbortSignal.abort('first'), second=AbortSignal.abort('second');
if(AbortSignal.any([first,second]).reason!=='first')throw new Error('pre-aborted order');
try{AbortSignal.any([first,1]);throw new Error('missing validation')}catch(e){if(!(e instanceof TypeError) || e.code!=='ERR_INVALID_ARG_TYPE')throw e;}
for(const value of [-1,1.5,Infinity]){try{AbortSignal.timeout(value);throw new Error('missing delay validation')}catch(e){if(!(e instanceof RangeError) || e.code!=='ERR_OUT_OF_RANGE')throw e;}}
const manual=new AbortController(), result=AbortSignal.any([manual.signal]);let n=0;
result.addEventListener('abort',()=>n++);manual.signal.dispatchEvent(new Event('abort'));
if(result.aborted || n)throw new Error('manual event changed abort state');
manual.abort('real');if(!result.aborted || result.reason!=='real' || n!==1)throw new Error('real abort not delivered');
