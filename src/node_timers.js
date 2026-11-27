(function(native,abort) {
'use strict';
const apply=Reflect.apply, define=Object.defineProperty, Type=TypeError, ErrorType=Error, trunc=Math.trunc, isArray=Array.isArray, PromiseType=Promise;
// The opaque token forwards through a genuine handle Proxy. Its marked state
// lets the engine collect a cycle even when a callback refers to its handle.
const ownerKey=Symbol('timer owner'),refKey=Symbol('timer reference');
const state=value=>value==null?undefined:native(6,value[ownerKey]);
const bad=()=>{const e=new Type('Invalid timer callback');e.code='ERR_INVALID_ARG_TYPE';return e;};
let warnedNegative=false,warnedNaN=false;
function warning(name,message){const error=new ErrorType(message);define(error,'name',{value:name,writable:true,configurable:true});native(4,name,message,error);}
function delay(value){
  let n=value===undefined?1:value*1;
  if(!(n>=1 && n<=2147483647)){
    if(n>2147483647)warning('TimeoutOverflowWarning','Timeout duration does not fit a signed 32-bit integer; it was set to 1.');
    else if(n<0 && !warnedNegative){
      warnedNegative=true;
      warning('TimeoutNegativeWarning','Negative timeout duration; it was set to 1.');
    }else if(n!==n && !warnedNaN){
      warnedNaN=true;
      warning('TimeoutNaNWarning','NaN timeout duration; it was set to 1.');
    }
    n=1;
  }
  return trunc(n);
}
function reference(value,referenced,immediate){
  const prior=value[refKey];
  if(referenced ? (immediate?prior===false:prior!==true) : prior===true){
    value[refKey]=referenced;
    const d=state(value);if(d)native(2,d.token,referenced);
  }
  return value;
}
class Timeout {
  ref(){return reference(this,true,false);}
  unref(){return reference(this,false,false);}
  hasRef(){return this[refKey];}
  refresh(){const referenced=this[refKey],d=state(this);if(d && d.kind!==2 && !d.cleared)native(3,d.token,d.delay,d.kind,d.run,referenced);return this;}
}
class Immediate {
  ref(){return reference(this,true,true);}
  unref(){return reference(this,false,true);}
  hasRef(){return !!this[refKey];}
}
function runner(d,handle){
  return ()=>{
    // The call frame owns these borrows through callback return, even if the
    // callback clears itself. The native slot remains charged independently.
    const payload=native(5,d.token,d.kind===2);
    if(d.kind===2){
      handle[refKey]=null;
      d.run=undefined;
    }
    return apply(payload[0],handle,payload[1]);
  };
}
function create(callback,ms,args,kind){
  if(typeof callback!=='function')throw bad();
  const duration=kind===2?0:delay(ms), handle=kind===2?new Immediate():new Timeout();
  const d={kind,delay:duration,cleared:false,token:undefined,run:undefined};
  define(handle,refKey,{value:true,writable:true,configurable:true});
  d.run=runner(d,handle);
  d.token=native(0,duration,kind,d.run,[callback,args],d);
  define(handle,ownerKey,{value:d.token});return handle;
}
function setTimeout(callback,ms,...args){return create(callback,ms,args,0);}
function setInterval(callback,ms,...args){return create(callback,ms,args,1);}
function setImmediate(callback,...args){return create(callback,0,args,2);}
function cancel(handle,d){
  d.cleared=true;
  if(d.kind===2)handle[refKey]=null;
  native(1,d.token);
  d.run=undefined;
}
function clearTimeout(handle){const d=state(handle);if(d && d.kind!==2)cancel(handle,d);}
function clearInterval(handle){return clearTimeout(handle);}
function clearImmediate(handle){const d=state(handle);if(d && d.kind===2)cancel(handle,d);}
const timers={setTimeout,clearTimeout,setInterval,clearInterval,setImmediate,clearImmediate};
for(const name of Object.keys(timers))define(globalThis,name,{value:timers[name],writable:true,configurable:true,enumerable:true});
function invalid(message){const error=new Type(message);error.code='ERR_INVALID_ARG_TYPE';return error;}
function abortError(reason){const error=new ErrorType('The operation was aborted',{cause:reason});error.name='AbortError';error.code='ABORT_ERR';return error;}
async function removeOnSettlement(promise,signal,onAbort){
  try{return await promise;}
  finally{abort.remove(signal,onAbort);}
}
function promiseTimer(ms,value,options,kind){
  let signal,onAbort,subscribed=false;
  const promise=new PromiseType((resolve,reject)=>{
    if(kind!==2 && typeof ms!=='number')throw invalid('Invalid delay');
    if(options===undefined)options={};
    if(options===null || typeof options!=='object' || isArray(options))throw invalid('Invalid options');
    // Validation and use are separate Oracle reads. A getter may throw or return
    // a new value each time; do not collapse these into one destructuring read.
    if(options.signal!==undefined){
      const candidate=options.signal;
      if(candidate===null || typeof candidate!=='object' || !('aborted' in candidate))throw invalid('Invalid signal');
    }
    if(options.ref!==undefined && typeof options.ref!=='boolean')throw invalid('Invalid ref');
    let ref;
    ({signal,ref=true}=options);
    if(signal?.aborted)throw abortError(signal.reason);
    const handle=create(()=>resolve(value),ms,[],kind);
    const d=state(handle);
    if(!ref){handle[refKey]=false;native(2,d.token,false);}
    if(signal){
      onAbort=()=>{cancel(handle,d);reject(abortError(signal.reason));};
      try{abort.listen(signal,onAbort);subscribed=true;}
      catch(error){
        // Registration can publish a managed listener before an override throws.
        // Preserve the setup exception if a cleanup operation also fails.
        try{abort.rollback(signal,onAbort);}catch{}
        try{cancel(handle,d);}catch{}
        throw error;
      }
    }
  });
  return subscribed?removeOnSettlement(promise,signal,onAbort):promise;
}
const promises={
  setTimeout:function setTimeout(ms=1,value,options){return promiseTimer(ms,value,options,0);},
  setImmediate:function setImmediate(value,options){return promiseTimer(0,value,options,2);}
};
return {timers,promises};
})
