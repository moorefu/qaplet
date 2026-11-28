/* SPDX-License-Identifier: MIT */
(function(native, path, urls, buffers, maximum, windows, block, abort) {
  'use strict';
  /* Private operation protocol, mirrored by enum file_operation in C. */
  const OPEN=0, READ=1, WRITE=2, CLOSE=3, VALIDATE_FLAGS=4,
    REMAINING=5, VALIDATE_PATH=6, IS_NATIVE_ERROR=7,
    OPEN_ASYNC=8, READ_ASYNC=9, WRITE_ASYNC=10, CLOSE_ASYNC=11, STAT_ASYNC=12,
    WHOLE_READ=13, WHOLE_WRITE=14, CANCEL=15,
    STAT=16, LSTAT=17,
    MKDIR=18, RENAME=19, UNLINK=20, ACCESS=21, EXISTS=22, READDIR=23,
    MKDIR_RECURSIVE=24, RM=25, REALPATH=26, METADATA_ASYNC=27;
  const apply=Reflect.apply, getProto=Object.getPrototypeOf, desc=Object.getOwnPropertyDescriptor, define=Object.defineProperty;
  const U8=Uint8Array, AB=ArrayBuffer, DV=DataView, isView=AB.isView;
  const ta=getProto(U8.prototype), tb=desc(ta,'buffer').get, to=desc(ta,'byteOffset').get, tl=desc(ta,'byteLength').get;
  const db=desc(DV.prototype,'buffer').get, doff=desc(DV.prototype,'byteOffset').get, dl=desc(DV.prototype,'byteLength').get;
  const Buffer=buffers.Buffer, from=Buffer.from, alloc=Buffer.alloc, concat=Buffer.concat, stringify=Buffer.prototype.toString, byteLength=Buffer.byteLength, isEncoding=Buffer.isEncoding;
  const resolve=path.resolve, joinPath=path.join, namespaced=path.toNamespacedPath, fileURLToPath=urls.fileURLToPath, urlProto=urls.URL.prototype;
  const uh=desc(urlProto,'href').get, up=desc(urlProto,'protocol').get, un=desc(urlProto,'hostname').get, uPath=desc(urlProto,'pathname').get;
  const bigint=BigInt, integer=Number.isInteger, safe=Number.isSafeInteger, min=Math.min, round=Math.round, parseOctal=parseInt,
    subarray=Buffer.prototype.subarray, regexTest=RegExp.prototype.test, lower=String.prototype.toLowerCase;
  const size=v=>apply(tl,v,[]);
  const {TypeError,RangeError,Error,Date,Promise}=globalThis;
  const nextTick=process.nextTick;
  const listenAbort=abort.listen,removeAbort=abort.remove,rollbackAbort=abort.rollback;
  /* The pinned engine returns zero for an out-of-bounds DataView length.
   * Node's observable getter throws TypeError. Keep ordinary property lookup
   * (including user overrides) and correct only this intrinsic in Node mode. */
  const getByte=DV.prototype.getUint8, rangePrototype=RangeError.prototype;
  const checkedDataViewLength=function(){
    const n=apply(dl,this,[]);
    if(n===0){try{apply(getByte,this,[0]);}catch(e){if(!native(IS_NATIVE_ERROR,e)||getProto(e)!==rangePrototype)throw e;}}
    return n;
  };
  define(checkedDataViewLength,'name',{__proto__:null,value:'get byteLength',configurable:true});
  define(DV.prototype,'byteLength',{__proto__:null,get:checkedDataViewLength,configurable:true});
  function type(code='ERR_INVALID_ARG_TYPE'){const e=new TypeError('Invalid file argument');e.code=code;throw e;}
  function range(){const e=new RangeError('File argument out of range');e.code='ERR_OUT_OF_RANGE';throw e;}
  function limit(){const e=new RangeError('File data limit');e.code='ERR_QAPLET_LIMIT';throw e;}
  function fileDescriptor(n){return typeof n==='number'&&integer(n)&&n>=-2147483648&&n<=2147483647;}
  function fd(n){if(typeof n!=='number')type();if(!integer(n)||n<0||n>2147483647)range();return n;}
  function count(n,max){if(typeof n!=='number')type();if(!integer(n)||n<0||n>max)range();return n;}
  function stringWriteBytes(value,codec){
    const enc=typeof codec==='string'&&apply(isEncoding,Buffer,[codec])?codec:'utf8';
    if(apply(lower,enc,[])==='hex'&&(value.length&1))type('ERR_INVALID_ARG_VALUE');
    return apply(from,Buffer,[value,enc]);
  }
  function bytes(v){
    if(!apply(isView,AB,[v]))type();
    let b,o,n;try{b=apply(tb,v,[]);o=apply(to,v,[]);n=apply(tl,v,[]);}catch(e){b=apply(db,v,[]);o=apply(doff,v,[]);n=apply(dl,v,[]);}
    return new U8(b,o,n);
  }
  function viewSize(v){
    if(!apply(isView,AB,[v]))type();
    try{return apply(tl,v,[]);}catch(e){try{return apply(dl,v,[]);}catch(e){return 0;}}
  }
  function filepath(v){
    if(typeof v==='string')return v;
    if(apply(isView,AB,[v]))type('ERR_QAPLET_UNSUPPORTED');
    if(v===null||typeof v!=='object')type();
    let href,protocol,hostname,pathname;
    try{href=apply(uh,v,[]);protocol=apply(up,v,[]);hostname=apply(un,v,[]);pathname=apply(uPath,v,[]);}catch(e){type();}
    return apply(fileURLToPath,undefined,[{__proto__:null,href,protocol,hostname,pathname}]);
  }
  function validated(v){const p=filepath(v);native(VALIDATE_PATH,p);return p;}
  function location(p){return [p,p===''?'':windows?apply(resolve,undefined,[p]):p[0]==='/'?p:apply(resolve,undefined,[])+'/'+p];}
  function options(v,defaults){
    if(v===undefined||v===null||typeof v==='function')return defaults;
    if(typeof v==='string')v={__proto__:null,...defaults,encoding:v};
    else if(typeof v!=='object')type();
    if(v.encoding!=='buffer'){const enc=v.encoding;if(enc && !apply(isEncoding,Buffer,[enc]))type('ERR_INVALID_ARG_VALUE');}
    return v;
  }
  function mode(v){if(v===undefined||v===null)return 438;if(typeof v==='string'){if(!apply(regexTest,/^[0-7]+$/,[v]))type('ERR_INVALID_ARG_VALUE');v=parseOctal(v,8);}return count(v,4294967295);}
  function openSync(p,flags='r',m=438){p=validated(p);native(VALIDATE_FLAGS,flags);m=mode(m);const loc=location(p);return native(OPEN,loc[1],flags,m,loc[0]);}
  function open(p,flags,m,callback){
    if(typeof flags==='function'){callback=flags;flags='r';m=undefined;}
    else if(typeof m==='function'){callback=m;m=undefined;}
    if(typeof callback!=='function')type();
    try{
      p=validated(p);native(VALIDATE_FLAGS,flags);m=mode(m);
      const loc=location(p);
      native(OPEN_ASYNC,loc[1],flags,m,loc[0],(error,value)=>{
        if(error)callback(error);else callback(null,value);
      });
    }catch(error){
      if(error?.code!=='ERR_QAPLET_LIMIT')throw error;
      nextTick(callback,error);
    }
  }
  function closeSync(n){native(CLOSE,fd(n));}
  function asyncIO(callback,operation,n,...args){
    try{native(operation,n,...args,callback);return true;}
    catch(error){
      if(error?.code!=='EBADF'&&error?.code!=='ERR_QAPLET_LIMIT')throw error;
      nextTick(callback,error);
      return false;
    }
  }
  function close(n,callback){
    n=fd(n);
    if(typeof callback!=='function')type();
    asyncIO(error=>callback(error),CLOSE_ASYNC,n);
  }
  function position(v,reading,length=0){
    if(v===undefined||v===null)return -1;
    if(!reading)return typeof v==='number'&&integer(v)&&v>=-9223372036854775808&&v<9223372036854775808?v:-1;
    if(typeof v==='bigint'){if(v< -1n||v>9223372036854775807n||(length>0&&v>9223372036854775807n-bigint(length)))range();return v;}
    if(typeof v!=='number')type();if(!safe(v)||v< -1)range();return v;
  }
  function readSync(n,b,offset,length,at){
    if(!apply(isView,AB,[b]))type();
    if(arguments.length<=3||typeof offset==='object'){
      if(offset!==undefined&&offset!==null&&typeof offset!=='object')type();
      const o=offset??{__proto__:null};offset=o.offset;if(offset===undefined)offset=0;
      length=o.length;if(length===undefined)length=b.byteLength-offset;
      at=o.position;if(at===undefined)at=null;
    }
    offset=offset===undefined?0:count(offset,9007199254740991);length|=0;
    at=position(at,true,length);if(length===0)return 0;
    if(b.byteLength===0)type('ERR_INVALID_ARG_VALUE');
    const publicLength=b.byteLength;
    if(length<0||length>publicLength-offset)range();
    const data=bytes(b);return native(READ,fd(n),data,offset,length,at);
  }
  function writeSync(n,b,offset,length,at){
    if(!apply(isView,AB,[b])){
      if(typeof b!=='string')type();
      const data=stringWriteBytes(b,length);return native(WRITE,fd(n),data,0,size(data),position(offset,false));
    }
    if(typeof offset==='object'){
      const o=offset??{__proto__:null};offset=o.offset;if(offset===undefined)offset=0;
      length=o.length;if(length===undefined)length=b.byteLength-offset;
      at=o.position;if(at===undefined)at=null;
    }
    offset=offset==null?0:count(offset,9007199254740991);
    if(typeof length!=='number')length=b.byteLength-offset;
    const publicLength=b.byteLength;
    if(typeof length!=='number'||!integer(length)||length<0||offset>publicLength||length>publicLength-offset)range();
    if(length===0&&offset>viewSize(b))range();
    const data=length===0?null:bytes(b);return native(WRITE,fd(n),data,offset,length,position(at,false));
  }
  function read(n,b,offset,length,at,callback){
    n=fd(n);
    if(typeof b==='function'){callback=b;b=undefined;}
    if(!apply(isView,AB,[b])){
      if(b!=null&&typeof b!=='object')type();
      if(typeof offset==='function')callback=offset;
      offset=b;b=b?.buffer??apply(alloc,Buffer,[16384]);
    }
    if(typeof offset==='function'){callback=offset;offset=undefined;}
    if(typeof length==='function'){callback=length;length=undefined;}
    if(typeof at==='function'){callback=at;at=undefined;}
    if(typeof callback!=='function')type();
    if(offset!=null&&typeof offset==='object'){
      const o=offset;offset=o.offset;length=o.length;at=o.position;
    }
    const span=viewSize(b);
    offset=offset==null?0:count(offset,span);
    length=length==null?span-offset:count(length,span-offset);
    at=position(at,true,length);
    if(!length){nextTick(callback,null,0,b);return;}
    asyncIO((error,total)=>callback(error,total??0,b),READ_ASYNC,n,bytes(b),offset,length,at);
  }
  function write(n,b,offset,length,at,callback){
    n=fd(n);
    if(typeof offset==='function'){callback=offset;offset=undefined;}
    if(typeof length==='function'){callback=length;length=undefined;}
    if(typeof at==='function'){callback=at;at=undefined;}
    if(typeof callback!=='function')type();
    if(typeof b==='string'){
      const data=stringWriteBytes(b,length);
      asyncIO((error,total)=>callback(error,total??0,b),WRITE_ASYNC,n,data,0,size(data),position(offset,false));
      return;
    }
    if(offset!=null&&typeof offset==='object'){
      const o=offset;offset=o.offset;length=o.length;at=o.position;
    }
    const span=viewSize(b);
    offset=offset==null?0:count(offset,span);
    length=length==null?span-offset:count(length,span-offset);
    asyncIO((error,total)=>callback(error,total??0,b),WRITE_ASYNC,n,length?bytes(b):null,offset,length,position(at,false));
  }
  class Stats {
    constructor(dev,mode,nlink,uid,gid,rdev,blksize,ino,size,blocks,atimeMs,mtimeMs,ctimeMs,birthtimeMs){
      this.dev=dev;this.mode=mode;this.nlink=nlink;this.uid=uid;this.gid=gid;this.rdev=rdev;
      this.blksize=blksize;this.ino=ino;this.size=size;this.blocks=blocks;
      this.atimeMs=atimeMs;this.mtimeMs=mtimeMs;this.ctimeMs=ctimeMs;this.birthtimeMs=birthtimeMs;
    }
    isFile(){return (this.mode&0xf000)===0x8000;}
    isDirectory(){return (this.mode&0xf000)===0x4000;}
    isBlockDevice(){return (this.mode&0xf000)===0x6000;}
    isCharacterDevice(){return (this.mode&0xf000)===0x2000;}
    isSymbolicLink(){return (this.mode&0xf000)===0xa000;}
    isFIFO(){return (this.mode&0xf000)===0x1000;}
    isSocket(){return (this.mode&0xf000)===0xc000;}
  }
  for (const name of ['atime', 'mtime', 'ctime', 'birthtime']) {
    const cache = (target, value) => define(target, name, {
      __proto__: null, value, configurable: true, enumerable: true, writable: true
    });
    define(Stats.prototype, name, {
      __proto__: null, configurable: true, enumerable: true,
      get() {
        const date = new Date(round(this[name + 'Ms']));
        cache(this, date);
        return date;
      },
      set(value) { cache(this, value); }
    });
  }
  function statsFromFields(fields) {
    return new Stats(fields[0], fields[1], fields[2], fields[3], fields[4], fields[5], fields[6],
      fields[7], fields[8], fields[9], fields[10], fields[11], fields[12], fields[13]);
  }
  function promiseCall(fn,args){
    return new Promise((resolve,reject)=>fn(...args,(error,value)=>{if(error)reject(error);else resolve(value);}));
  }
  function closedHandle(syscall){
    const error=new Error('File handle is closed');
    error.code='EBADF';error.syscall=syscall;
    return error;
  }
  const fileHandleKey={__proto__:null};
  let isFileHandle,handleWhole;
  class FileHandle {
    #fd;
    #requests=0;
    #closing;
    #whenIdle;
    constructor(key,n){if(key!==fileHandleKey)type();this.#fd=n;}
    static {
      isFileHandle=value=>value!==null&&typeof value==='object'&&#fd in value;
      handleWhole=(value,data,options,operation,flag)=>{
        if(value.#fd<0)return new Promise(range);
        const syscall=operation===WHOLE_READ?'readFile':flag==='a'?'appendFile':'writeFile';
        return value.#run(syscall,(n,done,retire)=>runWhole(prepareWhole(n,data,options,operation,flag,true),done,retire));
      };
    }
    get fd(){return this.#fd;}
    #retire(){
      --this.#requests;
      if(!this.#requests&&this.#whenIdle){const start=this.#whenIdle;this.#whenIdle=undefined;start();}
    }
    #run(syscall,fn){
      return new Promise((resolve,reject)=>{
        if(this.#fd<0||this.#closing){reject(closedHandle(syscall));return;}
        ++this.#requests;
        const done=(error,result)=>{if(error)reject(error);else resolve(result);};
        let physical=false;
        const retire=()=>{if(!physical){physical=true;this.#retire();}};
        try{fn(this.#fd,done,retire);}
        catch(error){reject(error);retire();}
      });
    }
    read(...args){
      return this.#run('read',(n,done,retire)=>read(n,...args,(error,bytesRead,buffer)=>{
        try{done(error,{bytesRead,buffer});}finally{retire();}
      }));
    }
    write(...args){
      return this.#run('write',(n,done,retire)=>write(n,...args,(error,bytesWritten,buffer)=>{
        try{done(error,{bytesWritten,buffer});}finally{retire();}
      }));
    }
    stat(o){
      return this.#run('fstat',(n,done,retire)=>{
        const bigint=o?.bigint;
        if(bigint!==undefined&&typeof bigint!=='boolean')type();
        if(bigint)type('ERR_QAPLET_UNSUPPORTED');
        asyncIO((error,values)=>{
          try{done(error,error?undefined:statsFromFields(values));}
          catch(cause){done(cause);}
          finally{retire();}
        },STAT_ASYNC,n);
      });
    }
    close(){
      if(this.#closing)return this.#closing;
      if(this.#fd<0)return new Promise(resolve=>resolve());
      this.#closing=new Promise((resolve,reject)=>{
        const start=()=>{
          const accepted=asyncIO(error=>{
            this.#closing=undefined;
            if(error?.code!=='ERR_QAPLET_LIMIT')this.#fd=-1;
            if(error)reject(error);else resolve();
          },CLOSE_ASYNC,this.#fd);
          if(accepted)this.#fd=-1;
        };
        if(this.#requests)this.#whenIdle=start;else start();
      });
      return this.#closing;
    }
  }
  async function openPromise(p,flags,m){
    const n=await promiseCall(open,[p,flags,m]);
    return new FileHandle(fileHandleKey,n);
  }
  define(openPromise,'name',{__proto__:null,value:'open',configurable:true});
  function prepareWhole(p,data,o,operation,defaultFlag,acceptFD){
    const reading=operation===WHOLE_READ;
    o=options(o,{__proto__:null,encoding:reading?null:'utf8',flag:defaultFlag,mode:438});
    const codec=o.encoding,signal=o.signal;
    if(signal!==undefined&&(signal===null||typeof signal!=='object'||!('aborted' in signal)))type();
    if(reading){if(o.buffer!==undefined)type('ERR_QAPLET_UNSUPPORTED');}
    else {
      const flush=o.flush??false;
      if(typeof flush!=='boolean')type();
      if(flush)type('ERR_QAPLET_UNSUPPORTED');
      if(typeof data==='string'){
        const enc=codec||'utf8';
        if(apply(byteLength,Buffer,[data,enc])>maximum)limit();
        data=apply(from,Buffer,[data,enc]);
      }else data=bytes(data);
    }
    const length=reading?0:size(data);
    if(length>maximum)limit();
    if(acceptFD&&fileDescriptor(p))return {operation,p:fd(p),data,length,codec,signal};
    const loc=location(validated(p));
    const flag=o.flag??defaultFlag;
    native(VALIDATE_FLAGS,flag);
    return {operation,p:loc[1],path:loc[windows?1:0],flags:flag,mode:mode(o.mode),data,length,codec,signal};
  }
  function abortError(signal){
    const error=new Error('The operation was aborted',{cause:signal.reason});
    error.name='AbortError';error.code='ABORT_ERR';return error;
  }
  const allocateResult=length=>apply(alloc,Buffer,[length]);
  function runWhole(request,callback,retire){
    const {operation,p,path,flags,mode,data,length,codec,signal}=request;
    let settled=false,subscribed=false,id;
    const remove=()=>{
      if(!subscribed)return;
      subscribed=false;
      try{removeAbort(signal,onAbort);}catch{rollbackAbort(signal,onAbort);}
    };
    const complete=(error,value,deferred)=>{
      if(settled)return;
      settled=true;
      remove();
      if(!error&&operation===WHOLE_READ&&codec){
        try{value=apply(stringify,value,[codec]);}catch(cause){error=cause;}
      }
      if(deferred)nextTick(callback,error,value);else callback(error,value);
    };
    const onAbort=()=>{
      if(settled)return;
      if(id!==undefined)native(CANCEL,id);
      complete(abortError(signal),undefined,true);
      if(id===undefined)retire?.();
    };
    const deliver=(error,value)=>{
      try{complete(error,value,false);}finally{retire?.();}
    };
    try {
      if(signal){
        if(signal.aborted){onAbort();return;}
        try{listenAbort(signal,onAbort);subscribed=true;}
        catch(error){rollbackAbort(signal,onAbort);throw error;}
        if(settled){remove();return;}
        if(signal.aborted){onAbort();return;}
      }
      id=native(operation,p,[path,allocateResult],flags,mode,data,length,deliver);
    }catch(error){complete(error,undefined,true);retire?.();}
  }
  function wholeCallback(p,data,o,callback,operation,flag){
    if(typeof o==='function'){callback=o;o=undefined;}
    if(typeof callback!=='function')type();
    let request;
    try{request=prepareWhole(p,data,o,operation,flag,true);}
    catch(error){if(error?.code!=='ERR_QAPLET_LIMIT')throw error;nextTick(callback,error);return;}
    runWhole(request,(error,value)=>{
      if(error||operation===WHOLE_WRITE)callback(error);else callback(null,value);
    });
  }
  function readFile(p,o,callback){wholeCallback(p,undefined,o,callback,WHOLE_READ,'r');}
  function writeFile(p,data,o,callback){wholeCallback(p,data,o,callback,WHOLE_WRITE,'w');}
  function appendFile(p,data,o,callback){wholeCallback(p,data,o,callback,WHOLE_WRITE,'a');}
  function wholePromise(p,data,o,operation,flag){
    if(isFileHandle(p))return handleWhole(p,data,o,operation,flag);
    return new Promise((resolve,reject)=>{
      const request=prepareWhole(p,data,o,operation,flag,false);
      runWhole(request,(error,value)=>{if(error)reject(error);else resolve(value);});
    });
  }
  function readFileSync(p,o){
    o=options(o,{__proto__:null,flag:'r'});
    if(o.buffer!==undefined)type('ERR_QAPLET_UNSUPPORTED');
    const fast=o.encoding==='utf8'||o.encoding==='utf-8';
    const borrowed=fileDescriptor(p);let flag;
    if(fast){if(!borrowed)p=validated(p);flag=o.flag;native(VALIDATE_FLAGS,flag===undefined?'r':flag);}
    const n=borrowed?(fast?p:fd(p)):openSync(p,fast?flag:o.flag);
    try{let total=0;const parts=[];let hint=native(REMAINING,n,fast);if(hint>maximum)limit();for(;;){const chunk=apply(alloc,Buffer,[hint||min(block,maximum-total||1)]);hint=0;const got=readSync(n,chunk,0,size(chunk),null);if(!got)break;if(got>maximum-total)limit();total+=got;parts[parts.length]=got===size(chunk)?chunk:apply(subarray,chunk,[0,got]);}
      const out=parts.length===1?parts[0]:apply(concat,Buffer,[parts,total]);return fast?apply(stringify,out,['utf8']):o.encoding?apply(stringify,out,[o.encoding]):out;
    }finally{if(!borrowed)closeSync(n);}
  }
  function writeFileSync(p,data,o){
    o=options(o,{__proto__:null,encoding:'utf8',mode:438,flag:'w',flush:false});
    const flush=o.flush??false;if(typeof flush!=='boolean')type();if(flush)type('ERR_QAPLET_UNSUPPORTED');
    const flag=o.flag||'w';let b,m;
    const fast=typeof data==='string'&&(o.encoding==='utf8'||o.encoding==='utf-8');
    if(fast){if(!fileDescriptor(p))p=validated(p);native(VALIDATE_FLAGS,flag);m=mode(o.mode);if(apply(byteLength,Buffer,[data,'utf8'])>maximum)limit();b=apply(from,Buffer,[data,'utf8']);}
    else if(typeof data==='string'){const enc=o.encoding||'utf8';if(apply(byteLength,Buffer,[data,enc])>maximum)limit();data=apply(from,Buffer,[data,enc]);b=data;}
    else {if(viewSize(data)>maximum)limit();}
    if(b!==undefined&&size(b)>maximum)limit();const borrowed=fileDescriptor(p);const n=borrowed?p:openSync(p,flag,fast?m:o.mode);
    try{let offset=0;let length=fast?size(b):data.byteLength;
      while(length>0){
        if(length>maximum-offset)limit();
        const got=fast?native(WRITE,n,b,offset,min(block,length),-1):writeSync(n,data,offset,length);
        if(!got)throw new Error('File write made no progress');offset+=got;length-=got;
      }
    }
    finally{if(!borrowed)closeSync(n);}
  }
  function appendFileSync(p,data,o){
    o=options(o,{__proto__:null,encoding:'utf8',mode:438,flag:'a'});
    const copy={__proto__:null,...o};if(!copy.flag||fileDescriptor(p))copy.flag='a';writeFileSync(p,data,copy);
  }
  const fileTypes = [['isFile', 0o100000], ['isDirectory', 0o040000],
    ['isBlockDevice', 0o060000], ['isCharacterDevice', 0o020000],
    ['isSymbolicLink', 0o120000], ['isFIFO', 0o010000], ['isSocket', 0o140000]];
  const direntMode = new WeakMap();
  const setDirentMode = direntMode.set, getDirentMode = direntMode.get;
  function Dirent(name, mode, parentPath) {
    this.name = name;
    this.parentPath = parentPath;
    apply(setDirentMode, direntMode, [this, mode]);
  }
  for (const [name, kind] of fileTypes) {
    define(Dirent.prototype, name, { __proto__: null, configurable: true, writable: true,
      value() { return (apply(getDirentMode, direntMode, [this]) & 0o170000) === kind; } });
  }
  function statPath(operation, p, o) {
    p = validated(p);
    if (o.bigint === true) type('ERR_QAPLET_UNSUPPORTED');
    const loc = location(p);
    const fields = native(operation, loc[1], loc[windows ? 1 : 0], o.throwIfNoEntry !== false);
    if (fields !== undefined) return statsFromFields(fields);
  }
  function statSync(p, options = { __proto__: null }) { return statPath(STAT, p, options); }
  function lstatSync(p, options = { __proto__: null }) { return statPath(LSTAT, p, options); }
  function queueMetadata(operation, p, dest, mode, complete, work) {
    try {
      p = validated(p);
      const source = operation === REALPATH ? [p, apply(resolve, undefined, [p])] : location(p);
      const target = operation === RENAME ? location(validated(dest)) : [];
      const display = windows ? 1 : 0;
      const id = native(METADATA_ASYNC, operation, source[1], source[display], complete, target[1], target[display], mode, work !== undefined);
      if (work !== undefined) work.id = id;
      return p;
    } catch (error) {
      if (error?.code !== 'ERR_QAPLET_LIMIT') throw error;
      nextTick(complete, error);
    }
  }
  function statCallback(operation, p, o, callback) {
    if (typeof o === 'function' && callback === undefined) { callback = o; o = undefined; }
    if (typeof callback !== 'function') type();
    if (o?.bigint === true) type('ERR_QAPLET_UNSUPPORTED');
    const complete = (error, fields) => error ? callback(error) : callback(null, statsFromFields(fields));
    queueMetadata(operation, p, undefined, 0, complete);
  }
  function stat(p, o, callback) { statCallback(STAT, p, o, callback); }
  function lstat(p, o, callback) { statCallback(LSTAT, p, o, callback); }
  const constants = Object.freeze({ __proto__: null, F_OK: 0, R_OK: 4, W_OK: 2, X_OK: 1 });
  function mutate(operation, p, dest, m) {
    const source = location(p);
    const target = dest === undefined ? [] : location(dest);
    const display = windows ? 1 : 0;
    return native(operation, source[1], source[display], target[1], target[display], m);
  }
  function mkdirOptions(options) {
    let m = 511, recursive = false;
    if (typeof options === 'number' || typeof options === 'string') m = mode(options);
    else if (options) {
      if (options.recursive !== undefined) {
        recursive = options.recursive;
        if (typeof recursive !== 'boolean') type();
      }
      const permissions = options.mode;
      if (permissions === null) type();
      if (permissions !== undefined) m = mode(permissions);
    }
    return [m, recursive];
  }
  function mkdirSync(p, options) {
    const [m, recursive] = mkdirOptions(options);
    p = validated(p);
    if (!recursive) return mutate(MKDIR, p, undefined, m);
    const loc = location(p);
    const created = native(MKDIR_RECURSIVE, loc[1], loc[windows ? 1 : 0], p, m);
    return windows && created !== undefined ? apply(namespaced, undefined, [created]) : created;
  }
  function renameSync(p, dest) { return mutate(RENAME, validated(p), validated(dest), 0); }
  function unlinkSync(p) { return mutate(UNLINK, validated(p), undefined, 0); }
  function mkdir(p, options, callback) {
    if (typeof options === 'function' && callback === undefined) { callback = options; options = undefined; }
    if (typeof callback !== 'function') type();
    const [m, recursive] = mkdirOptions(options);
    queueMetadata(recursive ? MKDIR_RECURSIVE : MKDIR, p, undefined, m, (error, created) => {
      if (error) callback(error);
      else callback(null, windows && created !== undefined ? apply(namespaced, undefined, [created]) : created);
    });
  }
  function rename(p, dest, callback) {
    if (typeof callback !== 'function') type();
    queueMetadata(RENAME, p, dest, 0, error => callback(error));
  }
  function unlink(p, callback) {
    if (typeof callback !== 'function') type();
    queueMetadata(UNLINK, p, undefined, 0, error => callback(error));
  }
  class SystemError extends Error {
    constructor(p) {
      super('Path is a directory');
      this.code = 'ERR_FS_EISDIR';
      this.errno = 21;
      this.syscall = 'rm';
      this.path = p;
      this.info = { code: 'EISDIR', message: 'is a directory', path: p, syscall: 'rm', errno: 21 };
    }
  }
  function removeOptions(o) {
    if (o !== undefined && (o === null || typeof o !== 'object')) type();
    const recursive = o?.recursive;
    const force = o?.force;
    if (recursive !== undefined && typeof recursive !== 'boolean') type();
    if (force !== undefined && typeof force !== 'boolean') type();
    if (o?.maxRetries > 0 || o?.retryDelay !== undefined) type('ERR_QAPLET_UNSUPPORTED');
    return [!!force, !!recursive];
  }
  function rmSync(p, o) {
    p = validated(p);
    const [force, recursive] = removeOptions(o);
    const loc = location(p);
    if (native(RM, loc[1], loc[windows ? 1 : 0], force, recursive)) throw new SystemError(p);
  }
  function rm(p, o, callback) {
    if (typeof o === 'function' && callback === undefined) { callback = o; o = undefined; }
    if (typeof callback !== 'function') type();
    const [force, recursive] = removeOptions(o);
    const mode = (force ? 1 : 0) | (recursive ? 2 : 0); // Native remove_option protocol.
    const signal = o?.signal;
    if (signal == null) {
      let display;
      display = queueMetadata(RM, p, undefined, mode, (error, nonrecursiveDirectory) => {
        callback(error || (nonrecursiveDirectory ? new SystemError(display) : null));
      });
      return;
    }
    if (typeof signal !== 'object' || typeof signal.aborted !== 'boolean') type();
    try { p = validated(p); }
    catch (error) {
      if (error?.code !== 'ERR_QAPLET_LIMIT') throw error;
      nextTick(callback, error);
      return;
    }
    const work = { __proto__: null };
    let settled = false, listening = false;
    const remove = () => {
      if (!listening) return;
      listening = false;
      try { removeAbort(signal, onAbort); } catch { rollbackAbort(signal, onAbort); }
    };
    const finish = (error, directory, defer = false) => {
      if (settled) return;
      settled = true;
      remove();
      const failure = error || (directory ? new SystemError(p) : null);
      if (defer) nextTick(callback, failure); else callback(failure);
    };
    const onAbort = () => {
      if (settled) return;
      if (work.id !== undefined) native(CANCEL, work.id);
      finish(abortError(signal), false, true);
    };
    if (signal.aborted) { onAbort(); return; }
    try { listenAbort(signal, onAbort); listening = true; }
    catch (error) { rollbackAbort(signal, onAbort); finish(error, false, true); return; }
    if (signal.aborted) { onAbort(); return; }
    try { queueMetadata(RM, p, undefined, mode, finish, work); }
    catch (error) { remove(); throw error; }
  }
  function accessSync(p, m) {
    p = validated(p);
    return mutate(ACCESS, p, undefined, count(m ?? 0, 7));
  }
  function access(p, m, callback) {
    if (typeof m === 'function' && callback === undefined) { callback = m; m = undefined; }
    if (typeof callback !== 'function') type();
    queueMetadata(ACCESS, p, undefined, count(m ?? 0, 7), error => callback(error));
  }
  function existsSync(p) {
    try { p = validated(p); }
    catch (error) {
      if (error.code === 'ERR_INVALID_ARG_TYPE' || error.code === 'ERR_INVALID_ARG_VALUE' ||
          error.code === 'ERR_INVALID_URL_SCHEME' || error.code === 'ERR_INVALID_FILE_URL_PATH' ||
          error.code === 'ERR_INVALID_FILE_URL_HOST') return false;
      throw error;
    }
    return mutate(EXISTS, p, undefined, 0);
  }
  function readDirectoryOptions(o) {
    o = options(o, { __proto__: null });
    const recursive = o.recursive;
    if (recursive != null && typeof recursive !== 'boolean') type();
    const enc = o.encoding || 'utf8';
    if (recursive && enc !== 'utf8' && enc !== 'utf-8') type('ERR_QAPLET_UNSUPPORTED');
    const types = !!o.withFileTypes;
    const flags = (types ? 1 : 0) | (recursive ? 2 : 0); // Native directory_options protocol.
    return [types, enc, flags];
  }
  function decodeDirectory(entries, types, enc, p) {
    for (let i = 0; i < entries.length; ++i) {
      const entry = entries[i];
      const buffer = apply(from, Buffer, [new U8(entry[0])]);
      const name = enc === 'buffer' ? buffer : apply(stringify, buffer, [enc]);
      const parent = entry[2] === undefined ? p : apply(joinPath, undefined, [p, entry[2]]);
      entries[i] = types ? new Dirent(name, entry[1], parent) : name;
    }
    return entries;
  }
  function readdirSync(p, o) {
    const [types, enc, flags] = readDirectoryOptions(o);
    p = validated(p);
    const loc = location(p);
    return decodeDirectory(native(READDIR, loc[1], loc[windows ? 1 : 0], flags), types, enc, p);
  }
  function readdir(p, o, callback) {
    if (typeof o === 'function' && callback === undefined) { callback = o; o = undefined; }
    if (typeof callback !== 'function') type();
    const [types, enc, flags] = readDirectoryOptions(o);
    let display;
    display = queueMetadata(READDIR, p, undefined, flags, (error, entries) => {
      if (error) return callback(error);
      let decoded;
      try { decoded = decodeDirectory(entries, types, enc, display); }
      catch (failure) { return callback(failure); }
      callback(null, decoded);
    });
  }
  function encodeRealpath(resolved, enc) {
    if (enc === 'utf8' || enc === 'utf-8') return resolved;
    const buffer = apply(from, Buffer, [resolved, 'utf8']);
    return enc === 'buffer' ? buffer : apply(stringify, buffer, [enc]);
  }
  function realpathSync(p, o) {
    o = options(o, { __proto__: null });
    p = validated(p);
    const enc = o.encoding || 'utf8';
    const resolved = native(REALPATH, apply(resolve, undefined, [p]));
    return encodeRealpath(resolved, enc);
  }
  function realpath(p, o, callback) {
    if (typeof o === 'function' && callback === undefined) { callback = o; o = undefined; }
    if (typeof callback !== 'function') type();
    const enc = options(o, { __proto__: null }).encoding || 'utf8';
    queueMetadata(REALPATH, p, undefined, 0, (error, resolved) => {
      if (error) return callback(error);
      let encoded;
      try { encoded = encodeRealpath(resolved, enc); }
      catch (failure) { return callback(failure); }
      callback(null, encoded);
    });
  }
  for(const [fn,n] of [[openSync,3],[readSync,5],[writeSync,5]])define(fn,'length',{__proto__:null,value:n,configurable:true});
  const promises={open:openPromise,readFile:function readFile(p,o){return wholePromise(p,undefined,o,WHOLE_READ,'r');},
    writeFile:function writeFile(p,data,o){return wholePromise(p,data,o,WHOLE_WRITE,'w');},
    appendFile:function appendFile(p,data,o){return wholePromise(p,data,o,WHOLE_WRITE,'a');},
    stat:function stat(p,o){return promiseCall(statCallback,[STAT,p,o]);},
    lstat:function lstat(p,o){return promiseCall(statCallback,[LSTAT,p,o]);},
    mkdir(p,o){return promiseCall(mkdir,[p,o]);},
    rename(p,dest){return promiseCall(rename,[p,dest]);},
    unlink(p){return promiseCall(unlink,[p]);},
    access(p,m){return promiseCall(access,[p,m]);},
    readdir(p,o){return promiseCall(readdir,[p,o]);},
    realpath(p,o){return promiseCall(realpath,[p,o]);},
    rm(p,o){return promiseCall(rm,[p,o]);}};
  const fs={open,read,write,close,readFile,writeFile,appendFile,openSync,readSync,writeSync,closeSync,readFileSync,writeFileSync,appendFileSync,
    stat,lstat,statSync,lstatSync,Stats,mkdir,mkdirSync,rename,renameSync,unlink,unlinkSync,rm,rmSync,access,accessSync,existsSync,constants,readdir,readdirSync,Dirent,realpath,realpathSync,
    get promises(){return promises;}};
  return {fs,promises};
})
