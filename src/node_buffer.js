/* SPDX-License-Identifier: MIT */
(function(allocate, adopt, maximum, numberBits, bitsNumber, stream) {
  'use strict';
  const U8 = Uint8Array, AB = ArrayBuffer, SAB = SharedArrayBuffer;
  const DV=DataView, toBigInt=BigInt, toNumber=Number;
  const TypeError=globalThis.TypeError, RangeError=globalThis.RangeError;
  const isFinite=Number.isFinite,isInteger=Number.isInteger,isNaN=Number.isNaN;
  const trunc=Math.trunc,min=Math.min,max=Math.max,floor=Math.floor;
  const isArray=Array.isArray,assign=Object.assign;
  const setProto = Object.setPrototypeOf, getProto = Object.getPrototypeOf;
  const apply = Reflect.apply, define = Object.defineProperty;
  const ta = getProto(U8.prototype), get = name => Object.getOwnPropertyDescriptor(ta,name).get;
  const tag=Object.getOwnPropertyDescriptor(ta,Symbol.toStringTag).get,toString=String;
  const isU8=v=>apply(tag,v,[])==='Uint8Array';
  function text(value){if(typeof value==='symbol')throw new TypeError('Cannot convert a Symbol to a string');return toString(value);}
  const getBuffer = get('buffer'), getOffset = get('byteOffset'), getLength = get('length');
  const sub = U8.prototype.subarray, set = U8.prototype.set;
  const abLength = Object.getOwnPropertyDescriptor(AB.prototype,'byteLength').get;
  const sabLength = Object.getOwnPropertyDescriptor(SAB.prototype,'byteLength').get;
  const brands = new WeakSet(), has = WeakSet.prototype.has, add = WeakSet.prototype.add;
  const type = (message, code='ERR_INVALID_ARG_TYPE') => { const e=new TypeError(message);e.code=code;return e; };
  const range = (message,code='ERR_OUT_OF_RANGE') => { const e=new RangeError(message);e.code=code;return e; };
  function limit(n) { if(n>maximum){const e=new RangeError('Buffer limit exceeded');e.code='ERR_QAPLET_LIMIT';throw e;}return n; }
  const len = v => apply(getLength,v,[]), backing = v => apply(getBuffer,v,[]), offset = v => apply(getOffset,v,[]);
  const byteLength = Object.getOwnPropertyDescriptor(ta,'byteLength').get;
  const lower=String.prototype.toLowerCase, codeAt=String.prototype.charCodeAt, fromCode=String.fromCharCode;
  const stringSlice=String.prototype.slice,includes=Array.prototype.includes,toPrimitive=Symbol.toPrimitive;
  const alphabet='ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/';
  function encoding(name,strict=true) {
    if(name===undefined || name==='')return 'utf8';
    if(typeof name!=='string'){if(!strict)return 'utf8';throw type('encoding','ERR_UNKNOWN_ENCODING');}
    switch(apply(lower,name,[])){
      case 'utf8':case 'utf-8':return 'utf8';
      case 'utf16le':case 'utf-16le':case 'ucs2':case 'ucs-2':return 'utf16le';
      case 'ascii':return 'ascii';case 'latin1':case 'binary':return 'latin1';
      case 'hex':return 'hex';case 'base64':return 'base64';case 'base64url':return 'base64url';
      default:if(!strict)return 'utf8';throw type('Unknown encoding','ERR_UNKNOWN_ENCODING');
    }
  }
  const cc=(s,i)=>apply(codeAt,s,[i]);
  function hex(c){return c>=48 && c<=57 ? c-48 : c>=65 && c<=70 ? c-55 : c>=97 && c<=102 ? c-87 : -1;}
  function b64(c){return c>=65&&c<=90 ? c-65 : c>=97&&c<=122 ? c-71 : c>=48&&c<=57 ? c+4 : c===43||c===45 ? 62 : c===47||c===95 ? 63 : -1;}
  /* A counting pass does not allocate intermediate byte arrays. A writing pass
   * emits only complete UTF-8/UTF-16 code units within the caller's capacity. */
  function encode(s,enc,out,at=0,capacity=Infinity) {
    let written=0,read=0;
    const emit=v=>{if(out){if(typeof out==='function')out(written,v);else out[at+written]=v;}written++;};
    if(enc==='hex'){
      for(let i=0;i+1<s.length && written<capacity;i+=2){const a=hex(cc(s,i)),b=hex(cc(s,i+1));if(a<0||b<0)break;emit((a<<4)|b);read=i+2;}
    }else if(enc==='base64'||enc==='base64url'){
      let bits=0,value=0;
      for(let i=0;i<s.length && written<capacity;i++){const c=cc(s,i);if(c===61)break;const n=b64(c);if(n<0)continue;
        value=(value<<6)|n;bits+=6;if(bits>=8){bits-=8;emit((value>>bits)&255);}read=i+1;}
    }else for(let i=0;i<s.length;i++){
      let c=cc(s,i),units=1,n;
      if(enc==='ascii'||enc==='latin1'){if(written===capacity)break;emit(c&255);read=i+1;continue;}
      if(enc==='utf16le'){if(written+2>capacity)break;emit(c&255);emit(c>>8);read=i+1;continue;}
      if(c>=0xd800&&c<=0xdbff){const d=cc(s,i+1);if(d>=0xdc00&&d<=0xdfff){c=0x10000+((c-0xd800)<<10)+d-0xdc00;units=2;}else c=0xfffd;}
      else if(c>=0xdc00&&c<=0xdfff)c=0xfffd;
      n=c<0x80 ? 1 : c<0x800 ? 2 : c<0x10000 ? 3 : 4;if(written+n>capacity)break;
      if(n===1)emit(c);else{if(n===2)emit(0xc0|(c>>6));else if(n===3)emit(0xe0|(c>>12));else{emit(0xf0|(c>>18));emit(0x80|((c>>12)&63));}if(n>=3)emit(0x80|((c>>6)&63));emit(0x80|(c&63));}
      i+=units-1;read=i+1;
    }
    return {written,read};
  }
  function fromText(text,enc){enc=encoding(typeof enc==='string'?enc:undefined);const n=limit(encode(text,enc).written),out=fresh(n);encode(text,enc,out,0,n);return out;}
  function utf8(bytes,start,end,state,final=true,fatal=false){
    let out='';let need=state.need||0,value=state.value||0,seen=state.seen||0,low=state.low||128,high=state.high||191;
    const fail=()=>{if(fatal){const e=new TypeError('Invalid encoded data');e.code='ERR_ENCODING_INVALID_ENCODED_DATA';throw e;}out+='�';};
    const emit=c=>{out+=c<0x10000 ? fromCode(c) : fromCode(0xd800+((c-0x10000)>>10),0xdc00+((c-0x10000)&1023));};
    for(let i=start;i<end;i++){
      const c=bytes[i];
      if(!need){
        if(c<128){emit(c);continue;}
        seen=0;low=128;high=191;
        if(c>=0xc2&&c<=0xdf){need=1;value=c&31;}
        else if(c>=0xe0&&c<=0xef){need=2;value=c&15;if(c===0xe0)low=160;if(c===0xed)high=159;}
        else if(c>=0xf0&&c<=0xf4){need=3;value=c&7;if(c===0xf0)low=144;if(c===0xf4)high=143;}
        else fail();
      }else if(c<low||c>high){need=seen=value=0;low=128;high=191;fail();i--;}
      else{low=128;high=191;value=(value<<6)|(c&63);if(++seen===need){emit(value);need=seen=value=0;}}
    }
    if(final&&need){fail();need=seen=value=0;}
    assign(state,{need,value,seen,low,high});return out;
  }
  function decode(bytes,enc,start=0,end=len(bytes)) {
    if(enc==='utf8')return utf8(bytes,start,end,{__proto__:null});
    let text='';
    if(enc==='hex'){for(let i=start;i<end;i++)text+='0123456789abcdef'[bytes[i]>>4]+'0123456789abcdef'[bytes[i]&15];}
    else if(enc==='base64'||enc==='base64url'){
      const chars=enc==='base64url'?'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_':alphabet,padding=enc==='base64url'?'':'=';
      for(let i=start;i<end;i+=3){const a=bytes[i],b=i+1<end?bytes[i+1]:0,c=i+2<end?bytes[i+2]:0;
        text+=chars[a>>2]+chars[((a&3)<<4)|(b>>4)]+(i+1<end?chars[((b&15)<<2)|(c>>6)]:padding)+(i+2<end?chars[c&63]:padding);}
    }else if(enc==='utf16le'){for(let i=start;i+1<end;i+=2)text+=fromCode(bytes[i]|(bytes[i+1]<<8));}
    else for(let i=start;i<end;i++)text+=fromCode(bytes[i]&(enc==='ascii'?127:255));
    return text;
  }
  function size(n) { if(typeof n!=='number')throw type('size must be a number');if(n<0 || !isFinite(n))throw range('size');return limit(trunc(n)); }
  function brand(v) {setProto(v,Buffer.prototype);apply(add,brands,[v]);return v;}
  function fresh(n) {return brand(new U8(allocate(limit(n))));}
  function abSize(v) {try{return apply(abLength,v,[]);}catch(e){try{return apply(sabLength,v,[]);}catch(e){return -1;}}}
  function Buffer(value, encoding, length) {if(typeof value==='number'){if(typeof encoding==='string')throw type('numeric Buffer argument');return Buffer.alloc(value);}return Buffer.from(value,encoding,length);}
  setProto(Buffer.prototype,U8.prototype);
  define(Buffer.prototype,'constructor',{value:Buffer,writable:true,configurable:true});
  Buffer.alloc=function(n,fill=0,encoding) {const v=fresh(size(n));if(fill!==0&&len(v))v.fill(fill,0,len(v),encoding);return v;};
  Buffer.allocUnsafe=function(n) {return fresh(size(n));};
  Buffer.from=function(value,encoding,length) {
    if(typeof value==='string')return fromText(value,encoding);
    if(abSize(value)>=0){let start=encoding===undefined ? 0 : +encoding;if(isNaN(start))start=0;start=trunc(start);
      const total=abSize(value);
      if(start<0 || start>total)throw range('offset','ERR_BUFFER_OUT_OF_BOUNDS');let n=length===undefined ? total-start : trunc(+length)||0;
      if(n<0 || n>total-start)throw range('length','ERR_BUFFER_OUT_OF_BOUNDS');limit(n);adopt(value);return brand(new U8(value,start,n));}
    if(value===null || typeof value!=='object')throw type('from input');
    if(typeof value.valueOf==='function'){const primitive=value.valueOf();if(primitive!==value)return Buffer.from(primitive,encoding,length);}
    if(value.type==='Buffer' && isArray(value.data))value=value.data;
    const n=value.length;
    if(n===undefined){
      if(abSize(value.buffer)>=0)return fresh(0);
      if(value[toPrimitive])return Buffer.from(value[toPrimitive]('string'),encoding,length);
      throw type('from input');
    }
    // Match the pinned Oracle's default 64KiB pool copy branch without pooling:
    // TypedArray.set checks intrinsic source bounds, ignoring a shadowed length.
    // At/above half that pool (or NaN), its constructor copies the typed source.
    if(typeof n==='number' && !(n<=0) && apply(tag,value,[])!==undefined){
      const result=fresh(limit(n<32768 ? trunc(n) : len(value)));apply(set,result,[value]);return result;
    }
    if(n===Infinity)throw new RangeError('Invalid typed array length');
    if(typeof n!=='number' || !isFinite(n) || n<=0)return fresh(0);
    const result=fresh(limit(trunc(n)));for(let i=0;i<len(result);i++)result[i]=value[i];return result;
  };
  // TypedArray methods request fresh storage by length. ArrayBuffer views
  // share the original backing under the same limits and adoption as from().
  function FastBuffer(value=0,start,length) {
    if(!new.target)throw type('Buffer species requires new');
    if(typeof value==='number')return fresh(size(value));
    if(abSize(value)<0)throw type('Expected an ArrayBuffer or size');
    return from(value,start,length);
  }
  FastBuffer.prototype=Buffer.prototype;
  define(Buffer,Symbol.species,{get(){return FastBuffer;},configurable:true});
  const hasInstance=Function.prototype[Symbol.hasInstance];
  Buffer.isBuffer=v=>apply(hasInstance,Buffer,[v]);
  Buffer.isEncoding=name=>{if(typeof name!=='string'||!name)return false;try{encoding(name);return true;}catch(e){return false;}};
  Buffer.byteLength=function(value,enc){
    if(typeof value==='string'){
      enc=encoding(enc,false);
      if(enc==='hex')return floor(value.length/2);
      if(enc==='base64'||enc==='base64url'){let n=value.length;if(n&&value[n-1]==='=')n--;if(n&&value[n-1]==='=')n--;return floor(n*3/4);}
      return encode(value,enc).written;
    }
    const n=abSize(value);if(n>=0)return n;
    if(apply(isView,AB,[value]))return value.byteLength;
    throw type('byteLength input');
  };
  Buffer.concat=function(list,total) {if(!isArray(list))throw type('list');if(list.length===0)return fresh(0);let sum=0;
    for(const v of list){if(!isU8(v))throw type('list item');sum+=len(v);}
    const out=fresh(total===undefined ? limit(sum) : size(total));let cursor=0;
    for(const v of list){if(cursor===len(out))break;const count=min(len(v),len(out)-cursor);if(!count)continue;apply(set,out,[new U8(backing(v),offset(v),count),cursor]);cursor+=count;}return out;};
  Buffer.prototype.subarray=function(start,end) {const n=len(this),from=normalize(start,n),to=normalize(end===undefined ? n : end,n);return Buffer.from(backing(this),offset(this)+from,max(0,to-from));};
  function normalize(i,n) {i=trunc(+i)||0;return i<0 ? max(n+i,0) : min(i,n);}
  Buffer.prototype.slice=Buffer.prototype.subarray;
  function uint(value,name,max){if(typeof value!=='number')throw type(name);if(!isInteger(value)||value<0||value>max)throw range(name);return value;}
  Buffer.prototype.toString=function(enc,start=0,end=len(this)) {
    const n=len(this);start=min(max(trunc(+start)||0,0),n);end=min(max(trunc(+end)||0,0),n);
    if(end<=start)return '';return decode(this,encoding(enc),start,end);
  };
  Buffer.prototype.write=function(text,start=0,length,enc) {
    if(typeof text!=='string')throw type('string');
    if(typeof start==='string'&&length===undefined){enc=start;start=0;length=len(this);}
    else{uint(start,'offset',len(this));if(typeof length==='string'){enc=length;length=len(this)-start;}else if(length===undefined)length=len(this)-start;else uint(length,'length',len(this));}
    return encode(text,encoding(enc),this,start,min(length,len(this)-start)).written;
  };
  Buffer.prototype.fill=function(value,start,end,enc) {
    let normalized;
    if(typeof value==='string'){
      if(start===undefined||typeof start==='string'){enc=start;start=0;end=len(this);}
      else if(typeof end==='string'){enc=end;end=len(this);}
      // Node normalizes encoding before validating bounds. Non-string labels
      // can normalize through their length and string conversion as well.
      if(enc==null)normalized='utf8';
      else if(typeof enc==='string')normalized=encoding(enc);
      else{
        const n=enc.length;let label;
        if(n===3||n===4||n===5||n===6||n===7||n===8||n===9){
          const folded=apply(lower,enc,[]);
          if(n===3&&folded==='hex')label='hex';
          else if(n===4&&(folded==='utf8'||folded==='ucs2'))label=folded;
          else if(n===5&&(folded==='utf-8'||folded==='ascii'||folded==='ucs-2'))label=folded;
          else if(n===6&&(folded==='base64'||folded==='latin1'||folded==='binary'))label=folded;
          else if(n===7&&folded==='utf16le')label=folded;
          else if(n===8&&folded==='utf-16le')label=folded;
          else if(n===9&&folded==='base64url')label=folded;
        }
        if(label===undefined)throw type('encoding');normalized=encoding(label);
      }
      if(!value.length)value=0;
      else if(value.length===1){
        const code=cc(value,0);
        if(normalized==='latin1'||((normalized==='utf8'||normalized==='ascii')&&code<128))value=code;
      }
    }
    if(start===undefined){start=0;end=len(this);}
    else{
      uint(start,'offset',9007199254740991);
      if(end===undefined)end=len(this);else uint(end,'end',len(this));
      if(end<=start)return this;
    }
    let pattern,encoded,patternLength=0;
    // Native Node parses only primitive string encodings here. Normalization
    // above validates objects and selects shortcuts without replacing them.
    if(typeof value==='string'){encoded=typeof enc==='string'?normalized:'utf8';patternLength=encode(value,encoded).written;if(!patternLength)throw type('Invalid fill value','ERR_INVALID_ARG_VALUE');}
    else if(apply(isView,AB,[value]))pattern=bytes(value);
    else value=(+value)&255;
    if(end<=start)return this;
    if(pattern || encoded){
      const n=min(pattern ? len(pattern) : patternLength,end-start);if(!n)throw type('Invalid fill value','ERR_INVALID_ARG_VALUE');
      /* The first complete target prefix is the stable pattern. TypedArray.set
       * supplies memmove semantics for an overlapping input, without another
       * backing allocation or a quota bypass through untracked scratch bytes. */
      if(pattern)apply(set,this,[new U8(backing(pattern),offset(pattern),n),start]);
      else encode(value,encoded,(i,byte)=>{if(i<n)this[start+i]=byte;});
      let written=n;
      while(written<end-start){const count=min(written,end-start-written);apply(set,this,[new U8(backing(this),offset(this)+start,count),start+written]);written+=count;}
    }else for(let i=start;i<end;i++)this[i]=value;
    return this;
  };
  function copyIndex(value,fallback){
    if(value===undefined)return fallback;if(isInteger(value))return value;
    value=+value;return value>=-9007199254740991&&value<=9007199254740991?floor(value):0;
  }
  function viewBytes(value){try{return apply(byteLength,value,[]);}catch(error){return apply(viewLength,value,[]);}}
  Buffer.prototype.copy=function(target,targetStart,sourceStart,sourceEnd) {
    if(!apply(isView,AB,[this]))throw type('source');if(!apply(isView,AB,[target]))throw type('target');
    targetStart=copyIndex(targetStart,0);if(targetStart<0)throw range('targetStart');
    sourceStart=copyIndex(sourceStart,0);if(sourceStart<0||sourceStart>viewBytes(this))throw range('sourceStart');
    sourceEnd=copyIndex(sourceEnd,viewBytes(this));if(sourceEnd<0)throw range('sourceEnd');
    const n=max(0,min(sourceEnd-sourceStart,viewBytes(this)-sourceStart,viewBytes(target)-targetStart));
    if(n){const source=bytes(this),destination=bytes(target);apply(set,destination,[new U8(backing(source),offset(source)+sourceStart,n),targetStart]);}return n;
  };
  function compare(a,b){const n=min(len(a),len(b));for(let i=0;i<n;i++)if(a[i]!==b[i])return a[i]<b[i]?-1:1;return len(a)===len(b)?0:len(a)<len(b)?-1:1;}
  Buffer.prototype.equals=function(other){if(!isU8(other))throw type('otherBuffer');return compare(this,other)===0;};
  Buffer.prototype.compare=function(other,targetStart=0,targetEnd,sourceStart=0,sourceEnd=len(this)) {
    if(!isU8(other))throw type('target');if(targetEnd===undefined)targetEnd=len(other);uint(targetStart,'targetStart',4294967296);uint(targetEnd,'targetEnd',len(other));uint(sourceStart,'sourceStart',4294967296);uint(sourceEnd,'sourceEnd',len(this));
    return compare(new U8(backing(this),offset(this)+min(sourceStart,len(this)),max(0,sourceEnd-sourceStart)),new U8(backing(other),offset(other)+min(targetStart,len(other)),max(0,targetEnd-targetStart)));
  };
  // Numeric methods deliberately use indexed receivers, as does the fixed
  // Oracle: borrowing onto Uint8Array does not adopt or copy its storage.
  function numberOffset(value){if(typeof value!=='number')throw type('offset');}
  function boundsError(value,length,name){
    if(floor(value)!==value){if(typeof value!=='number')throw type(name||'offset');throw range(name||'offset');}
    if(length<0)throw range('Buffer bounds','ERR_BUFFER_OUT_OF_BOUNDS');
    throw range(name||'offset');
  }
  function numericBounds(buf,start,count){
    numberOffset(start);
    if(buf[start]===undefined||buf[start+count-1]===undefined)boundsError(start,buf.length-count);
  }
  function numericLength(count){if(count!==1&&count!==2&&count!==3&&count!==4&&count!==5&&count!==6)boundsError(count,6,'byteLength');}
  function readInteger(buf,start,count,little,signed){
    numberOffset(start);
    const first=buf[start],last=count===1?first:buf[start+count-1];
    if(first===undefined||last===undefined)boundsError(start,buf.length-count);
    if(count===1)return signed?first|(first&128)*0x1fffffe:first;
    let value;
    if(signed&&count>4){
      const high=count===5?(little?last:first):little?buf[start+4]+last*256:buf[start+1]+first*256;
      value=(high|(high&(count===5?128:32768))*(count===5?0x1fffffe:0x1fffe))*2**32;
      if(little)return value+first+buf[start+1]*256+buf[start+2]*65536+buf[start+3]*16777216;
      return value+buf[start+count-4]*16777216+buf[start+count-3]*65536+buf[start+count-2]*256+last;
    }
    value=little?first:(signed&&count===4?first<<24:first*2**(8*(count-1)));
    for(let i=1;i<count-1;i++)value+=buf[start+i]*2**(8*(little?i:count-1-i));
    value+=little?(signed&&count===4?last<<24:last*2**(8*(count-1))):last;
    return signed&&count<4?value|(value&2**(8*count-1))*(count===2?0x1fffe:0x1fe):value;
  }
  function writeInteger(buf,value,start,count,little,signed){
    value=+value;
    // UInt8/Int8 validate offset before the value range. Wider methods do
    // their value check first. NaN is accepted and typed storage writes zero.
    if(count===1)numberOffset(start);
    const low=signed?-(2**(8*count-1)):0,high=2**(8*count-(signed?1:0))-1;
    if(value>high||value<low)throw range('value');
    if(count===1){if(buf[start]===undefined)boundsError(start,buf.length-1);buf[start]=value;return start+1;}
    numericBounds(buf,start,count);
    if(little){
      let part=value;
      for(let i=0;i<min(count,4);i++){buf[start+i]=part;part=part>>>8;}
      if(count>4){const high=floor(value*2**-32);buf[start+4]=high;if(count===6)buf[start+5]=high>>>8;}
    }else if(count===2){buf[start]=value>>>8;buf[start+1]=value;}
    else{
      if(count>4){const high=floor(value*2**-32);if(count===6){buf[start]=high>>>8;buf[start+1]=high;}else buf[start]=high;}
      let part=value;
      for(let i=0;i<min(count,4);i++){buf[start+count-1-i]=part;part=part>>>8;}
    }
    return start+count;
  }
  for(const signed of [false,true]){
    const label=signed?'Int':'UInt';
    for(const count of [1,2,4])for(const little of count===1?[true]:[true,false]){
      const suffix=count===1?'8':count*8+(little?'LE':'BE');
      Buffer.prototype['read'+label+suffix]=function(start){return readInteger(this,start===undefined?0:start,count,little,signed);};
      Buffer.prototype['write'+label+suffix]=function(value,start=0){return writeInteger(this,value,start,count,little,signed);};
    }
    for(const little of [true,false]){
      Buffer.prototype['read'+label+(little?'LE':'BE')]=function(start,count){
        if(start===undefined)throw type('offset');numericLength(count);return readInteger(this,start,count,little,signed);
      };
      Buffer.prototype['write'+label+(little?'LE':'BE')]=function(value,start,count){numericLength(count);return writeInteger(this,value,start,count,little,signed);};
    }
  }
  function readBig(buf,start,little,signed){
    numberOffset(start);const first=buf[start],last=buf[start+7];
    if(first===undefined||last===undefined)boundsError(start,buf.length-8);
    let low,high;
    if(little){
      if(signed){high=buf[start+4]+buf[start+5]*256+buf[start+6]*65536+(last<<24);low=first+buf[start+1]*256+buf[start+2]*65536+buf[start+3]*16777216;}
      else{low=first+buf[start+1]*256+buf[start+2]*65536+buf[start+3]*16777216;high=buf[start+4]+buf[start+5]*256+buf[start+6]*65536+last*16777216;}
    }else{high=(signed?first<<24:first*16777216)+buf[start+1]*65536+buf[start+2]*256+buf[start+3];low=buf[start+4]*16777216+buf[start+5]*65536+buf[start+6]*256+last;}
    return (toBigInt(high)<<32n)+toBigInt(low);
  }
  function writeBig(buf,value,start,little,signed){
    const low=signed?-0x8000000000000000n:0n,high=signed?0x7fffffffffffffffn:0xffffffffffffffffn;
    if(value>high||value<low)throw range('value');numericBounds(buf,start,8);
    // Keep the Oracle's native BigInt operators and conversion order. Invalid
    // mixed numeric values throw TypeError without an invented Node error code.
    let part=toNumber(value&0xffffffffn);
    for(let i=0;i<4;i++){buf[start+(little?i:7-i)]=part;part=part>>8;}
    part=toNumber((value>>32n)&0xffffffffn);
    for(let i=0;i<4;i++){buf[start+(little?4+i:3-i)]=part;part=part>>8;}
    return start+8;
  }
  for(const signed of [false,true])for(const little of [true,false]){
    const suffix=(signed?'BigInt':'BigUInt')+'64'+(little?'LE':'BE');
    Buffer.prototype['read'+suffix]=function(start=0){return readBig(this,start,little,signed);};
    Buffer.prototype['write'+suffix]=function(value,start=0){return writeBig(this,value,start,little,signed);};
  }
  const floatReads={4:DV.prototype.getFloat32,8:DV.prototype.getFloat64};
  const floatWrites={4:DV.prototype.setFloat32,8:DV.prototype.setFloat64};
  function numericView(buf){return new DV(backing(buf),offset(buf),apply(byteLength,buf,[]));}
  function readFloat(buf,start,count,little){
    numberOffset(start);const first=buf[start],last=buf[start+count-1];
    if(first===undefined||last===undefined)boundsError(start,buf.length-count);
    if(isU8(buf))return apply(floatReads[count],numericView(buf),[start,little]);
    // Node also permits indexed objects and other typed arrays. Convert their
    // elements to bytes, in Oracle access order, without a temporary backing.
    let low=0,high=0;
    for(let i=0;i<count;i++){
      const byte=(i===0?first:i===count-1?last:buf[start+i])&255,shift=little?i:count-1-i;
      if(shift<4)low+=byte*2**(shift*8);else high+=byte*2**((shift-4)*8);
    }
    return bitsNumber(low,high,count);
  }
  function writeFloat(buf,value,start,count,little){
    value=+value;numericBounds(buf,start,count);
    // The selected x86 NaN-boxing representation canonicalizes Number NaN
    // negatively. Emit Node's ordinary positive quiet NaN representation.
    if(isNaN(value))for(let i=0;i<count;i++){
      const shift=little?i:count-1-i,word=count===4?0x7fc00000:shift<4?0:0x7ff80000;
      buf[start+i]=(word>>>((shift%4)*8))&255;
    }
    else if(isU8(buf))apply(floatWrites[count],numericView(buf),[start,value,little]);
    else{
      const low=numberBits(value,count,0),high=count===8?numberBits(value,count,1):0;
      for(let i=0;i<count;i++){const shift=little?i:count-1-i;buf[start+i]=((shift<4?low:high)>>>((shift%4)*8))&255;}
    }
    return start+count;
  }
  for(const count of [4,8])for(const little of [true,false]){
    const suffix=(count===4?'Float':'Double')+(little?'LE':'BE');
    Buffer.prototype['read'+suffix]=function(start=0){return readFloat(this,start,count,little);};
    Buffer.prototype['write'+suffix]=function(value,start=0){return writeFloat(this,value,start,count,little);};
  }
  // The Oracle exposes these spellings as the same function objects.
  for(const operation of ['read','write']){
    for(const suffix of ['8','16LE','16BE','32LE','32BE','LE','BE'])Buffer.prototype[operation+'Uint'+suffix]=Buffer.prototype[operation+'UInt'+suffix];
    for(const suffix of ['64LE','64BE'])Buffer.prototype[operation+'BigUint'+suffix]=Buffer.prototype[operation+'BigUInt'+suffix];
  }
  const codecStates=new WeakMap(), wmGet=WeakMap.prototype.get, wmSet=WeakMap.prototype.set;
  const viewLength=Object.getOwnPropertyDescriptor(DataView.prototype,'byteLength').get;
  const viewOffset=Object.getOwnPropertyDescriptor(DataView.prototype,'byteOffset').get;
  const viewBuffer=Object.getOwnPropertyDescriptor(DataView.prototype,'buffer').get;
  const isView=AB.isView;
  function bytes(value){
    const n=abSize(value);if(n>=0)return new U8(value);
    if(apply(isView,AB,[value])){
      try{return new U8(backing(value),offset(value),apply(byteLength,value,[]));}
      catch(e){return new U8(apply(viewBuffer,value,[]),apply(viewOffset,value,[]),apply(viewLength,value,[]));}
    }
    throw type('input must be an ArrayBuffer or view');
  }
  const encoders=new WeakSet();
  function encoder(self){if(!apply(has,encoders,[self]))throw type('Invalid TextEncoder receiver','ERR_INVALID_THIS');}
  class TextEncoder {
    constructor(){apply(add,encoders,[this]);}
    get encoding(){encoder(this);return 'utf-8';}
    encode(input=''){encoder(this);const value=text(input),n=encode(value,'utf8').written,out=new U8(allocate(n,false));encode(value,'utf8',out,0,n);return out;}
    encodeInto(input,destination){
      encoder(this);if(typeof input!=='string')throw type('source');if(!isU8(destination))throw type('destination');
      return encode(input,'utf8',destination,0,len(destination));
    }
  }
  function decoderState(self){const s=apply(wmGet,codecStates,[self]);if(!s)throw type('Invalid TextDecoder receiver','ERR_INVALID_THIS');return s;}
  function decoderLabel(label){
    label=text(label);let start=0,end=label.length;
    const space=c=>c===9||c===10||c===12||c===13||c===32;
    while(start<end&&space(cc(label,start)))start++;
    while(end>start&&space(cc(label,end-1)))end--;
    label=apply(lower,apply(stringSlice,label,[start,end]),[]);
    if(apply(includes,['utf8','utf-8','unicode-1-1-utf-8','unicode11utf8','unicode20utf8','x-unicode20utf8'],[label]))return 'utf-8';
    if(apply(includes,['utf-16le','utf-16','unicode','unicodefeff','ucs-2','csunicode','iso-10646-ucs-2'],[label]))return 'utf-16le';
    const e=new RangeError('Unsupported encoding');e.code='ERR_ENCODING_NOT_SUPPORTED';throw e;
  }
  function utf16(input,state,final,fatal){
    let text='';
    const fail=()=>{if(fatal){const e=new TypeError('Invalid encoded data');e.code='ERR_ENCODING_INVALID_ENCODED_DATA';throw e;}text+='�';};
    const unit=c=>{
      if(state.high!==undefined){const h=state.high;state.high=undefined;if(c>=0xdc00&&c<=0xdfff){text+=fromCode(h,c);return;}fail();}
      if(c>=0xd800&&c<=0xdbff)state.high=c;else if(c>=0xdc00&&c<=0xdfff)fail();else text+=fromCode(c);
    };
    for(let i=0;i<len(input);i++){if(state.byte===undefined)state.byte=input[i];else{unit(state.byte|(input[i]<<8));state.byte=undefined;}}
    if(final){if(state.high!==undefined || state.byte!==undefined)fail();state.high=state.byte=undefined;}
    return text;
  }
  class TextDecoder {
    constructor(label='utf-8',options={__proto__:null}){
      if(options===null)options={__proto__:null};if(typeof options!=='object')throw type('options');
      const encoding=decoderLabel(label),fatal=!!options.fatal,ignoreBOM=!!options.ignoreBOM;
      /* The fixed Oracle reads these public getters again, in this order.
       * Its UTF-8 decoder uses the second values; queried flags and UTF-16LE
       * decoding retain the first values. Preserve throws and volatile inputs. */
      const decoderIgnoreBOM=!!options.ignoreBOM,decoderFatal=!!options.fatal;
      apply(wmSet,codecStates,[this,{encoding,fatal,ignoreBOM,decoderFatal:encoding==='utf-8'?decoderFatal:fatal,decoderIgnoreBOM:encoding==='utf-8'?decoderIgnoreBOM:ignoreBOM,pending:{__proto__:null},bom:false}]);
    }
    get encoding(){return decoderState(this).encoding;}
    get fatal(){return decoderState(this).fatal;}
    get ignoreBOM(){return decoderState(this).ignoreBOM;}
    decode(input=undefined,options={__proto__:null}){
      const state=decoderState(this);if(options===null)options={__proto__:null};if(typeof options!=='object'&&typeof options!=='function')throw type('options');
      const stream=!!options.stream,data=input===undefined?new U8(0):bytes(input);
      try{
        let text=state.encoding==='utf-8'?utf8(data,0,len(data),state.pending,!stream,state.decoderFatal):utf16(data,state.pending,!stream,state.decoderFatal);
        if(!state.bom && text.length){state.bom=true;if(!state.decoderIgnoreBOM&&cc(text,0)===0xfeff)text=apply(stringSlice,text,[1]);}
        return text;
      }catch(error){state.pending={__proto__:null};state.bom=false;throw error;}
      finally{if(!stream){state.pending={__proto__:null};state.bom=false;}}
    }
  }
  globalThis.Buffer=Buffer;
  globalThis.TextEncoder=TextEncoder;globalThis.TextDecoder=TextDecoder;
  /* Stream admission needs the exact encoded length, including truncated hex
   * and ignored base64 characters, without allocating a destination first. */
  const from = Buffer.from;
  stream.isEncoding = Buffer.isEncoding;
  stream.measureText = (value, enc) => encode(value, encoding(enc)).written;
  stream.decodeUtf8Chunk = (value, pending) => {
    const input = bytes(value);
    const next = assign({__proto__: null}, pending);
    return {text: utf8(input, 0, len(input), next, false), pending: next};
  };
  stream.fromText = fromText;
  stream.checkInputSize = limit;
  const viewInfo = value => apply(tag,value,[])===undefined ?
    [apply(viewBuffer,value,[]),apply(viewOffset,value,[]),apply(viewLength,value,[])] :
    [backing(value),offset(value),apply(byteLength,value,[])];
  stream.viewBytes = value => apply(tag,value,[])===undefined ?
    apply(viewLength,value,[]) : apply(byteLength,value,[]);
  stream.asBuffer = value => apply(has,brands,[value]) ? value : apply(from,Buffer,viewInfo(value));
  stream.encoding = encoding;
  stream.slice = Buffer.prototype.subarray;
  stream.concat = Buffer.concat;
  stream.decodeChunk = function(enc, pending, chunk, final) {
    const size = chunk ? len(chunk) : 0;
    let start = 0, text = '';
    if (pending.length) {
      const prefix = [...pending];
      const width = enc === 'utf8' ? utf8Width(prefix[0]) :
        enc === 'utf16le' ? (prefix.length === 1 ? 2 : 4) : 3;
      while (prefix.length < width && start < size) {
        if (enc === 'utf8' && (chunk[start] & 0xc0) !== 0x80) break;
        prefix[prefix.length] = chunk[start++];
      }
      if (prefix.length < width && start === size && !final) return {text, pending: prefix};
      text = decode(prefix, enc, 0, prefix.length);
    }
    let end = size;
    if (!final && end > start) {
      if (enc === 'utf8') {
        let lead = end - 1;
        while (lead > start && end - lead < 4 && (chunk[lead] & 0xc0) === 0x80) lead--;
        if (utf8Width(chunk[lead]) > end - lead) end = lead;
      } else if (enc === 'utf16le') {
        if ((end - start) % 2) end--;
        else if (chunk[end - 1] >= 0xd8 && chunk[end - 1] <= 0xdb) end -= 2;
      } else if (enc === 'base64' || enc === 'base64url') end -= (end - start) % 3;
    }
    const next = [];
    for (let i = end; i < size; i++) next[next.length] = chunk[i];
    if (start < end) text += decode(chunk, enc, start, end);
    return {text, pending: next};
  };

  function utf8Width(byte) {
    if ((byte & 0xe0) === 0xc0) return 2;
    if ((byte & 0xf0) === 0xe0) return 3;
    if ((byte & 0xf8) === 0xf0) return 4;
    return 1;
  }
  return {Buffer};
})
