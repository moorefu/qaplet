(function(native) {
'use strict';
// Concrete owner-only operations; same contract and names as node_abort.c.
const ABORT_CREATE_TARGET=0, ABORT_GET_RECORDS=1, ABORT_RESERVE_LISTENER=2, ABORT_RETIRE_LISTENER=3, ABORT_CAN_DELIVER=4, ABORT_MONOTONIC_NOW=5, ABORT_DEFER_EXCEPTION=6, ABORT_CREATE_TIMEOUT=7, ABORT_CANCEL_TIMEOUT=8, ABORT_SET_SIGNAL_ROOT=9, ABORT_QUEUE_WARNING=10, ABORT_TARGET_STATE=11, ABORT_IS_TARGET=12, ABORT_WARNING_DEFAULT=14;
const apply=Reflect.apply, define=Object.defineProperty, prototype=Object.setPrototypeOf, IntrinsicError=Error, IntrinsicTypeError=TypeError, IntrinsicRangeError=RangeError, integer=Number.isInteger, iterator=Symbol.iterator, asString=String;
const arrayIndexOf=Array.prototype.indexOf, arraySplice=Array.prototype.splice, arraySome=Array.prototype.some, arrayFind=Array.prototype.find, arrayPush=Array.prototype.push;
const indexOf=(list,value)=>apply(arrayIndexOf,list,[value]), splice=(list,index)=>apply(arraySplice,list,[index,1]);
const some=(list,callback)=>apply(arraySome,list,[callback]), find=(list,callback)=>apply(arrayFind,list,[callback]), push=(list,value)=>apply(arrayPush,list,[value]);
let eventAccess,signalAccess,exceptionAccess;
const WeakReference=WeakRef, weakDeref=WeakRef.prototype.deref, registryRegister=FinalizationRegistry.prototype.register, registryUnregister=FinalizationRegistry.prototype.unregister;
const deref=ref=>apply(weakDeref,ref,[]);
const internalBinding=Symbol(), compositeLink=Symbol();
// The options exposed to an addEventListener override carry one registration
// permit. Check its receiver, type, and callback without reading extra fields.
const resistantOptions=new WeakMap(), weakSet=WeakMap.prototype.set, weakGet=WeakMap.prototype.get, weakDelete=WeakMap.prototype.delete;
const compositeRegistry=new FinalizationRegistry(links=>{if(native(ABORT_CAN_DELIVER))clearCompositeLinks(links);});
const timeoutRegistry=new FinalizationRegistry(token=>{if(native(ABORT_CAN_DELIVER))native(ABORT_CANCEL_TIMEOUT,token);});
const bindingRegistry=new FinalizationRegistry(link=>{if(native(ABORT_CAN_DELIVER))unlinkBinding(link);});
const text = value => { if(typeof value === 'symbol')throw new IntrinsicTypeError('Cannot convert symbol to string');return asString(value); };
const bad = (code, message) => { const error=new IntrinsicTypeError(message);define(error,'code',{value:code,writable:true,configurable:true,enumerable:true});return error; };
const eventState = value => { const data = eventAccess(value); if (!data) throw bad('ERR_INVALID_THIS', 'Invalid Event'); return data; };
const target = value => { if(!native(ABORT_IS_TARGET,value))throw bad('ERR_INVALID_THIS','Invalid EventTarget');return native(ABORT_TARGET_STATE,value); };
class Event {
  #data;
  static {eventAccess=value=>value!==null && (typeof value==='object' || typeof value==='function') && #data in value ? value.#data : undefined;}
  constructor(type, options = {}) {
    if (!arguments.length) throw bad('ERR_MISSING_ARGS', 'Event type required');
    if (options !== null && (typeof options !== 'object' && typeof options !== 'function')) throw bad('ERR_INVALID_ARG_TYPE', 'Invalid event options');
    this.#data={type: text(type), bubbles:!!options?.bubbles, cancelable:!!options?.cancelable, composed:!!options?.composed,
      target:null, currentTarget:null, phase:0, canceled:false, stopped:false, immediate:false, dispatching:false, timestamp:native(ABORT_MONOTONIC_NOW)};
  }
  initEvent(type, bubbles=false, cancelable=false) {
    const d=eventState(this);if(!arguments.length)throw bad('ERR_MISSING_ARGS','Event type required');
    if(d.dispatching)return;d.type=text(type);d.bubbles=!!bubbles;d.cancelable=!!cancelable;
  }
  get type() { return eventState(this).type; }
  get bubbles() { return eventState(this).bubbles; }
  get cancelable() { return eventState(this).cancelable; }
  get composed() { return eventState(this).composed; }
  get defaultPrevented() { const d=eventState(this);return d.cancelable && d.canceled; }
  get target() { return eventState(this).target; }
  get srcElement() { return eventState(this).target; }
  get currentTarget() { return eventState(this).currentTarget; }
  get eventPhase() { return eventState(this).phase; }
  get timeStamp() { return eventState(this).timestamp; }
  get isTrusted() { return !!eventAccess(this)?.trusted; }
  get returnValue() { return !this.defaultPrevented; }
  set returnValue(value) { if (!value) this.preventDefault(); }
  get cancelBubble() { return eventState(this).stopped; }
  set cancelBubble(value) { if (value) this.stopPropagation(); }
  preventDefault() { const d=eventState(this); if(d.cancelable && !d.passive) d.canceled=true; }
  stopPropagation() { eventState(this).stopped=true; }
  stopImmediatePropagation() { const d=eventState(this); d.immediate=d.stopped=true; }
  composedPath() { const d=eventState(this); return d.dispatching ? [d.target] : []; }
}
for (const [key,value] of Object.entries({NONE:0,CAPTURING_PHASE:1,AT_TARGET:2,BUBBLING_PHASE:3})) {
  define(Event,key,{value,enumerable:true});
}
function options(value) {
  if (typeof value === 'boolean') return {capture:value,once:false,passive:false,signal:undefined};
  if (value == null) return {capture:false,once:false,passive:false,signal:undefined};
  if (typeof value !== 'object' && typeof value !== 'function') throw bad('ERR_INVALID_ARG_TYPE','Invalid listener options');
  return {capture:!!value.capture,once:!!value.once,passive:!!value.passive,signal:value.signal};
}
function remove(data, record) {
  if (!record.active) return;
  record.active=false;
  const records=native(ABORT_GET_RECORDS,data.token), index=indexOf(records,record);
  if(index>=0) { if(index>0)records[index-1].next=record.next;splice(records,index); }
  native(ABORT_RETIRE_LISTENER,record.ticket); record.ticket=null;
  if(record.binding) { unlinkBinding(record.binding);record.binding=null; }
  record.signal=null;
  listenerChanged(data.owner ? deref(data.owner) : undefined);
}
class EventTarget {
  constructor() {const value=native(ABORT_CREATE_TARGET);prototype(value,new.target.prototype);native(ABORT_TARGET_STATE,value,{token:value,owner:new WeakReference(value),warned:false,maximum:native(ABORT_WARNING_DEFAULT)});return value;}
  addEventListener(type, callback, opt=undefined) {
    const data=target(this); if(arguments.length<2)throw bad('ERR_MISSING_ARGS','Event type and listener required');
    type=text(type);
    const permit=apply(weakGet,resistantOptions,[opt]);
    const resistant=permit!==undefined && permit.target===this && permit.type===type && permit.callback===callback;
    if(resistant)apply(weakDelete,resistantOptions,[opt]);
    const o=options(opt);
    if(o.signal!==undefined && !(signalAccess(o.signal)!==undefined))throw bad('ERR_INVALID_ARG_TYPE','Invalid signal');
    if(o.signal?.aborted)return;
    if(callback===null || callback===undefined){emitWarning(2);return;}
    if(typeof callback!=='function' && typeof callback!=='object')throw bad('ERR_INVALID_ARG_TYPE','Invalid listener');
    const records=native(ABORT_GET_RECORDS,data.token);
    if(some(records,r=>r.active && r.type===type && r.callback===callback && r.capture===o.capture))return;
    const record={type,callback,capture:o.capture,once:o.once,passive:o.passive,resistant,active:true,ticket:native(ABORT_RESERVE_LISTENER,data.token),signal:null,binding:null,next:null};
    try {
      if(o.signal) { record.signal=o.signal;record.binding=bindAbort(o.signal,this,record); }
      let count=1;for(let index=0;index<records.length;index++)if(records[index].active && records[index].type===type)count++;
      if(!(signalAccess(this)!==undefined) && !data.warned && data.maximum>0 && count>data.maximum){emitWarning(0,this,type,count);data.warned=true;}
      if(records.length)records[records.length-1].next=record;push(records,record);listenerChanged(this);
    } catch(error) { remove(data,record);throw error; }
  }
  removeEventListener(type, callback, opt=undefined) {
    const data=target(this); if(arguments.length<2)throw bad('ERR_MISSING_ARGS','Event type and listener required');
    type=text(type);const capture=typeof opt==='boolean' ? opt : !!(opt!=null && opt.capture);
    const record=find(native(ABORT_GET_RECORDS,data.token),r=>r.active && r.type===type && r.callback===callback && r.capture===capture);
    if(record)remove(data,record);
  }
  dispatchEvent(value) {
    const data=target(this), d=eventAccess(value);
    if(!d)throw bad('ERR_INVALID_ARG_TYPE','Invalid event');
    if(d.dispatching) { const error=new IntrinsicError('Event already dispatching');define(error,'code',{value:'ERR_EVENT_RECURSION',writable:true,configurable:true,enumerable:true});throw error; }
    if(d.immediate || !native(ABORT_CAN_DELIVER))return !(d.cancelable && d.canceled);
    d.dispatching=true;d.target=d.currentTarget=this;d.phase=2;
    try {
      // Capture the next callback reference before invoking user code. Native
      // registration storage can retire while the engine retains this traversal.
      let cursor=native(ABORT_GET_RECORDS,data.token)[0];
      while(cursor) {
        const r=cursor;cursor=r.next;
        if(!r.active || r.type!==d.type || (d.immediate && !r.resistant) || !native(ABORT_CAN_DELIVER))continue;
        if(r.once)remove(data,r);
        d.passive=r.passive;
        try { let returned;if(typeof r.callback==='function')returned=apply(r.callback,this,[value]);else { const fn=r.callback.handleEvent;if(fn)returned=apply(fn,r.callback,[value]); }
          if(returned!=null){const then=returned.then;if(typeof then==='function')apply(then,returned,[undefined,error=>native(ABORT_DEFER_EXCEPTION,error)]);}
        }
        catch(error) { native(ABORT_DEFER_EXCEPTION,error); }
        d.passive=false;
        // A resistant internal observer still receives cancellation after a
        // user listener stops propagation; ordinary listeners remain skipped.
      }
    } finally { d.dispatching=false;d.currentTarget=null;d.phase=0;d.passive=false; }
    return !(d.cancelable && d.canceled);
  }
}

function emitWarning(kind, targetValue, type, count) {
  const name=kind===0 ? 'MaxListenersExceededWarning' : kind===1 ? 'TimeoutOverflowWarning' : 'AddEventListenerArgumentTypeWarning';
  const message=kind===0 ? 'Possible EventTarget memory leak detected.' : kind===1 ? 'Timeout duration does not fit a signed 32-bit integer; it was set to 1.' : 'A null or undefined event listener has no effect.';
  const warning=new IntrinsicError(message);define(warning,'name',{value:name,writable:true,configurable:true});
  if(kind===0){define(warning,'target',{value:targetValue,writable:true,configurable:true,enumerable:true});define(warning,'type',{value:type,writable:true,configurable:true,enumerable:true});define(warning,'count',{value:count,writable:true,configurable:true,enumerable:true});}
  native(ABORT_QUEUE_WARNING,warning,kind);
}
function append(data, record) {
  const records=native(ABORT_GET_RECORDS,data.token);if(records.length)records[records.length-1].next=record;push(records,record);
}
function bindAbort(source, owner, registration) {
  const data=target(source), link={type:internalBinding,active:true,next:null,ticket:native(ABORT_RESERVE_LISTENER,data.token),source:new WeakReference(source),owner:new WeakReference(owner),registration:new WeakReference(registration)};
  try { append(data,link);apply(registryRegister,bindingRegistry,[owner,link,link]);listenerChanged(source);return link; }
  catch(error){remove(data,link);throw error;}
}
function unlinkBinding(link) {
  apply(registryUnregister,bindingRegistry,[link]);
  const source=deref(link.source);
  if(source && link.active)remove(target(source),link);
  else if(link.active){link.active=false;native(ABORT_RETIRE_LISTENER,link.ticket);link.ticket=null;}
}
function signal(value) { const data=signalAccess(value);if(!data)throw bad('ERR_INVALID_THIS','Invalid AbortSignal');return data; }
const exceptionCodes=Object.assign(Object.create(null),{IndexSizeError:1,DOMStringSizeError:2,HierarchyRequestError:3,WrongDocumentError:4,InvalidCharacterError:5,NoDataAllowedError:6,NoModificationAllowedError:7,NotFoundError:8,NotSupportedError:9,InUseAttributeError:10,InvalidStateError:11,SyntaxError:12,InvalidModificationError:13,NamespaceError:14,InvalidAccessError:15,ValidationError:16,TypeMismatchError:17,SecurityError:18,NetworkError:19,AbortError:20,URLMismatchError:21,QuotaExceededError:22,TimeoutError:23,InvalidNodeTypeError:24,DataCloneError:25});
class DOMException extends IntrinsicError {
  #data;
  static {exceptionAccess=value=>value!==null && (typeof value==='object' || typeof value==='function') && #data in value ? value.#data : undefined;}
  constructor(message='',name='Error') {message=text(message);super(message);delete this.message;this.#data={message,name:text(name)};}
  get name(){const d=exceptionAccess(this);if(!d)throw bad('ERR_INVALID_THIS','Invalid DOMException');return d.name;}
  get message(){const d=exceptionAccess(this);if(!d)throw bad('ERR_INVALID_THIS','Invalid DOMException');return d.message;}
  get code(){const d=exceptionAccess(this);if(!d)throw bad('ERR_INVALID_THIS','Invalid DOMException');return exceptionCodes[d.name]||0;}
}

function retainSignal(value, retain) {native(ABORT_SET_SIGNAL_ROOT,target(value).token,retain ? value : undefined);}
function clearCompositeLinks(links) {
  apply(registryUnregister,compositeRegistry,[links]);
  for(let index=0;index<links.length;index++) {
    const link=links[index], source=deref(link.source);
    if(source && link.active)remove(target(source),link);
    else if(link.active){link.active=false;native(ABORT_RETIRE_LISTENER,link.ticket);link.ticket=null;}
  }
  links.length=0;
}
function followComposite(value, data) {
  if(data.following || data.aborted || !data.sources?.length)return;
  const links=[];
  try {
    for(let index=0;index<data.sources.length;index++) {
      const source=deref(data.sources[index]);if(!source)continue;
      refreshSignal(source);if(signal(source).aborted){abortSignal(value,signal(source).reason);break;}
      const sourceTarget=target(source), link={type:compositeLink,active:true,next:null,ticket:native(ABORT_RESERVE_LISTENER,sourceTarget.token),source:new WeakReference(source),dependent:new WeakReference(value)};
      append(sourceTarget,link);push(links,link);
    }
    if(links.length)apply(registryRegister,compositeRegistry,[value,links,links]);
    data.links=links;data.following=true;
  } catch(error){clearCompositeLinks(links);throw error;}
}
function refreshSignal(value) {
  const data=signal(value);if(data.aborted || !data.sources)return;
  for(let index=0;index<data.sources.length;index++) {
    const source=deref(data.sources[index]);if(!source)continue;
    refreshSignal(source);const sourceData=signal(source);
    if(sourceData.aborted){abortSignal(value,sourceData.reason);return;}
  }
}
function listenerChanged(value) {
  const data=signalAccess(value);if(!data)return;
  const records=native(ABORT_GET_RECORDS,target(value).token);let active=0,attribute=false;
  // Every live cancellation observer participates in the same retention decision:
  // user listeners, signal-option bindings, and other observed composites.
  for(let index=0;index<records.length;index++){const r=records[index];if(!r.active || (r.type!=='abort' && r.type!==internalBinding && r.type!==compositeLink))continue;if(r.callback===data.attribute)attribute=true;else active++;}
  const observed=active+(attribute ? data.attributeWeight : 0)>0;
  if(observed && data.sources && !data.aborted){refreshSignal(value);if(!data.aborted)followComposite(value,data);}
  retainSignal(value,!!observed && !data.aborted && (data.timeout || !!data.sources?.length));
}
function runAbort(value) {
  const data=signal(value);
  for(;;) {
    const link=find(native(ABORT_GET_RECORDS,target(value).token),r=>r.active && r.type===internalBinding);if(!link)break;
    const owner=deref(link.owner), registration=deref(link.registration);
    if(owner && registration)remove(target(owner),registration);else unlinkBinding(link);
  }
  if(data.links)clearCompositeLinks(data.links);
  retainSignal(value,false);
  const event=new Event('abort');eventState(event).trusted=true;
  apply(EventTarget.prototype.dispatchEvent,value,[event]);
}
function abortSignal(value, reason) {
  const data=signal(value);if(data.aborted || !native(ABORT_CAN_DELIVER))return;
  data.aborted=true;data.reason=reason;
  const pending=[value];
  for(let index=0;index<pending.length;index++) {
    const records=native(ABORT_GET_RECORDS,target(pending[index]).token);
    for(let entry=0;entry<records.length;entry++) {
      const link=records[entry];if(!link.active || link.type!==compositeLink)continue;
      const dependent=deref(link.dependent);if(!dependent)continue;
      const dependentData=signal(dependent);if(dependentData.aborted)continue;
      dependentData.aborted=true;dependentData.reason=reason;push(pending,dependent);
    }
  }
  for(let index=0;index<pending.length;index++)runAbort(pending[index]);
}
function timeoutCallback(reference) {
  return ()=>{const value=deref(reference);if(!value)return;
    apply(registryUnregister,timeoutRegistry,[value]);signal(value).timer=undefined;
    abortSignal(value,new DOMException('The operation was aborted due to timeout','TimeoutError'));
  };
}
const signalSecret=Symbol();
class AbortSignal extends EventTarget {
  #data;
  static {signalAccess=value=>value!==null && (typeof value==='object' || typeof value==='function') && #data in value ? value.#data : undefined;}
  constructor(secret=undefined) {
    if(secret!==signalSecret)throw bad('ERR_ILLEGAL_CONSTRUCTOR','Illegal constructor');super();
    target(this).maximum=0;
    this.#data={aborted:false,reason:undefined,attribute:null,attributeWeight:0,timeout:false,sources:null,following:false,links:null,timer:undefined};
  }
  get aborted(){signal(this);refreshSignal(this);return signal(this).aborted;}
  get reason(){signal(this);refreshSignal(this);return signal(this).reason;}
  throwIfAborted(){signal(this);refreshSignal(this);const data=signal(this);if(data.aborted)throw data.reason;}
  get onabort(){return signal(this).attribute?.handler ?? null;}
  set onabort(value) {
    const data=signal(this);
    if(!data.attribute) {
      const attribute=function(event){if(typeof attribute.handler==='function')return apply(attribute.handler,this,[event]);};
      define(attribute,'handler',{value,writable:true,configurable:true});
      this.addEventListener('abort',attribute);data.attribute=attribute;data.attributeWeight=1;
      listenerChanged(this);
    } else {
      const before=data.attribute.handler, weight=data.attributeWeight;
      data.attributeWeight+=(typeof value==='function' ? 1 : 0)-(typeof before==='function' ? 1 : 0);
      define(data.attribute,'handler',{value,writable:true,configurable:true});
      try{listenerChanged(this);}catch(error){data.attributeWeight=weight;define(data.attribute,'handler',{value:before,writable:true,configurable:true});listenerChanged(this);throw error;}
    }
  }
  static abort(reason=new DOMException('This operation was aborted','AbortError')) { const value=new AbortSignal(signalSecret), data=signal(value);data.aborted=true;data.reason=reason;return value; }
  static timeout(delay) {
    if(typeof delay!=='number')throw bad('ERR_INVALID_ARG_TYPE','Invalid timeout delay');
    if(!integer(delay) || delay<0 || delay>4294967295){const error=new IntrinsicRangeError('Invalid timeout delay');define(error,'code',{value:'ERR_OUT_OF_RANGE',enumerable:true,writable:true,configurable:true});throw error;}
    const value=new AbortSignal(signalSecret), data=signal(value);data.timeout=true;
    const timer=native(ABORT_CREATE_TIMEOUT,delay<1 || delay>2147483647 ? 1 : delay,timeoutCallback(new WeakReference(value)));data.timer=timer;
    try{if(delay>2147483647)emitWarning(1);apply(registryRegister,timeoutRegistry,[value,timer,value]);}catch(error){native(ABORT_CANCEL_TIMEOUT,timer);throw error;}
    return value;
  }
  static any(signals) {
    if(signals==null || typeof signals[iterator]!=='function')throw bad('ERR_INVALID_ARG_TYPE','Invalid signal sequence');
    const inputs=[];for(const value of signals){if(!(signalAccess(value)!==undefined))throw bad('ERR_INVALID_ARG_TYPE','Invalid signal');push(inputs,value);}
    const value=new AbortSignal(signalSecret), data=signal(value);data.sources=[];
    for(let index=0;index<inputs.length;index++) {
      const input=inputs[index];refreshSignal(input);const inputData=signal(input);
      if(inputData.timeout){data.timeout=true;retainSignal(input,true);}
      if(inputData.aborted){abortSignal(value,inputData.reason);return value;}
      const sources=inputData.sources || [new WeakReference(input)];
      for(let entry=0;entry<sources.length;entry++) {
        const source=deref(sources[entry]);if(!source)continue;
        if(!some(data.sources,reference=>deref(reference)===source))push(data.sources,new WeakReference(source));
      }
    }
    return value;
  }

}
class AbortController {
  #signal;
  get signal(){return this.#signal ??= new AbortSignal(signalSecret);}
  abort(reason=new DOMException('This operation was aborted','AbortError')){abortSignal(this.#signal ??= new AbortSignal(signalSecret),reason);}
}
for(const constructor of [AbortController,AbortSignal,DOMException])define(constructor.prototype,Symbol.toStringTag,{value:constructor.name,configurable:true});
for(const constructor of [AbortController,DOMException])for(const key of Object.getOwnPropertyNames(constructor.prototype))if(key!=='constructor') {
  const descriptor=Object.getOwnPropertyDescriptor(constructor.prototype,key);descriptor.enumerable=true;if(constructor===Event && key==='isTrusted')descriptor.configurable=false;define(constructor.prototype,key,descriptor);
}
for(const key of ['aborted','onabort']){const descriptor=Object.getOwnPropertyDescriptor(AbortSignal.prototype,key);descriptor.enumerable=true;define(AbortSignal.prototype,key,descriptor);}
for(const constructor of [AbortController,AbortSignal,DOMException])define(globalThis,constructor.name,{value:constructor,writable:true,configurable:true});

Object.defineProperty(Event.prototype,Symbol.toStringTag,{value:'Event',configurable:true});
Object.defineProperty(EventTarget.prototype,Symbol.toStringTag,{value:'EventTarget',configurable:true});
for(const constructor of [Event,EventTarget]) {
  for(const key of Object.getOwnPropertyNames(constructor.prototype))if(key!=='constructor') {
    const descriptor=Object.getOwnPropertyDescriptor(constructor.prototype,key);descriptor.enumerable=true;if(constructor===Event && key==='isTrusted')descriptor.configurable=false;define(constructor.prototype,key,descriptor);
  }
  define(globalThis,constructor.name,{value:constructor,writable:true,configurable:true});
}
// Captured once during creation; consumers do not need public constructors or
// prototype lookups to manufacture the private resistant option. Dynamic signal
// methods still preserve the Oracle's public getter/override behavior.
return {
  listen(value,callback,once){
    const type='abort',opt={__proto__:null};
    if(once)opt.once=true;
    apply(weakSet,resistantOptions,[opt,{target:value,type,callback}]);
    try{apply(value.addEventListener,value,[type,callback,opt]);}
    finally{apply(weakDelete,resistantOptions,[opt]);}
  },
  remove(value,callback){apply(value.removeEventListener,value,['abort',callback]);},
  rollback(value,callback){
    if(!native(ABORT_IS_TARGET,value))return;
    const data=target(value),records=native(ABORT_GET_RECORDS,data.token);
    for(let index=records.length-1;index>=0;index--){
      const record=records[index];
      if(record.type==='abort' && record.callback===callback)remove(data,record);
    }
  }
};
})
