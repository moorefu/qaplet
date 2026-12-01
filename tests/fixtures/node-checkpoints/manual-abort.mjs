process.exitCode=1;
const trace=[];const esm=typeof require==='undefined';
const controller=new AbortController();
controller.signal.addEventListener('abort',()=>{trace.push('callback');process.nextTick(()=>trace.push('tick'));Promise.resolve().then(()=>trace.push('promise'));queueMicrotask(()=>trace.push('microtask'));});
controller.abort();trace.push('return');
if(trace.join(',')!=='callback,return')throw Error('synchronous abort manufactured checkpoint');
process.nextTick(()=>queueMicrotask(()=>{if(trace.join(',')!==(esm?'callback,return,promise,microtask,tick':'callback,return,tick,promise,microtask'))throw Error('manual abort relative order');process.exitCode=0;}));
