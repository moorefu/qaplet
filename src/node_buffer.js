/* SPDX-License-Identifier: MIT */
(function(allocate, adopt, maximum) {
  'use strict';
  const U8 = Uint8Array, AB = ArrayBuffer, SAB = SharedArrayBuffer;
  const setProto = Object.setPrototypeOf, getProto = Object.getPrototypeOf;
  const apply = Reflect.apply, define = Object.defineProperty;
  const ta = getProto(U8.prototype), get = name => Object.getOwnPropertyDescriptor(ta,name).get;
  const getBuffer = get('buffer'), getOffset = get('byteOffset'), getLength = get('length');
  const sub = U8.prototype.subarray, set = U8.prototype.set;
  const abLength = Object.getOwnPropertyDescriptor(AB.prototype,'byteLength').get;
  const sabLength = Object.getOwnPropertyDescriptor(SAB.prototype,'byteLength').get;
  const brands = new WeakSet(), has = WeakSet.prototype.has, add = WeakSet.prototype.add;
  const type = (message, code='ERR_INVALID_ARG_TYPE') => { const e=new TypeError(message);e.code=code;return e; };
  const range = message => { const e=new RangeError(message);e.code='ERR_OUT_OF_RANGE';return e; };
  function limit(n) { if(n>maximum){const e=new RangeError('Buffer limit exceeded');e.code='ERR_QAPLET_LIMIT';throw e;}return n; }
  const len = v => apply(getLength,v,[]), backing = v => apply(getBuffer,v,[]), offset = v => apply(getOffset,v,[]);
  function size(n) { if(typeof n!=='number')throw type('size must be a number');if(n<0 || !Number.isFinite(n))throw range('size');return limit(Math.trunc(n)); }
  function brand(v) {setProto(v,Buffer.prototype);apply(add,brands,[v]);return v;}
  function fresh(n) {return brand(new U8(allocate(limit(n))));}
  function abSize(v) {try{return apply(abLength,v,[]);}catch(e){try{return apply(sabLength,v,[]);}catch(e){return -1;}}}
  function Buffer(value, encoding, length) {return typeof value==='number' ? Buffer.alloc(value) : Buffer.from(value,encoding,length);}
  setProto(Buffer.prototype,U8.prototype);
  define(Buffer.prototype,'constructor',{value:Buffer,writable:true,configurable:true});
  Buffer.alloc=function(n,fill=0,encoding) {const v=fresh(size(n));if(fill!==0)v.fill(fill,0,len(v),encoding);return v;};
  Buffer.allocUnsafe=function(n) {return fresh(size(n));};
  Buffer.from=function(value,encoding,length) {
    const total=abSize(value);
    if(total>=0){let start=encoding===undefined ? 0 : +encoding;if(Number.isNaN(start))start=0;start=Math.trunc(start);
      if(start<0 || start>total)throw range('offset');let n=length===undefined ? total-start : Math.trunc(+length)||0;
      if(n<0 || n>total-start)throw range('length');limit(n);adopt(value);return brand(new U8(value,start,n));}
    if(value===null || typeof value!=='object')throw type('from input');
    if(value.type==='Buffer' && Array.isArray(value.data))value=value.data;
    const n=Number(value.length);if(!Number.isFinite(n) || n<=0)return fresh(0);
    const result=fresh(limit(Math.trunc(n)));for(let i=0;i<len(result);i++)result[i]=value[i];return result;
  };
  Buffer.isBuffer=v=>apply(has,brands,[v]);
  Buffer.concat=function(list,total) {if(!Array.isArray(list))throw type('list');let sum=0;
    for(const v of list){if(!(v instanceof U8))throw type('list item');sum+=len(v);}
    const out=fresh(total===undefined ? limit(sum) : size(total));let cursor=0;
    for(const v of list){const count=Math.min(len(v),len(out)-cursor);if(count<=0)break;apply(set,out,[apply(sub,v,[0,count]),cursor]);cursor+=count;}return out;};
  Buffer.prototype.subarray=function(start,end) {return Buffer.from(backing(this),offset(this)+normalize(start,len(this)),Math.max(0,normalize(end===undefined ? len(this) : end,len(this))-normalize(start,len(this))));};
  function normalize(i,n) {i=Math.trunc(+i)||0;return i<0 ? Math.max(n+i,0) : Math.min(i,n);}
  Buffer.prototype.slice=Buffer.prototype.subarray;
  Buffer.prototype.fill=function(value,start=0,end=len(this)) {for(let i=start;i<end;i++)this[i]=value;return this;};
  globalThis.Buffer=Buffer;
  return {Buffer};
})
