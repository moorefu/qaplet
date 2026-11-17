const out=[], target=new EventTarget();
function same(){out.push('same')}
target.addEventListener('x',same);target.addEventListener('x',same,true);target.removeEventListener('x',same,false);
target.dispatchEvent(new Event('x'));if(out.join(',')!=='same')throw new Error('capture identity');target.removeEventListener('x',same,{capture:true});
const mutation=new EventTarget(), sequence=[];const late=()=>sequence.push('late');
mutation.addEventListener('x',()=>{sequence.push('first');mutation.addEventListener('x',late)});mutation.addEventListener('x',()=>sequence.push('second'));
mutation.dispatchEvent(new Event('x'));if(sequence.join(',')!=='first,second,late')throw new Error('live dispatch traversal');
const once=new EventTarget();let n=0;once.addEventListener('x',()=>{n++;once.dispatchEvent(new Event('x'))},{once:true});once.dispatchEvent(new Event('x'));if(n!==1)throw new Error('once reentry');
const stop=new EventTarget();let stopped=0;stop.addEventListener('x',event=>{stopped++;event.stopImmediatePropagation()});stop.addEventListener('x',()=>stopped++);const reused=new Event('x');stop.dispatchEvent(reused);stop.dispatchEvent(reused);if(stopped!==1)throw new Error('stop immediate state');
const passive=new EventTarget(), event=new Event('x',{cancelable:true,bubbles:true,composed:true});
passive.addEventListener('x',function(value){if(value.composedPath()[0]!==this || value.eventPhase!==Event.AT_TARGET)throw new Error('event path');value.preventDefault();value.stopPropagation()},{passive:true});
let after=0;passive.addEventListener('x',()=>after++);
if(!passive.dispatchEvent(event)||event.defaultPrevented||after!==1||event.composedPath().length)throw new Error('passive or propagation');
event.preventDefault();if(!event.defaultPrevented || event.returnValue)throw new Error('prevent default');
event.initEvent('again',false,false);if(event.type!=='again'||event.defaultPrevented||event.target!==passive||event.bubbles||event.cancelable)throw new Error('event reinitialization');
const object={calls:0,handleEvent(){this.calls++}};target.addEventListener('object',object);target.dispatchEvent(new Event('object'));target.removeEventListener('object',object);if(object.calls!==1)throw new Error('object listener receiver');
const recursive=new EventTarget(), current=new Event('recursive');let recursion;
recursive.addEventListener('recursive',()=>{try{recursive.dispatchEvent(current)}catch(error){recursion=error}});recursive.dispatchEvent(current);
if(!(recursion instanceof Error)||recursion.code!=='ERR_EVENT_RECURSION')throw new Error('recursive event error');
for(const [fn,code] of [[()=>target.dispatchEvent(1),'ERR_INVALID_ARG_TYPE'],[()=>target.addEventListener('x',1),'ERR_INVALID_ARG_TYPE'],[()=>target.addEventListener('x'),'ERR_MISSING_ARGS'],[()=>target.removeEventListener('x'),'ERR_MISSING_ARGS']]) {
 let error;try{fn()}catch(value){error=value}if(!(error instanceof TypeError)||error.code!==code)throw new Error('event validation error shape');
}
for(const name of ['Event','EventTarget','AbortController','AbortSignal','DOMException'])if(Object.getOwnPropertyDescriptor(globalThis,name).enumerable)throw new Error('global descriptor');
