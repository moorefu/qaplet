import timers from 'node:timers/promises';
import {setTimeout as sleep,setImmediate as immediate} from 'node:timers/promises';
const check=(ok,label)=>{if(!ok)throw new Error(label);};
check(timers.setTimeout===sleep && timers.setImmediate===immediate,'Promise exports');
const value={};
check(await sleep(1,value)===value && await immediate(value)===value,'Promise value identity');
check(await sleep()===undefined && await immediate()===undefined,'omitted value');
for(const schedule of [thenable=>sleep(1,thenable),immediate]){
  const marks=[];
  const thenable={then(resolve){resolve(value);queueMicrotask(()=>marks.push('queued'));}};
  await schedule(thenable).then(result=>{
    check(result===value,'assimilated thenable identity');
    marks.push('then');
  });
  check(marks.join(',')==='then,queued','thenable microtask order: '+marks.join(','));
}
async function rejected(call,name,code,identity){
  let promise;try{promise=call();}catch{throw new Error('Promise validation synchronously threw');}
  check(promise instanceof Promise && !('ref' in promise),'Promise return shape');
  let error;try{await promise;}catch(e){error=e;}
  check(error && (identity?error===identity:error.name===name && error.code===code),'Promise rejection');
}
for(const delay of ['1',null,1n,Symbol('delay')])await rejected(()=>sleep(delay),'TypeError','ERR_INVALID_ARG_TYPE');
for(const options of [null,[],true,17,()=>{}])for(const call of [()=>sleep(1,0,options),()=>immediate(0,options)])await rejected(call,'TypeError','ERR_INVALID_ARG_TYPE');
for(const ref of [null,0,1,'yes',{}])for(const call of [()=>sleep(1,0,{ref}),()=>immediate(0,{ref})])await rejected(call,'TypeError','ERR_INVALID_ARG_TYPE');
for(const signal of [null,{},17])await rejected(()=>sleep(1,0,{signal}),'TypeError','ERR_INVALID_ARG_TYPE');
for(const call of [options=>sleep(1,0,options),options=>immediate(0,options)]){
  const trace=[],signal=new AbortController().signal;
  await call({get signal(){trace.push('signal');return signal;},get ref(){trace.push('ref');return true;}});
  check(trace.join(',')==='signal,signal,ref,ref,signal,ref','option getter order');
  const thrown={};await rejected(()=>call({get signal(){throw thrown;}}),null,null,thrown);
  const duckTrace=[];
  await call({signal:{aborted:false,addEventListener(type,callback,options){check(type==='abort' && options && typeof options==='object','duck registration');duckTrace.push('add');},removeEventListener(type,callback){check(type==='abort' && typeof callback==='function','duck removal');duckTrace.push('remove');}}});
  check(duckTrace.join(',')==='add,remove','duck signal accepted protocol');
}
for(const schedule of [options=>sleep(1,value,options),options=>immediate(value,options)]){
  const {signal}=new AbortController();
  const add=signal.addEventListener,remove=signal.removeEventListener;
  const expected=new Error('inherited capture getter');
  let listener, removals=0, ordinaryFailure;
  signal.addEventListener=function(type,callback,options){
    check(this===signal && type==='abort' && typeof callback==='function','private registration call');
    listener=callback;
    return add.call(this,type,callback,options);
  };
  signal.removeEventListener=function(type,callback){
    check(this===signal && type==='abort' && callback===listener && arguments.length===2,'default cleanup call');
    ++removals;
    return remove.call(this,type,callback);
  };
  Object.defineProperty(Object.prototype,'capture',{configurable:true,get(){throw expected;}});
  try{
    try{new EventTarget().addEventListener('event',()=>{},{})}catch(error){ordinaryFailure=error;}
    check(ordinaryFailure===expected,'ordinary inherited capture getter');
    check(await schedule({signal})===value && removals===1,'isolated timer options and cleanup');
  }finally{
    delete Object.prototype.capture;
  }
}
const early=new AbortController(),reason={why:'early'};early.abort(reason);
let error;try{await sleep(1,0,{signal:early.signal});}catch(e){error=e;}
check(error?.name==='AbortError' && error.code==='ABORT_ERR' && error.cause===reason,'already aborted cause');
const pending=new AbortController(),pendingReason={why:'pending'};
pending.signal.addEventListener('abort',event=>event.stopImmediatePropagation(),{once:true});
const cancelled=sleep(50,value,{signal:pending.signal});
pending.abort(pendingReason);pending.abort({why:'second'});
try{await cancelled;throw new Error('abort fulfilled');}catch(e){check(e.name==='AbortError' && e.code==='ABORT_ERR' && e.cause===pendingReason,'pending resistant abort');}
const pendingImmediate=new AbortController();
const cancelledImmediate=immediate(value,{signal:pendingImmediate.signal});
pendingImmediate.abort(pendingReason);
await rejected(()=>cancelledImmediate,'AbortError','ABORT_ERR');
const after=new AbortController();let fulfilled=0,rejectedCount=0;
const done=immediate(value,{signal:after.signal}).then(v=>{fulfilled++;return v;},e=>{rejectedCount++;throw e;});
check(await done===value,'immediate result');after.abort(reason);await Promise.resolve();
check(fulfilled===1 && rejectedCount===0,'settlement at most once');
const keeper=setTimeout(()=>{},50);
check(await sleep(1,value,{ref:false})===value && await immediate(value,{ref:false})===value,'unref Promise with keeper');
clearTimeout(keeper);
