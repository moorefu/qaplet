import {check} from 'host:abort';
// Executed only by the separately labelled engine-GC consumer.
function option(){const source=new AbortController(),owner=new EventTarget();owner.addEventListener('work',()=>{},{signal:source.signal});return {source,reference:new WeakRef(owner)};}
function weakSource(){const source=new AbortController(),result=AbortSignal.any([source.signal]),listener=()=>{};result.addEventListener('abort',listener);return {source:new WeakRef(source.signal),reference:new WeakRef(result),listener};}
function observed(){const source=new AbortController(),result=AbortSignal.any([source.signal]);result.addEventListener('abort',()=>{});return {source,reference:new WeakRef(result)};}
function timeout(){const value=AbortSignal.timeout(60000),listener=()=>{};value.addEventListener('abort',listener);return {reference:new WeakRef(value),listener};}
function selfReason(){const source=new AbortController();source.abort(source.signal);return new WeakRef(source.signal);}
function eventCycle(){const owner=new EventTarget(),event=new Event('cycle');owner.addEventListener('cycle',()=>event.defaultPrevented);owner.dispatchEvent(event);return [new WeakRef(owner),new WeakRef(event)];}
function unused(){return new WeakRef(AbortSignal.timeout(60000));}
function initialNull(){const value=AbortSignal.timeout(60000);value.onabort=null;return new WeakRef(value);}
function cleared(){const value=AbortSignal.timeout(60000);value.onabort=()=>{};value.onabort=null;return new WeakRef(value);}
const self=selfReason(),cycle=eventCycle();
const owned=option(),weak=weakSource(),following=observed(),timed=timeout(),unobserved=unused(),placeholder=initialNull(),removed=cleared();
async function collect(){for(let index=0;index<12;index++)await Promise.resolve();}
await collect();
if(self.deref() || cycle[0].deref() || cycle[1].deref() || owned.reference.deref() || weak.source.deref() || unobserved.deref() || removed.deref())throw new Error('unwanted signal/target retention');
if(!weak.reference.deref() || !following.reference.deref() || !timed.reference.deref() || !placeholder.deref())throw new Error('observed signal lost required retention');
weak.reference.deref().removeEventListener('abort',weak.listener);
following.source.abort('done');
timed.reference.deref().removeEventListener('abort',timed.listener);
await collect();
if(weak.reference.deref() || following.reference.deref() || timed.reference.deref())throw new Error('completed/removed retention not released');
// Only the intentionally retained placeholder and its native timer remain.
check(1,2);
