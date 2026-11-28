/* SPDX-License-Identifier: MIT */
(function(native, path, urls, buffers, maximum, windows, block) {
  'use strict';
  /* Private operation protocol, mirrored by enum file_operation in C. */
  const OPEN=0, READ=1, WRITE=2, CLOSE=3, VALIDATE_FLAGS=4,
    REMAINING=5, VALIDATE_PATH=6, IS_NATIVE_ERROR=7, STAT=16, LSTAT=17,
    MKDIR=18, RENAME=19, UNLINK=20, ACCESS=21, EXISTS=22, READDIR=23,
    MKDIR_RECURSIVE=24, RM=25, REALPATH=26;
  const apply=Reflect.apply, getProto=Object.getPrototypeOf, desc=Object.getOwnPropertyDescriptor, define=Object.defineProperty;
  const U8=Uint8Array, AB=ArrayBuffer, DV=DataView, isView=AB.isView;
  const ta=getProto(U8.prototype), tb=desc(ta,'buffer').get, to=desc(ta,'byteOffset').get, tl=desc(ta,'byteLength').get;
  const db=desc(DV.prototype,'buffer').get, doff=desc(DV.prototype,'byteOffset').get, dl=desc(DV.prototype,'byteLength').get;
  const Buffer=buffers.Buffer, from=Buffer.from, alloc=Buffer.alloc, concat=Buffer.concat, stringify=Buffer.prototype.toString, byteLength=Buffer.byteLength, isEncoding=Buffer.isEncoding;
  const resolve=path.resolve, namespaced=path.toNamespacedPath, fileURLToPath=urls.fileURLToPath, urlProto=urls.URL.prototype;
  const uh=desc(urlProto,'href').get, up=desc(urlProto,'protocol').get, un=desc(urlProto,'hostname').get, uPath=desc(urlProto,'pathname').get;
  const bigint=BigInt, integer=Number.isInteger, safe=Number.isSafeInteger, min=Math.min, parseOctal=parseInt,
    subarray=Buffer.prototype.subarray, regexTest=RegExp.prototype.test, lower=String.prototype.toLowerCase;
  const size=v=>apply(tl,v,[]);
  const TypeError=globalThis.TypeError, RangeError=globalThis.RangeError;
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
  function encoding(n){if(n===undefined||n===null)return 'utf8';if(typeof n!=='string'||!apply(isEncoding,Buffer,[n]))type('ERR_INVALID_ARG_VALUE');return n;}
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
  function closeSync(n){native(CLOSE,fd(n));}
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
      /* Native Node string writes default unknown/non-string codecs to UTF-8;
       * position objects/BigInts are not coerced. */
      let enc=typeof length==='string'&&apply(isEncoding,Buffer,[length])?length:'utf8';
      if(apply(lower,enc,[])==='hex'&&(b.length&1))type('ERR_INVALID_ARG_VALUE');
      const data=apply(from,Buffer,[b,enc]);return native(WRITE,fd(n),data,0,size(data),position(offset,false));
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
  const DateConstructor = Date;
  function Stats(dev, mode, nlink, uid, gid, rdev, blksize, ino, size, blocks, atimeMs, mtimeMs, ctimeMs, birthtimeMs) {
    this.dev = dev; this.mode = mode; this.nlink = nlink; this.uid = uid;
    this.gid = gid; this.rdev = rdev; this.blksize = blksize; this.ino = ino;
    this.size = size; this.blocks = blocks;
    this.atimeMs = atimeMs; this.mtimeMs = mtimeMs; this.ctimeMs = ctimeMs;
    this.birthtimeMs = birthtimeMs;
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
    define(Stats.prototype, name, { __proto__: null, configurable: true, writable: true,
      value() { return (this.mode & 0o170000) === kind; } });
    define(Dirent.prototype, name, { __proto__: null, configurable: true, writable: true,
      value() { return (apply(getDirentMode, direntMode, [this]) & 0o170000) === kind; } });
  }
  for (const name of ['atime', 'mtime', 'ctime', 'birthtime']) {
    define(Stats.prototype, name, { __proto__: null, configurable: true, enumerable: true,
      get() { return new DateConstructor(this[name + 'Ms']); } });
  }
  function statPath(operation, p, o) {
    p = validated(p);
    if (o.bigint === true) type('ERR_QAPLET_UNSUPPORTED');
    const loc = location(p);
    const fields = native(operation, loc[1], loc[windows ? 1 : 0], o.throwIfNoEntry !== false);
    if (fields !== undefined) return new Stats(fields[0], fields[1], fields[2], fields[3],
      fields[4], fields[5], fields[6], fields[7], fields[8], fields[9], fields[10], fields[11], fields[12], fields[13]);
  }
  function statSync(p, options = { __proto__: null }) { return statPath(STAT, p, options); }
  function lstatSync(p, options = { __proto__: null }) { return statPath(LSTAT, p, options); }
  const constants = Object.freeze({ __proto__: null, F_OK: 0, R_OK: 4, W_OK: 2, X_OK: 1 });
  function mutate(operation, p, dest, m) {
    const source = location(p);
    const target = dest === undefined ? [] : location(dest);
    const display = windows ? 1 : 0;
    return native(operation, source[1], source[display], target[1], target[display], m);
  }
  function mkdirSync(p, options) {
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
    p = validated(p);
    if (!recursive) return mutate(MKDIR, p, undefined, m);
    const loc = location(p);
    const created = native(MKDIR_RECURSIVE, loc[1], loc[windows ? 1 : 0], p, m);
    return windows && created !== undefined ? apply(namespaced, undefined, [created]) : created;
  }
  function renameSync(p, dest) { return mutate(RENAME, validated(p), validated(dest), 0); }
  function unlinkSync(p) { return mutate(UNLINK, validated(p), undefined, 0); }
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
  function rmSync(p, o) {
    p = validated(p);
    if (o !== undefined && (o === null || typeof o !== 'object')) type();
    const recursive = o?.recursive;
    const force = o?.force;
    if (recursive !== undefined && typeof recursive !== 'boolean') type();
    if (force !== undefined && typeof force !== 'boolean') type();
    if (recursive || o?.maxRetries > 0 || o?.retryDelay !== undefined) type('ERR_QAPLET_UNSUPPORTED');
    const loc = location(p);
    if (native(RM, loc[1], loc[windows ? 1 : 0], !!force)) throw new SystemError(p);
  }
  function accessSync(p, m) {
    p = validated(p);
    return mutate(ACCESS, p, undefined, count(m ?? 0, 7));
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
  function readdirSync(p, o) {
    o = options(o, { __proto__: null });
    p = validated(p);
    const recursive = o.recursive;
    if (recursive != null && typeof recursive !== 'boolean') type();
    if (recursive) type('ERR_QAPLET_UNSUPPORTED');
    const types = !!o.withFileTypes;
    const enc = o.encoding || 'utf8';
    const loc = location(p);
    const entries = native(READDIR, loc[1], loc[windows ? 1 : 0], types);
    for (let i = 0; i < entries.length; ++i) {
      const entry = entries[i];
      const buffer = apply(from, Buffer, [new U8(entry[0])]);
      const name = enc === 'buffer' ? buffer : apply(stringify, buffer, [enc]);
      entries[i] = types ? new Dirent(name, entry[1], p) : name;
    }
    return entries;
  }
  function realpathSync(p, o) {
    o = options(o, { __proto__: null });
    p = validated(p);
    const enc = o.encoding || 'utf8';
    const resolved = native(REALPATH, p === '' ? '' : apply(resolve, undefined, [p]));
    if (enc === 'utf8' || enc === 'utf-8') return resolved;
    const buffer = apply(from, Buffer, [resolved, 'utf8']);
    return enc === 'buffer' ? buffer : apply(stringify, buffer, [enc]);
  }
  for(const [fn,n] of [[openSync,3],[readSync,5],[writeSync,5]])define(fn,'length',{__proto__:null,value:n,configurable:true});
  return {openSync,readSync,writeSync,closeSync,readFileSync,writeFileSync,appendFileSync,statSync,lstatSync,Stats,
    mkdirSync,renameSync,unlinkSync,rmSync,accessSync,existsSync,constants,readdirSync,Dirent,realpathSync};
})
