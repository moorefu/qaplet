/* SPDX-License-Identifier: MIT */
(function(native, path, urls, buffers, maximum, windows, block) {
  'use strict';
  const apply=Reflect.apply, getProto=Object.getPrototypeOf, desc=Object.getOwnPropertyDescriptor, define=Object.defineProperty;
  const U8=Uint8Array, AB=ArrayBuffer, DV=DataView, isView=AB.isView;
  const ta=getProto(U8.prototype), tb=desc(ta,'buffer').get, to=desc(ta,'byteOffset').get, tl=desc(ta,'byteLength').get;
  const db=desc(DV.prototype,'buffer').get, doff=desc(DV.prototype,'byteOffset').get, dl=desc(DV.prototype,'byteLength').get;
  const Buffer=buffers.Buffer, from=Buffer.from, alloc=Buffer.alloc, concat=Buffer.concat, stringify=Buffer.prototype.toString, byteLength=Buffer.byteLength, isEncoding=Buffer.isEncoding;
  const resolve=path.resolve, fileURLToPath=urls.fileURLToPath, urlProto=urls.URL.prototype;
  const uh=desc(urlProto,'href').get, up=desc(urlProto,'protocol').get, un=desc(urlProto,'hostname').get, uPath=desc(urlProto,'pathname').get;
  const integer=Number.isInteger, safe=Number.isSafeInteger, min=Math.min, parseOctal=parseInt,
    subarray=U8.prototype.subarray, regexTest=RegExp.prototype.test;
  const size=v=>apply(tl,v,[]);
  const TypeError=globalThis.TypeError, RangeError=globalThis.RangeError;
  function type(code='ERR_INVALID_ARG_TYPE'){const e=new TypeError('Invalid file argument');e.code=code;throw e;}
  function range(){const e=new RangeError('File argument out of range');e.code='ERR_OUT_OF_RANGE';throw e;}
  function limit(){const e=new RangeError('File data limit');e.code='ERR_QAPLET_LIMIT';throw e;}
  function fd(n){if(typeof n!=='number')type();if(!integer(n)||n<0||n>2147483647)range();return n;}
  function count(n,max){if(typeof n!=='number')type();if(!integer(n)||n<0||n>max)range();return n;}
  function encoding(n){if(n===undefined||n===null)return 'utf8';if(typeof n!=='string'||!apply(isEncoding,Buffer,[n]))type('ERR_INVALID_ARG_VALUE');return n;}
  function bytes(v){
    if(!apply(isView,AB,[v]))type();
    let b,o,n;try{b=apply(tb,v,[]);o=apply(to,v,[]);n=apply(tl,v,[]);}catch(e){b=apply(db,v,[]);o=apply(doff,v,[]);n=apply(dl,v,[]);}
    return new U8(b,o,n);
  }
  function filepath(v){
    if(typeof v==='string')return v;
    if(apply(isView,AB,[v]))type('ERR_QAPLET_UNSUPPORTED');
    if(v===null||typeof v!=='object')type();
    let href,protocol,hostname,pathname;
    try{href=apply(uh,v,[]);protocol=apply(up,v,[]);hostname=apply(un,v,[]);pathname=apply(uPath,v,[]);}catch(e){type();}
    return apply(fileURLToPath,undefined,[{__proto__:null,href,protocol,hostname,pathname}]);
  }
  function location(v){const p=filepath(v);return [p,p===''?'':windows?apply(resolve,undefined,[p]):p[0]==='/'?p:apply(resolve,undefined,[])+'/'+p];}
  function options(v){if(v===undefined||v===null)return {__proto__:null};if(typeof v==='string')return {__proto__:null,encoding:v};if(typeof v!=='object')type();return v;}
  function mode(v){if(v===undefined)return 438;if(typeof v==='string'){if(!apply(regexTest,/^[0-7]+$/,[v]))type('ERR_INVALID_ARG_VALUE');v=parseOctal(v,8);}return count(v,4294967295);}
  function openSync(p,flags='r',m=438){const loc=location(p);m=mode(m);return native(0,loc[1],flags,m,loc[0]);}
  function closeSync(n){native(3,fd(n));}
  function position(v,reading){if(v===undefined||v===null||v===-1)return -1;if(reading&&typeof v==='bigint'){if(v<0n||v>9007199254740991n)range();return Number(v);}if(typeof v!=='number')type();if(!safe(v)||v<0)range();return v;}
  function readSync(n,b,offset=0,length,at=null){
    if(offset!==null&&typeof offset==='object'){const o=offset;offset=o.offset??0;length=o.length;at=o.position??null;}
    const data=bytes(b);offset=count(offset,size(data));length=length===undefined?size(data)-offset:count(length,size(data)-offset);
    if(!length)return 0;
    return native(1,fd(n),data,offset,length,position(at,true));
  }
  function writeSync(n,b,offset=0,length,at=null){
    n=fd(n);
    if(typeof b==='string'){
      const pos=position(arguments.length<3?null:offset,false),enc=encoding(length);const data=apply(from,Buffer,[b,enc]);return native(2,n,data,0,size(data),pos);
    }
    if(offset!==null&&typeof offset==='object'){const o=offset;offset=o.offset??0;length=o.length;at=o.position??null;}
    const data=bytes(b);offset=count(offset,size(data));length=length===undefined?size(data)-offset:count(length,size(data)-offset);
    return native(2,n,data,offset,length,position(at,false));
  }
  function readFileSync(p,o){
    o=options(o);const enc=o.encoding;if(enc!==undefined&&enc!==null)encoding(enc);
    const borrowed=typeof p==='number';const n=borrowed?fd(p):openSync(p,o.flag??'r');
    let failed=false;
    try{let total=0;const parts=[];for(;;){const chunk=apply(alloc,Buffer,[min(block,maximum-total||1)]);const got=readSync(n,chunk,0,size(chunk),null);if(!got)break;if(got>maximum-total)limit();total+=got;parts[parts.length]=got===size(chunk)?chunk:apply(subarray,chunk,[0,got]);}
      const out=apply(concat,Buffer,[parts,total]);return enc===undefined||enc===null?out:apply(stringify,out,[enc]);
    }catch(e){failed=true;throw e;}finally{if(!borrowed){try{closeSync(n);}catch(e){if(!failed)throw e;}}}
  }
  function writeWhole(p,data,o,append){
    o=options(o);const enc=encoding(o.encoding);let b;
    if(typeof data==='string'){if(apply(byteLength,Buffer,[data,enc])>maximum)limit();b=apply(from,Buffer,[data,enc]);}else b=bytes(data);
    if(size(b)>maximum)limit();const borrowed=typeof p==='number';const n=borrowed?fd(p):openSync(p,o.flag??(append?'a':'w'),o.mode);
    let failed=false;
    try{let offset=0;while(offset<size(b)){const got=native(2,n,b,offset,min(65536,size(b)-offset),-1);if(!got)throw new Error('File write made no progress');offset+=got;}}
    catch(e){failed=true;throw e;}finally{if(!borrowed){try{closeSync(n);}catch(e){if(!failed)throw e;}}}
  }
  function writeFileSync(p,data,o){writeWhole(p,data,o,false);}
  function appendFileSync(p,data,o){writeWhole(p,data,o,true);}
  for(const [fn,n] of [[openSync,3],[readSync,5],[writeSync,5]])define(fn,'length',{__proto__:null,value:n,configurable:true});
  return {openSync,readSync,writeSync,closeSync,readFileSync,writeFileSync,appendFileSync};
})
