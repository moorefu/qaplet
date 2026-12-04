const c = new AbortController(), s = c.signal;
if (s !== c.signal || !(s instanceof EventTarget) || s.aborted || s.reason !== undefined || s.onabort !== null) throw new Error('initial signal');
s.throwIfAborted();
const reason = {reason:'identity'}, order=[];
s.onabort = e => order.push(e.type === 'abort' && e.target === s && e.isTrusted ? 'attribute' : 'bad');
s.addEventListener('abort',function(e){order.push(this === s && s.aborted && s.reason === reason ? 'listener' : 'bad')},{once:true});
c.abort(reason);c.abort('ignored');
if (!s.aborted || s.reason !== reason || order.join(',') !== 'attribute,listener') throw new Error('reason or repeat');
try{s.throwIfAborted();throw new Error('missing throw')}catch(e){if(e !== reason)throw e;}
const already = AbortSignal.abort();
if (!already.aborted || !(already.reason instanceof DOMException) || already.reason.name !== 'AbortError' || already.reason.code !== 20) throw new Error('default reason');
try{new AbortSignal();throw new Error('illegal constructor')}catch(e){if(!(e instanceof TypeError) || e.code !== 'ERR_ILLEGAL_CONSTRUCTOR')throw e;}
const t = new EventTarget(), source=new AbortController();let calls=0;
source.signal.addEventListener('abort',e=>e.stopImmediatePropagation());
t.addEventListener('work',()=>calls++,{signal:source.signal});
source.abort();t.dispatchEvent(new Event('work'));
t.addEventListener('work',()=>calls++,{signal:already});t.dispatchEvent(new Event('work'));
if(calls)throw new Error('abort option cleanup or already aborted registration');
