(function(native) {
'use strict';
const apply=Reflect.apply, define=Object.defineProperty, IntrinsicError=Error, IntrinsicTypeError=TypeError, asString=String;
const arrayIndexOf=Array.prototype.indexOf, arraySplice=Array.prototype.splice, arraySome=Array.prototype.some, arrayFind=Array.prototype.find, arrayPush=Array.prototype.push;
const wmGet=WeakMap.prototype.get, wmSet=WeakMap.prototype.set, wmHas=WeakMap.prototype.has;
const get=(map,key)=>apply(wmGet,map,[key]), set=(map,key,value)=>apply(wmSet,map,[key,value]), has=(map,key)=>apply(wmHas,map,[key]);
const indexOf=(list,value)=>apply(arrayIndexOf,list,[value]), splice=(list,index)=>apply(arraySplice,list,[index,1]);
const some=(list,callback)=>apply(arraySome,list,[callback]), find=(list,callback)=>apply(arrayFind,list,[callback]), push=(list,value)=>apply(arrayPush,list,[value]);
const eventData = new WeakMap(), targetData = new WeakMap();
const text = value => { if(typeof value === 'symbol')throw new IntrinsicTypeError('Cannot convert symbol to string');return asString(value); };
const bad = (code, message) => { const error=new IntrinsicTypeError(message);define(error,'code',{value:code,writable:true,configurable:true,enumerable:true});return error; };
const event = value => { const data = get(eventData,value); if (!data) throw bad('ERR_INVALID_THIS', 'Invalid Event'); return data; };
const target = value => { const data = get(targetData,value); if (!data) throw bad('ERR_INVALID_THIS', 'Invalid EventTarget'); return data; };
class Event {
  constructor(type, options = {}) {
    if (!arguments.length) throw bad('ERR_MISSING_ARGS', 'Event type required');
    if (options !== null && (typeof options !== 'object' && typeof options !== 'function')) throw bad('ERR_INVALID_ARG_TYPE', 'Invalid event options');
    set(eventData,this, {type: text(type), bubbles:!!options?.bubbles, cancelable:!!options?.cancelable, composed:!!options?.composed,
      target:null, currentTarget:null, phase:0, canceled:false, stopped:false, immediate:false, dispatching:false, timestamp:native(5)});
  }
  initEvent(type, bubbles=false, cancelable=false) {
    const d=event(this);if(!arguments.length)throw bad('ERR_MISSING_ARGS','Event type required');
    if(d.dispatching)return;d.type=text(type);d.bubbles=!!bubbles;d.cancelable=!!cancelable;d.canceled=d.stopped=d.immediate=false;d.target=null;
  }
  get type() { return event(this).type; }
  get bubbles() { return event(this).bubbles; }
  get cancelable() { return event(this).cancelable; }
  get composed() { return event(this).composed; }
  get defaultPrevented() { return event(this).canceled; }
  get target() { return event(this).target; }
  get srcElement() { return event(this).target; }
  get currentTarget() { return event(this).currentTarget; }
  get eventPhase() { return event(this).phase; }
  get timeStamp() { return event(this).timestamp; }
  get isTrusted() { event(this); return false; }
  get returnValue() { return !event(this).canceled; }
  set returnValue(value) { if (!value) this.preventDefault(); }
  get cancelBubble() { return event(this).stopped; }
  set cancelBubble(value) { if (value) this.stopPropagation(); }
  preventDefault() { const d=event(this); if(d.cancelable && !d.passive) d.canceled=true; }
  stopPropagation() { event(this).stopped=true; }
  stopImmediatePropagation() { const d=event(this); d.immediate=d.stopped=true; }
  composedPath() { const d=event(this); return d.dispatching ? [d.target] : []; }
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
  const records=native(1,data.token), index=indexOf(records,record);
  if(index>=0) { if(index>0)records[index-1].next=record.next;splice(records,index); }
  native(3,record.ticket); record.ticket=null;
  if(record.signal) { record.signal.removeEventListener('abort',record.abort); record.signal=null; }
}
class EventTarget {
  constructor() { set(targetData,this,{token:native(0)}); }
  addEventListener(type, callback, opt=undefined) {
    const data=target(this); if(!arguments.length)throw bad('ERR_MISSING_ARGS','Event type required');
    type=text(type);const o=options(opt);
    if(callback===null || callback===undefined)return;
    if(typeof callback!=='function' && typeof callback!=='object')throw bad('ERR_INVALID_ARG_TYPE','Invalid listener');
    if(o.signal!==undefined && !has(signalData,o.signal))throw bad('ERR_INVALID_ARG_TYPE','Invalid signal');
    if(o.signal?.aborted)return;
    const records=native(1,data.token);
    if(some(records,r=>r.active && r.type===type && r.callback===callback && r.capture===o.capture))return;
    const record={type,callback,capture:o.capture,once:o.once,passive:o.passive,active:true,ticket:native(2,data.token),signal:null,abort:null,next:null};
    try {
      if(o.signal) { record.signal=o.signal;record.abort=()=>remove(data,record);o.signal.addEventListener('abort',record.abort,{once:true}); }
      if(records.length)records[records.length-1].next=record;push(records,record);
    } catch(error) { if(record.signal)record.signal.removeEventListener('abort',record.abort);native(3,record.ticket);throw error; }
  }
  removeEventListener(type, callback, opt=undefined) {
    const data=target(this); if(!arguments.length)throw bad('ERR_MISSING_ARGS','Event type required');
    type=text(type);const capture=options(opt).capture;
    const record=find(native(1,data.token),r=>r.active && r.type===type && r.callback===callback && r.capture===capture);
    if(record)remove(data,record);
  }
  dispatchEvent(value) {
    const data=target(this), d=get(eventData,value);
    if(!d)throw bad('ERR_INVALID_ARG_TYPE','Invalid event');
    if(d.dispatching) { const error=new IntrinsicError('Event already dispatching');define(error,'code',{value:'ERR_EVENT_RECURSION',writable:true,configurable:true,enumerable:true});throw error; }
    if(d.immediate || !native(4))return !d.canceled;
    d.dispatching=true;d.target=d.currentTarget=this;d.phase=2;
    try {
      // Capture the next callback reference before invoking user code. Native
      // registration storage can retire while the engine retains this traversal.
      let cursor=native(1,data.token)[0];
      while(cursor) {
        const r=cursor;cursor=r.next;
        if(!r.active || r.type!==d.type || !native(4))continue;
        if(r.once)remove(data,r);
        d.passive=r.passive;
        try { if(typeof r.callback==='function')apply(r.callback,this,[value]);else { const fn=r.callback.handleEvent;if(typeof fn==='function')apply(fn,r.callback,[value]); } }
        catch(error) { native(6,error); }
        d.passive=false;
        if(d.immediate)break;
      }
    } finally { d.dispatching=false;d.currentTarget=null;d.phase=0;d.passive=false; }
    return !d.canceled;
  }
}
const signalData=new WeakMap();
Object.defineProperty(Event.prototype,Symbol.toStringTag,{value:'Event',configurable:true});
Object.defineProperty(EventTarget.prototype,Symbol.toStringTag,{value:'EventTarget',configurable:true});
for(const constructor of [Event,EventTarget]) {
  for(const key of Object.getOwnPropertyNames(constructor.prototype))if(key!=='constructor') {
    const descriptor=Object.getOwnPropertyDescriptor(constructor.prototype,key);descriptor.enumerable=true;define(constructor.prototype,key,descriptor);
  }
  define(globalThis,constructor.name,{value:constructor,writable:true,configurable:true});
}
})
