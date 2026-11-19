(function(native,abort) {
'use strict';
const apply=Reflect.apply, define=Object.defineProperty, Type=TypeError, ErrorType=Error, trunc=Math.trunc, isArray=Array.isArray, PromiseType=Promise;
const states=new WeakMap(), get=WeakMap.prototype.get, set=WeakMap.prototype.set;
const state=value=>apply(get,states,[value]);
const bad=()=>{const e=new Type('Invalid timer callback');e.code='ERR_INVALID_ARG_TYPE';return e;};
function receiver(value){const d=state(value);if(!d)throw new Type('Invalid timer receiver');return d;}
function warning(name,message){const error=new ErrorType(message);define(error,'name',{value:name,writable:true,configurable:true});native(4,name,message,error);}
function delay(value){
  let n=value===undefined?1:value*1;
  if(!(n>=1 && n<=2147483647)){
    if(n>2147483647)warning('TimeoutOverflowWarning','Timeout duration does not fit a signed 32-bit integer; it was set to 1.');
    else if(n<0)warning('TimeoutNegativeWarning','Negative timeout duration; it was set to 1.');
    else if(n!==n)warning('TimeoutNaNWarning','NaN timeout duration; it was set to 1.');
    n=1;
  }
  return trunc(n);
}
class Timeout {
  ref(){const d=receiver(this);d.ref=true;native(2,d.token,true);return this;}
  unref(){const d=receiver(this);d.ref=false;native(2,d.token,false);return this;}
  hasRef(){return receiver(this).ref;}
  refresh(){const d=receiver(this);if(d.cleared)return this;if(!native(3,d.token,d.delay)){d.token=native(0,d.delay,d.kind,d.run);if(!d.ref)native(2,d.token,false);}return this;}
}
class Immediate {
  ref(){const d=receiver(this);if(!d.done){d.ref=true;native(2,d.token,true);}return this;}
  unref(){const d=receiver(this);d.ref=false;native(2,d.token,false);return this;}
  hasRef(){return receiver(this).ref;}
}
function create(callback,ms,args,kind){
  if(typeof callback!=='function')throw bad();
  const duration=kind===2?0:delay(ms), handle=kind===2?new Immediate():new Timeout();
  const d={kind,delay:duration,ref:true,cleared:false,done:false,token:undefined,run:undefined};
  d.run=()=>{if(kind===2){d.done=true;d.ref=false;}return apply(callback,handle,args);};apply(set,states,[handle,d]);
  d.token=native(0,duration,kind,d.run);return handle;
}
function setTimeout(callback,ms,...args){return create(callback,ms,args,0);}
function setInterval(callback,ms,...args){return create(callback,ms,args,1);}
function setImmediate(callback,...args){return create(callback,0,args,2);}
function clearTimeout(handle){const d=state(handle);if(d){d.cleared=true;if(d.kind===2){d.done=true;d.ref=false;}native(1,d.token);}}
function clearInterval(handle){return clearTimeout(handle);}
function clearImmediate(handle){return clearTimeout(handle);}
const timers={setTimeout,clearTimeout,setInterval,clearInterval,setImmediate,clearImmediate};
for(const name of Object.keys(timers))define(globalThis,name,{value:timers[name],writable:true,configurable:true,enumerable:true});
function invalid(message){const error=new Type(message);error.code='ERR_INVALID_ARG_TYPE';return error;}
function abortError(reason){const error=new ErrorType('The operation was aborted',{cause:reason});error.name='AbortError';error.code='ABORT_ERR';return error;}
async function promiseTimer(ms,value,options,kind){
  if(kind!==2 && typeof ms!=='number')throw invalid('Invalid delay');
  if(options===undefined)options={};
  if(options===null || typeof options!=='object' || isArray(options))throw invalid('Invalid options');
  // Validation and use are separate Oracle reads. A getter may throw or return
  // a new value each time; do not collapse these into one destructuring read.
  if(options.signal!==undefined){const signal=options.signal;if(signal===null || typeof signal!=='object' || !('aborted' in signal))throw invalid('Invalid signal');}
  if(options.ref!==undefined && typeof options.ref!=='boolean')throw invalid('Invalid ref');
  const {signal,ref=true}=options;
  if(signal?.aborted)throw abortError(signal.reason);
  let handle,onAbort,subscribed=false;
  const promise=new PromiseType((resolve,reject)=>{
    handle=create(()=>resolve(value),ms,[],kind);
    if(!ref){const d=state(handle);d.ref=false;native(2,d.token,false);}
    if(signal){
      onAbort=()=>{clearTimeout(handle);reject(abortError(signal.reason));};
      try{abort.listen(signal,onAbort);subscribed=true;}
      catch(error){clearTimeout(handle);throw error;}
    }
  });
  try{return await promise;}
  finally{if(subscribed)abort.remove(signal,onAbort);}
}
const promises={
  setTimeout:function setTimeout(ms=1,value,options){return promiseTimer(ms,value,options,0);},
  setImmediate:function setImmediate(value,options){return promiseTimer(0,value,options,2);}
};
return {timers,promises};
})
