(function(path, bounded, isWindows, setModuleService, useModuleScratch) {
  'use strict';
  const apply=Reflect.apply,nativeDefine=Object.defineProperty,nativeDescriptors=Object.getOwnPropertyDescriptors,create=Object.create,getProto=Object.getPrototypeOf,setProto=Object.setPrototypeOf,ownKeys=Reflect.ownKeys;
  function define(object,key,desc){return nativeDefine(object,key,setProto(desc,null));}
  function descriptors(object){const result=setProto(nativeDescriptors(object),null),keys=ownKeys(result);for(let i=0;i<keys.length;i++)setProto(result[keys[i]],null);return result;}
  const IntrinsicTypeError=TypeError,IntrinsicURIError=URIError,toString=String;
  const iteratorSymbol=Symbol.iterator,tagSymbol=Symbol.toStringTag;
  const arrayIsArray=Array.isArray;
  const arrayMethods=setProto(descriptors(Array.prototype),null),stringMethods=setProto(descriptors(String.prototype),null),numberMethods=setProto(descriptors(Number.prototype),null),functionMethods=setProto(descriptors(Function.prototype),null);
  const regexpProto=RegExp.prototype,regexpDescriptors=descriptors(regexpProto);
  const setProtoObject=Set.prototype,mapProtoObject=Map.prototype;
  const setMethods=descriptors(setProtoObject),mapMethods=descriptors(mapProtoObject);
  const typedProto=getProto(Uint8Array.prototype),typedMethods=descriptors(typedProto),u8Proto=Uint8Array.prototype;
  const arrayProto=Array.prototype;
  const encoderProto=TextEncoder.prototype,decoderProto=TextDecoder.prototype,encoderMethods=setProto(descriptors(encoderProto),null),decoderMethods=setProto(descriptors(decoderProto),null);
  const typedTag=typedMethods[tagSymbol].get;
  const construct=Reflect.construct,NativeSet=Set,NativeMap=Map;
  function typed(value) {try{return apply(typedTag,value,[])!==undefined;}catch{return false;}}
  function _qObject(value){return setProto(value,null);}
  function _qArray(value){
    setProto(value,null);
    define(value,iteratorSymbol,{value:()=>indexIterator(value),configurable:true});return value;
  }
  function _qView(value){return setProto(value,null);}
  function _qRegex(value){
    setProto(value,null);
    const keys=ownKeys(regexpDescriptors);for(let i=0;i<keys.length;i++){const key=keys[i];if(key!=='constructor')define(value,key,regexpDescriptors[key]);}
    return value;
  }
  function indexIterator(value,kind='value') {
    let i=0;const result=create(null);
    result.next=()=>i<_qGet(value,'length') ? {value:kind==='key'?i++:kind==='entry'?_qArray([i,_qGet(value,i++)]):_qGet(value,i++),done:false} : {value:undefined,done:true};
    result[iteratorSymbol]=()=>result;return result;
  }
  const stringIterator=String.prototype[iteratorSymbol];
  const stringNext=getProto(apply(stringIterator,'',[])).next;
  const setIterator=Set.prototype[iteratorSymbol],setNext=getProto(apply(setIterator,new Set(),[])).next;
  const mapIterator=Map.prototype[iteratorSymbol],mapNext=getProto(apply(mapIterator,new Map(),[])).next;
  function nativeIterable(value,method,next) {
    const result=create(null);result[iteratorSymbol]=()=>{
      const iterator=apply(method,value,[]),wrapper=create(null);
      wrapper.next=()=>apply(next,iterator,[]);wrapper[iteratorSymbol]=()=>wrapper;return wrapper;
    };return result;
  }
  function _qIterable(value){
    if(arrayIsArray(value) || typed(value))return { [iteratorSymbol]:()=>indexIterator(value) };
    if(typeof value==='string')return nativeIterable(value,stringIterator,stringNext);
    if(getProto(value)===setProtoObject)return nativeIterable(value,setIterator,setNext);
    if(getProto(value)===mapProtoObject)return nativeIterable(value,mapIterator,mapNext);
    return value;
  }
  function descriptor(value,key){
    if(typeof value==='string')return stringMethods[key];
    if(typeof value==='number')return numberMethods[key];
    if(typeof value==='function' && key in functionMethods)return functionMethods[key];
    if(arrayIsArray(value))return arrayMethods[key];
    const proto=getProto(value);
    if(proto===encoderProto)return encoderMethods[key];
    if(proto===decoderProto)return decoderMethods[key];
    if(proto===setProtoObject)return setMethods[key];
    if(proto===mapProtoObject)return mapMethods[key];
    if(typed(value))return typedMethods[key];
    return null;
  }
  function _qGet(value,key,optional=false){
    if(optional && value==null)return undefined;
    if(typeof value==='string' && key==='length')return value.length;
    if(arrayIsArray(value) && key==='length')return value.length;
    if(typeof value==='string' && (typeof key==='number' || typeof key==='string' && ''+(key>>>0)===key))return key>=0 && key<value.length ? value[key] : undefined;
    const d=descriptor(value,key);
    return d ? d.get ? apply(d.get,value,[]) : d.value : value[key];
  }
  function sanitize(value){
    if(value && typeof value==='object'){
      if(arrayIsArray(value))return _qArray(value);
      if(typed(value))return _qView(value);
    }
    return value;
  }
  function _qMember(value,key,optional=false){
    if(optional && value==null)return undefined;
    if((arrayIsArray(value)||typed(value)) && (key==='entries'||key==='keys'||key==='values'))return ()=>indexIterator(value,key==='entries'?'entry':key==='keys'?'key':'value');
    if(typeof value==='string' && key==='split')return (separator,limit=undefined)=>{
      if(separator===undefined)return _qArray([value]);
      if(typeof separator!=='string')throw new IntrinsicTypeError('Unclassified private split separator');
      const cap=limit===undefined?0xffffffff:limit>>>0,out=_qArray([]);if(!cap)return out;
      if(separator===''){for(let i=0;i<value.length&&out.length<cap;i++)apply(arrayMethods.push.value,out,[value[i]]);return out;}
      let at=0,index;
      while((index=apply(stringMethods.indexOf.value,value,[separator,at]))!==-1){apply(arrayMethods.push.value,out,[apply(stringMethods.slice.value,value,[at,index])]);if(out.length===cap)return out;at=index+separator.length;}
      apply(arrayMethods.push.value,out,[apply(stringMethods.slice.value,value,[at])]);return out;
    };
    const fn=_qGet(value,key);
    return (...args)=>{
      const result=sanitize(apply(fn,value,args));
      if((getProto(value)===setProtoObject||getProto(value)===mapProtoObject) && (key===iteratorSymbol||key==='entries'||key==='keys'||key==='values')){
        const wrapper=create(null),next=getProto(value)===setProtoObject?setNext:mapNext;
        wrapper.next=()=>{const step=apply(next,result,[]);return {value:sanitize(step.value),done:step.done};};wrapper[iteratorSymbol]=()=>wrapper;return wrapper;
      }
      return result;
    };
  }
  // Static properties are snapshotted while the Context is still private.
  // The original target supplies native call/construct semantics, including
  // typed allocation accounting; the proxy never rereads a mutable static.
  function snapshot(target){
    const copy=setProto(descriptors(target),null);
    if(target===Array)copy.from={value:safeArrayFrom};
    return new Proxy(target,{get:(_,key)=>copy[key]?.value,construct:(_,args)=>{
      if(target===NativeSet||target===NativeMap){
        const value=construct(target,[]);if(args[0]!=null)for(const item of _qIterable(args[0]))apply(target===NativeSet?setMethods.add.value:mapMethods.set.value,value,target===NativeSet?[item]:[item[0],item[1]]);return value;
      }
      return construct(target,args);
    }});
  }
  // Array.from's specified iterator lookup must use our private iterable in the
  // core; application iterables are consumed separately by the public facade.
  const nativeArrayFrom=Array.from,NativeArray=Array;
  const safeArrayFrom=(value,map,thisArg)=>_qArray(apply(nativeArrayFrom,NativeArray,[_qIterable(value),map,thisArg]));
  const fromCodePoint=String.fromCodePoint;
  const replaceRegExp=regexpDescriptors[Symbol.replace].value,encodeComponent=encodeURIComponent;
  // WHATWG path percent-encode set. These characters are all escaped by
  // encodeURIComponent, and the facade has already replaced lone surrogates.
  const pathEscape=_qRegex(/[\u0000-\u0020"#<>?^`{}\u007f-\u{10ffff}]+/gu);
  const codePointChunkSize=1024;
  function codePointText(input,start,end) {
    return apply(fromCodePoint,undefined,apply(arrayMethods.slice.value,input,[start,end]));
  }
  function _qPathRun(input,start,special,stateOverride) {
    let end=start;
    const limit=end+codePointChunkSize<input.length ? end+codePointChunkSize : input.length;
    while(end<limit) {
      const c=input[end];
      if(c===47 || (special && c===92) || (!stateOverride && (c===63 || c===35)))break;
      end++;
    }
    const text=codePointText(input,start,end);
    return {__proto__:null,text:apply(replaceRegExp,pathEscape,[text,encodeComponent]),end};
  }
  function _qQueryRun(input,start,hasFragment) {
    const hash=hasFragment ? apply(arrayMethods.indexOf.value,input,[35,start]) : -1;
    const end=hash===-1 ? input.length : hash;
    let text='';
    // Cap the argument count while converting dense private code point runs.
    for(let at=start;at<end;at+=codePointChunkSize) {
      text+=codePointText(input,at,at+codePointChunkSize<end ? at+codePointChunkSize : end);
    }
    return {__proto__:null,text,end};
  }
  const globals=create(null);
  for(const name of ['Object','Array','String','Number','Boolean','Math','Reflect','RegExp','Set','Map','WeakMap','WeakSet','Symbol','Uint8Array','ArrayBuffer','SharedArrayBuffer','DataView','TypeError','RangeError','Error','TextEncoder','TextDecoder','Promise','parseInt','isNaN'])globals[name]=snapshot(globalThis[name]);

const factories=create(null);
factories["whatwg-url/lib/URL-impl.js"]=function(require,module,exports){
const {Object,Array,String,Number,Boolean,Math,Reflect,RegExp,Set,Map,WeakMap,WeakSet,Symbol,Uint8Array,ArrayBuffer,SharedArrayBuffer,DataView,TypeError,RangeError,Error,TextEncoder,TextDecoder,Promise,parseInt,isNaN}=globals;
"use strict";
const usm = require("./url-state-machine");
const urlencoded = require("./urlencoded");
const URLSearchParams = require("./URLSearchParams");
const URL = require("./URL");

exports.implementation = class URLImpl {
  // Unlike the spec, we duplicate some code between the constructor and canParse, because we want to give useful error
  // messages in the constructor that distinguish between the different causes of failure.
  constructor(globalObject, [url, base]) {
    let parsedBase = null;
    if (base !== undefined) {
      parsedBase = _qMember(usm,"basicURLParse",false)(base);
      if (parsedBase === null) {
        throw _qInvalidURL(url, base);
      }
    }

    const parsedURL = _qMember(usm,"basicURLParse",false)(url,_qObject({ baseURL: parsedBase }));
    if (parsedURL === null) {
      throw _qInvalidURL(url, base);
    }

    const query = _qGet(parsedURL,"query",false) !== null ? _qGet(parsedURL,"query",false) : "";

    this._url = parsedURL;

    // We cannot invoke the "new URLSearchParams object" algorithm without going through the constructor, which strips
    // question mark by default. Therefore the doNotStripQMark hack is used.
    this._query = _qMember(URLSearchParams,"createImpl",false)(globalObject,_qArray([query]),_qObject({ doNotStripQMark: true }));
    _qGet(this,"_query",false)._url = this;
  }

  static parse(globalObject, input, base) {
    try {
      return _qMember(URL,"createImpl",false)(globalObject,_qArray([input, base]));
    } catch {
      return null;
    }
  }

  static canParse(url, base) {
    let parsedBase = null;
    if (base !== undefined) {
      parsedBase = _qMember(usm,"basicURLParse",false)(base);
      if (parsedBase === null) {
        return false;
      }
    }

    const parsedURL = _qMember(usm,"basicURLParse",false)(url,_qObject({ baseURL: parsedBase }));
    if (parsedURL === null) {
      return false;
    }

    return true;
  }

  get href() {
    return _qMember(usm,"serializeURL",false)(_qGet(this,"_url",false));
  }

  set href(v) {
    const parsedURL = _qMember(usm,"basicURLParse",false)(v);
    if (parsedURL === null) {
      throw _qInvalidURL(v);
    }

    this._url = parsedURL;

    _qMember(_qGet(_qGet(this,"_query",false),"_list",false),"splice",false)(0);
    const { query } = parsedURL;
    if (query !== null) {
      _qGet(this,"_query",false)._list = _qMember(urlencoded,"parseUrlencodedString",false)(query);
    }
  }

  get origin() {
    return _qMember(usm,"serializeURLOrigin",false)(_qGet(this,"_url",false));
  }

  get protocol() {
    return `${_qGet(_qGet(this,"_url",false),"scheme",false)}:`;
  }

  set protocol(v) {
    _qMember(usm,"basicURLParse",false)(`${v}:`,_qObject({ url: _qGet(this,"_url",false), stateOverride: "scheme start" }));
  }

  get username() {
    return _qGet(_qGet(this,"_url",false),"username",false);
  }

  set username(v) {
    if (_qMember(usm,"cannotHaveAUsernamePasswordPort",false)(_qGet(this,"_url",false))) {
      return;
    }

    _qMember(usm,"setTheUsername",false)(_qGet(this,"_url",false),v);
  }

  get password() {
    return _qGet(_qGet(this,"_url",false),"password",false);
  }

  set password(v) {
    if (_qMember(usm,"cannotHaveAUsernamePasswordPort",false)(_qGet(this,"_url",false))) {
      return;
    }

    _qMember(usm,"setThePassword",false)(_qGet(this,"_url",false),v);
  }

  get host() {
    const url = _qGet(this,"_url",false);

    if (_qGet(url,"host",false) === null) {
      return "";
    }

    if (_qGet(url,"port",false) === null) {
      return _qMember(usm,"serializeHost",false)(_qGet(url,"host",false));
    }

    return `${_qMember(usm,"serializeHost",false)(_qGet(url,"host",false))}:${_qMember(usm,"serializeInteger",false)(_qGet(url,"port",false))}`;
  }

  set host(v) {
    if (_qMember(usm,"hasAnOpaquePath",false)(_qGet(this,"_url",false))) {
      return;
    }

    _qMember(usm,"basicURLParse",false)(v,_qObject({ url: _qGet(this,"_url",false), stateOverride: "host" }));
  }

  get hostname() {
    if (_qGet(_qGet(this,"_url",false),"host",false) === null) {
      return "";
    }

    return _qMember(usm,"serializeHost",false)(_qGet(_qGet(this,"_url",false),"host",false));
  }

  set hostname(v) {
    if (_qMember(usm,"hasAnOpaquePath",false)(_qGet(this,"_url",false))) {
      return;
    }

    _qMember(usm,"basicURLParse",false)(v,_qObject({ url: _qGet(this,"_url",false), stateOverride: "hostname" }));
  }

  get port() {
    if (_qGet(_qGet(this,"_url",false),"port",false) === null) {
      return "";
    }

    return _qMember(usm,"serializeInteger",false)(_qGet(_qGet(this,"_url",false),"port",false));
  }

  set port(v) {
    if (_qMember(usm,"cannotHaveAUsernamePasswordPort",false)(_qGet(this,"_url",false))) {
      return;
    }

    if (v === "") {
      _qGet(this,"_url",false).port = null;
    } else {
      _qMember(usm,"basicURLParse",false)(v,_qObject({ url: _qGet(this,"_url",false), stateOverride: "port" }));
    }
  }

  get pathname() {
    return _qMember(usm,"serializePath",false)(_qGet(this,"_url",false));
  }

  set pathname(v) {
    if (_qMember(usm,"hasAnOpaquePath",false)(_qGet(this,"_url",false))) {
      return;
    }

    _qGet(this,"_url",false).path = _qArray([]);
    _qMember(usm,"basicURLParse",false)(v,_qObject({ url: _qGet(this,"_url",false), stateOverride: "path start" }));
  }

  get search() {
    if (_qGet(_qGet(this,"_url",false),"query",false) === null || _qGet(_qGet(this,"_url",false),"query",false) === "") {
      return "";
    }

    return `?${_qGet(_qGet(this,"_url",false),"query",false)}`;
  }

  set search(v) {
    const url = _qGet(this,"_url",false);

    if (v === "") {
      url.query = null;
      _qGet(this,"_query",false)._list = _qArray([]);
      return;
    }

    const input = _qGet(v,0,false) === "?" ? _qMember(v,"substring",false)(1) : v;
    url.query = "";
    _qMember(usm,"basicURLParse",false)(input,_qObject({ url, stateOverride: "query" }));
    _qGet(this,"_query",false)._list = _qMember(urlencoded,"parseUrlencodedString",false)(_qGet(url,"query",false));
  }

  get searchParams() {
    return _qGet(this,"_query",false);
  }

  get hash() {
    if (_qGet(_qGet(this,"_url",false),"fragment",false) === null || _qGet(_qGet(this,"_url",false),"fragment",false) === "") {
      return "";
    }

    return `#${_qGet(_qGet(this,"_url",false),"fragment",false)}`;
  }

  set hash(v) {
    if (v === "") {
      _qGet(this,"_url",false).fragment = null;
      return;
    }

    const input = _qGet(v,0,false) === "#" ? _qMember(v,"substring",false)(1) : v;
    _qGet(this,"_url",false).fragment = "";
    _qMember(usm,"basicURLParse",false)(input,_qObject({ url: _qGet(this,"_url",false), stateOverride: "fragment" }));
  }

  toJSON() {
    return _qGet(this,"href",false);
  }
};

if(exports.implementation)setProto(exports.implementation.prototype,null);

};
factories["whatwg-url/lib/url-state-machine.js"]=function(require,module,exports){
const {Object,Array,String,Number,Boolean,Math,Reflect,RegExp,Set,Map,WeakMap,WeakSet,Symbol,Uint8Array,ArrayBuffer,SharedArrayBuffer,DataView,TypeError,RangeError,Error,TextEncoder,TextDecoder,Promise,parseInt,isNaN}=globals;
"use strict";
require("@exodus/bytes/encoding.js"); // for legacy multi-byte encodings
const { percentEncodeAfterEncoding } = require("@exodus/bytes/whatwg.js");

const infra = require("./infra");
const { utf8DecodeWithoutBOM } = require("./encoding");
const {
  containsForbiddenHostCodePoint,
  containsPercentEncodedByte,
  defaultPort,
  domainParser,
  endsInANumber,
  failure,
  isInvalidURLCodePoint,
  isNormalizedWindowsDriveLetterString,
  isSpecialScheme,
  isWindowsDriveLetterCodePoints,
  isWindowsDriveLetterString,
  parseIPv4Number,
  p
} = require("./url-miscellaneous");
const { percentDecodeString, utf8PercentEncodeCodePoint, utf8PercentEncodeString,
  isC0ControlPercentEncode, isFragmentPercentEncode,
  extraQueryPercentEncodeChars, extraSpecialQueryPercentEncodeChars,
  isPathPercentEncode, isUserinfoPercentEncode } = require("./percent-encoding");

function countSymbols(str) {
  return _qGet(_qArray([..._qIterable(str)]),"length",false);
}

function at(input, idx) {
  const c = _qGet(input,idx,false);
  return isNaN(c) ? undefined : _qMember(String,"fromCodePoint",false)(c);
}

function isSingleDot(buffer) {
  return buffer === "." || _qMember(buffer,"toLowerCase",false)() === "%2e";
}

function isDoubleDot(buffer) {
  buffer = _qMember(buffer,"toLowerCase",false)();
  return buffer === ".." || buffer === "%2e." || buffer === ".%2e" || buffer === "%2e%2e";
}

function isInvalidPercentEncoding(input, pointer) {
  return _qGet(input,pointer,false) === p("%") &&
    (!_qMember(infra,"isASCIIHex",false)(_qGet(input,pointer + 1,false)) || !_qMember(infra,"isASCIIHex",false)(_qGet(input,pointer + 2,false)));
}

function validateURLUnits(input, validationErrors = null) {
  if (validationErrors === null) {
    return;
  }

  const codePoints = _qMember(Array,"from",false)(input,c => _qMember(c,"codePointAt",false)(0));
  if (_qMember(codePoints,"some",false)(isInvalidURLCodePoint)) {
    _qMember(validationErrors,"push",false)("invalid-URL-unit");
  }
  if (_qMember(codePoints,"some",false)((_, i) => isInvalidPercentEncoding(codePoints, i))) {
    _qMember(validationErrors,"push",false)("invalid-URL-unit");
  }
}

function isSpecial(url) {
  return isSpecialScheme(_qGet(url,"scheme",false));
}

function isNotSpecial(url) {
  return !isSpecialScheme(_qGet(url,"scheme",false));
}

function parseIPv4(input, validationErrors = null) {
  const parts = _qMember(input,"split",false)(".");
  if (_qGet(parts,_qGet(parts,"length",false) - 1,false) === "") {
    _qMember(validationErrors,"push",true)?.("IPv4-empty-part");
    if (_qGet(parts,"length",false) > 1) {
      _qMember(parts,"pop",false)();
    }
  }

  if (_qGet(parts,"length",false) > 4) {
    _qMember(validationErrors,"push",true)?.("IPv4-too-many-parts");
    return failure;
  }

  if (_qGet(parts,"length",false) < 4) {
    _qMember(validationErrors,"push",true)?.("IPv4-too-few-parts");
  }

  const numbers = _qArray([]);
  for (const part of _qIterable(parts)) {
    const n = parseIPv4Number(part, validationErrors);
    if (n === failure) {
      _qMember(validationErrors,"push",true)?.("IPv4-non-numeric-part");
      return failure;
    }

    _qMember(numbers,"push",false)(n);
  }

  if (validationErrors !== null && _qMember(numbers,"some",false)(n => n > 255)) {
    _qMember(validationErrors,"push",false)("IPv4-out-of-range-part");
  }
  for (let i = 0; i < _qGet(numbers,"length",false) - 1; ++i) {
    if (_qGet(numbers,i,false) > 255) {
      return failure;
    }
  }
  if (_qGet(numbers,_qGet(numbers,"length",false) - 1,false) >= 256 ** (5 - _qGet(numbers,"length",false))) {
    return failure;
  }

  let ipv4 = _qMember(numbers,"pop",false)();
  let counter = 0;

  for (const n of _qIterable(numbers)) {
    ipv4 += n * 256 ** (3 - counter);
    ++counter;
  }

  return ipv4;
}

function serializeIPv4(address) {
  let output = "";
  let n = address;

  for (let i = 1; i <= 4; ++i) {
    output = String(n % 256) + output;
    if (i !== 4) {
      output = `.${output}`;
    }
    n = _qMember(Math,"floor",false)(n / 256);
  }

  return output;
}

function parseIPv6(input, validationErrors = null) {
  const address = _qArray([0, 0, 0, 0, 0, 0, 0, 0]);
  let pieceIndex = 0;
  let compress = null;
  let pointer = 0;

  input = _qMember(Array,"from",false)(input,c => _qMember(c,"codePointAt",false)(0));

  if (_qGet(input,pointer,false) === p(":")) {
    if (_qGet(input,pointer + 1,false) !== p(":")) {
      _qMember(validationErrors,"push",true)?.("IPv6-invalid-compression");
      return failure;
    }

    pointer += 2;
    ++pieceIndex;
    compress = pieceIndex;
  }

  while (pointer < _qGet(input,"length",false)) {
    if (pieceIndex === 8) {
      _qMember(validationErrors,"push",true)?.("IPv6-too-many-pieces");
      return failure;
    }

    if (_qGet(input,pointer,false) === p(":")) {
      if (compress !== null) {
        _qMember(validationErrors,"push",true)?.("IPv6-multiple-compression");
        return failure;
      }
      ++pointer;
      ++pieceIndex;
      compress = pieceIndex;
      continue;
    }

    let value = 0;
    let length = 0;

    while (length < 4 && _qMember(infra,"isASCIIHex",false)(_qGet(input,pointer,false))) {
      value = value * 0x10 + parseInt(at(input, pointer), 16);
      ++pointer;
      ++length;
    }

    if (_qGet(input,pointer,false) === p(".")) {
      if (length === 0) {
        _qMember(validationErrors,"push",true)?.("IPv4-in-IPv6-invalid-code-point");
        return failure;
      }

      pointer -= length;

      if (pieceIndex > 6) {
        _qMember(validationErrors,"push",true)?.("IPv4-in-IPv6-too-many-pieces");
        return failure;
      }

      let numbersSeen = 0;

      while (_qGet(input,pointer,false) !== undefined) {
        let ipv4Piece = null;

        if (numbersSeen > 0) {
          if (_qGet(input,pointer,false) === p(".") && numbersSeen < 4) {
            ++pointer;
          } else {
            _qMember(validationErrors,"push",true)?.("IPv4-in-IPv6-invalid-code-point");
            return failure;
          }
        }

        if (!_qMember(infra,"isASCIIDigit",false)(_qGet(input,pointer,false))) {
          _qMember(validationErrors,"push",true)?.("IPv4-in-IPv6-invalid-code-point");
          return failure;
        }

        while (_qMember(infra,"isASCIIDigit",false)(_qGet(input,pointer,false))) {
          const number = parseInt(at(input, pointer), 10);
          if (ipv4Piece === null) {
            ipv4Piece = number;
          } else if (ipv4Piece === 0) {
            _qMember(validationErrors,"push",true)?.("IPv4-in-IPv6-invalid-code-point");
            return failure;
          } else {
            ipv4Piece = ipv4Piece * 10 + number;
          }
          if (ipv4Piece > 255) {
            _qMember(validationErrors,"push",true)?.("IPv4-in-IPv6-out-of-range-part");
            return failure;
          }
          ++pointer;
        }

        address[pieceIndex] = _qGet(address,pieceIndex,false) * 0x100 + ipv4Piece;

        ++numbersSeen;

        if (numbersSeen === 2 || numbersSeen === 4) {
          ++pieceIndex;
        }
      }

      if (numbersSeen !== 4) {
        _qMember(validationErrors,"push",true)?.("IPv4-in-IPv6-too-few-parts");
        return failure;
      }

      break;
    } else if (_qGet(input,pointer,false) === p(":")) {
      ++pointer;
      if (_qGet(input,pointer,false) === undefined) {
        _qMember(validationErrors,"push",true)?.("IPv6-invalid-code-point");
        return failure;
      }
    } else if (_qGet(input,pointer,false) !== undefined) {
      _qMember(validationErrors,"push",true)?.("IPv6-invalid-code-point");
      return failure;
    }

    if (length > 1 && value < 0x10 ** (length - 1)) {
      _qMember(validationErrors,"push",true)?.("IPv6-piece-leading-zero");
    }

    address[pieceIndex] = value;
    ++pieceIndex;
  }

  if (compress !== null) {
    let swaps = pieceIndex - compress;
    pieceIndex = 7;
    while (pieceIndex !== 0 && swaps > 0) {
      const temp = _qGet(address,compress + swaps - 1,false);
      address[compress + swaps - 1] = _qGet(address,pieceIndex,false);
      address[pieceIndex] = temp;
      --pieceIndex;
      --swaps;
    }
  } else if (compress === null && pieceIndex !== 8) {
    _qMember(validationErrors,"push",true)?.("IPv6-too-few-pieces");
    return failure;
  }

  return address;
}

function serializeIPv6(address) {
  let output = "";
  const compress = findTheIPv6AddressCompressedPieceIndex(address);
  let ignore0 = false;

  for (let pieceIndex = 0; pieceIndex <= 7; ++pieceIndex) {
    if (ignore0 && _qGet(address,pieceIndex,false) === 0) {
      continue;
    } else if (ignore0) {
      ignore0 = false;
    }

    if (compress === pieceIndex) {
      const separator = pieceIndex === 0 ? "::" : ":";
      output += separator;
      ignore0 = true;
      continue;
    }

    output += _qMember(_qGet(address,pieceIndex,false),"toString",false)(16);

    if (pieceIndex !== 7) {
      output += ":";
    }
  }

  return output;
}

function parseHost(input, validationErrors = null, isOpaque = false) {
  if (_qGet(input,0,false) === "[") {
    if (_qGet(input,_qGet(input,"length",false) - 1,false) !== "]") {
      _qMember(validationErrors,"push",true)?.("IPv6-unclosed");
      return failure;
    }

    return parseIPv6(_qMember(input,"substring",false)(1,_qGet(input,"length",false) - 1), validationErrors);
  }

  if (isOpaque) {
    return parseOpaqueHost(input, validationErrors);
  }

  if (validationErrors && containsPercentEncodedByte(input)) {
    _qMember(validationErrors,"push",false)("domain-percent-encoded");
  }

  const domain = utf8DecodeWithoutBOM(percentDecodeString(input));
  const asciiDomain = domainParser(domain, validationErrors);
  if (asciiDomain === failure) {
    return failure;
  }

  if (endsInANumber(asciiDomain)) {
    if (!_qMember(infra,"isASCIIString",false)(domain)) {
      _qMember(validationErrors,"push",true)?.("IPv4-non-ASCII-input");
    }
    return parseIPv4(asciiDomain, validationErrors);
  }

  return asciiDomain;
}

function parseOpaqueHost(input, validationErrors) {
  if (containsForbiddenHostCodePoint(input)) {
    _qMember(validationErrors,"push",true)?.("host-invalid-code-point");
    return failure;
  }

  validateURLUnits(input, validationErrors);

  return utf8PercentEncodeString(input, isC0ControlPercentEncode);
}

function findTheIPv6AddressCompressedPieceIndex(address) {
  let longestIndex = null;
  let longestSize = 1; // only find elements > 1
  let foundIndex = null;
  let foundSize = 0;

  for (let pieceIndex = 0; pieceIndex < _qGet(address,"length",false); ++pieceIndex) {
    if (_qGet(address,pieceIndex,false) !== 0) {
      if (foundSize > longestSize) {
        longestIndex = foundIndex;
        longestSize = foundSize;
      }

      foundIndex = null;
      foundSize = 0;
    } else {
      if (foundIndex === null) {
        foundIndex = pieceIndex;
      }
      ++foundSize;
    }
  }

  if (foundSize > longestSize) {
    return foundIndex;
  }

  return longestIndex;
}

function serializeHost(host) {
  if (typeof host === "number") {
    return serializeIPv4(host);
  }

  // IPv6 serializer
  if (arrayIsArray(host)) {
    return `[${serializeIPv6(host)}]`;
  }

  return host;
}

function trimControlChars(string) {
  // Avoid using regexp because of this V8 bug: https://issues.chromium.org/issues/42204424

  let start = 0;
  let end = _qGet(string,"length",false);
  for (; start < end; ++start) {
    if (_qMember(string,"charCodeAt",false)(start) > 0x20) {
      break;
    }
  }
  for (; end > start; --end) {
    if (_qMember(string,"charCodeAt",false)(end - 1) > 0x20) {
      break;
    }
  }
  return _qMember(string,"substring",false)(start,end);
}

function trimTabAndNewline(url) {
  return _qMember(url,"replace",false)(_qRegex(/\u0009|\u000A|\u000D/ug),"");
}

function shortenPath(url) {
  const { path } = url;
  if (_qGet(path,"length",false) === 0) {
    return;
  }
  if (_qGet(url,"scheme",false) === "file" && _qGet(path,"length",false) === 1 && isNormalizedWindowsDriveLetterString(_qGet(path,0,false))) {
    return;
  }

  _qMember(path,"pop",false)();
}

function includesCredentials(url) {
  return _qGet(url,"username",false) !== "" || _qGet(url,"password",false) !== "";
}

function cannotHaveAUsernamePasswordPort(url) {
  return _qGet(url,"host",false) === null || _qGet(url,"host",false) === "" || _qGet(url,"scheme",false) === "file";
}

function hasAnOpaquePath(url) {
  return typeof _qGet(url,"path",false) === "string";
}

function URLStateMachine(input, base, encoding, url, stateOverride, validationErrors = null) {
  this.pointer = 0;
  this.input = input;
  this.base = base || null;
  this.encoding = encoding || "utf-8";
  this.stateOverride = stateOverride;
  this.url = url;
  this.failure = false;
  this.validationErrors = validationErrors;

  if (!_qGet(this,"url",false)) {
    this.url = _qObject({
      scheme: "",
      username: "",
      password: "",
      host: null,
      port: null,
      path: _qArray([]),
      query: null,
      fragment: null
    });

    const res = trimControlChars(_qGet(this,"input",false));
    if (res !== _qGet(this,"input",false)) {
      _qMember(_qGet(this,"validationErrors",false),"push",true)?.("invalid-URL-unit");
    }
    this.input = res;
  }

  const res = trimTabAndNewline(_qGet(this,"input",false));
  if (res !== _qGet(this,"input",false)) {
    _qMember(_qGet(this,"validationErrors",false),"push",true)?.("invalid-URL-unit");
  }
  this.input = res;

  this.state = stateOverride || "scheme start";

  this.buffer = "";
  this.atSignSeen = false;
  this.insideBrackets = false;
  this.passwordTokenSeen = false;

  this.input = _qMember(Array,"from",false)(_qGet(this,"input",false),c => _qMember(c,"codePointAt",false)(0));

  for (; _qGet(this,"pointer",false) <= _qGet(_qGet(this,"input",false),"length",false); ++this.pointer) {
    const c = _qGet(_qGet(this,"input",false),_qGet(this,"pointer",false),false);
    const cStr = isNaN(c) ? undefined : _qMember(String,"fromCodePoint",false)(c);

    // exec state machine
    const ret = _qMember(this,`parse ${_qGet(this,"state",false)}`,false)(c,cStr);
    if (!ret) {
      break; // terminate algorithm
    } else if (ret === failure) {
      this.failure = true;
      break;
    }
  }
}

_qGet(URLStateMachine,"prototype",false).validateURLUnit = function (c) {
  if (_qGet(this,"validationErrors",false) === null) {
    return;
  }

  if (isInvalidURLCodePoint(c)) {
    _qMember(_qGet(this,"validationErrors",false),"push",false)("invalid-URL-unit");
  }
  if (isInvalidPercentEncoding(_qGet(this,"input",false), _qGet(this,"pointer",false))) {
    _qMember(_qGet(this,"validationErrors",false),"push",false)("invalid-URL-unit");
  }
};

_qGet(URLStateMachine,"prototype",false)["parse scheme start"] = function parseSchemeStart(c, cStr) {
  if (_qMember(infra,"isASCIIAlpha",false)(c)) {
    this.buffer += _qMember(cStr,"toLowerCase",false)();
    this.state = "scheme";
  } else if (!_qGet(this,"stateOverride",false)) {
    this.state = "no scheme";
    --this.pointer;
  } else {
    return failure;
  }

  return true;
};

_qGet(URLStateMachine,"prototype",false)["parse scheme"] = function parseScheme(c, cStr) {
  if (_qMember(infra,"isASCIIAlphanumeric",false)(c) || c === p("+") || c === p("-") || c === p(".")) {
    this.buffer += _qMember(cStr,"toLowerCase",false)();
  } else if (c === p(":")) {
    if (_qGet(this,"stateOverride",false)) {
      if (isSpecial(_qGet(this,"url",false)) && !isSpecialScheme(_qGet(this,"buffer",false))) {
        return false;
      }

      if (!isSpecial(_qGet(this,"url",false)) && isSpecialScheme(_qGet(this,"buffer",false))) {
        return false;
      }

      if ((includesCredentials(_qGet(this,"url",false)) || _qGet(_qGet(this,"url",false),"port",false) !== null) && _qGet(this,"buffer",false) === "file") {
        return false;
      }

      if (_qGet(_qGet(this,"url",false),"scheme",false) === "file" && _qGet(_qGet(this,"url",false),"host",false) === "") {
        return false;
      }
    }
    _qGet(this,"url",false).scheme = _qGet(this,"buffer",false);
    if (_qGet(this,"stateOverride",false)) {
      if (_qGet(_qGet(this,"url",false),"port",false) === defaultPort(_qGet(_qGet(this,"url",false),"scheme",false))) {
        _qGet(this,"url",false).port = null;
      }
      return false;
    }
    this.buffer = "";
    if (_qGet(_qGet(this,"url",false),"scheme",false) === "file") {
      if (_qGet(_qGet(this,"input",false),_qGet(this,"pointer",false) + 1,false) !== p("/") || _qGet(_qGet(this,"input",false),_qGet(this,"pointer",false) + 2,false) !== p("/")) {
        _qMember(_qGet(this,"validationErrors",false),"push",true)?.("special-scheme-missing-following-solidus");
      }
      this.state = "file";
    } else if (isSpecial(_qGet(this,"url",false)) && _qGet(this,"base",false) !== null && _qGet(_qGet(this,"base",false),"scheme",false) === _qGet(_qGet(this,"url",false),"scheme",false)) {
      this.state = "special relative or authority";
    } else if (isSpecial(_qGet(this,"url",false))) {
      this.state = "special authority slashes";
    } else if (_qGet(_qGet(this,"input",false),_qGet(this,"pointer",false) + 1,false) === p("/")) {
      this.state = "path or authority";
      ++this.pointer;
    } else {
      _qGet(this,"url",false).path = "";
      this.state = "opaque path";
    }
  } else if (!_qGet(this,"stateOverride",false)) {
    this.buffer = "";
    this.state = "no scheme";
    this.pointer = -1;
  } else {
    return failure;
  }

  return true;
};

_qGet(URLStateMachine,"prototype",false)["parse no scheme"] = function parseNoScheme(c) {
  if (_qGet(this,"base",false) === null || (hasAnOpaquePath(_qGet(this,"base",false)) && c !== p("#"))) {
    _qMember(_qGet(this,"validationErrors",false),"push",true)?.("missing-scheme-non-relative-URL");
    return failure;
  } else if (hasAnOpaquePath(_qGet(this,"base",false)) && c === p("#")) {
    _qGet(this,"url",false).scheme = _qGet(_qGet(this,"base",false),"scheme",false);
    _qGet(this,"url",false).path = _qGet(_qGet(this,"base",false),"path",false);
    _qGet(this,"url",false).query = _qGet(_qGet(this,"base",false),"query",false);
    _qGet(this,"url",false).fragment = "";
    this.state = "fragment";
  } else if (_qGet(_qGet(this,"base",false),"scheme",false) === "file") {
    this.state = "file";
    --this.pointer;
  } else {
    this.state = "relative";
    --this.pointer;
  }

  return true;
};

_qGet(URLStateMachine,"prototype",false)["parse special relative or authority"] = function parseSpecialRelativeOrAuthority(c) {
  if (c === p("/") && _qGet(_qGet(this,"input",false),_qGet(this,"pointer",false) + 1,false) === p("/")) {
    this.state = "special authority ignore slashes";
    ++this.pointer;
  } else {
    _qMember(_qGet(this,"validationErrors",false),"push",true)?.("special-scheme-missing-following-solidus");
    this.state = "relative";
    --this.pointer;
  }

  return true;
};

_qGet(URLStateMachine,"prototype",false)["parse path or authority"] = function parsePathOrAuthority(c) {
  if (c === p("/")) {
    this.state = "authority";
  } else {
    this.state = "path";
    --this.pointer;
  }

  return true;
};

_qGet(URLStateMachine,"prototype",false)["parse relative"] = function parseRelative(c) {
  _qGet(this,"url",false).scheme = _qGet(_qGet(this,"base",false),"scheme",false);
  if (c === p("/")) {
    this.state = "relative slash";
  } else if (isSpecial(_qGet(this,"url",false)) && c === p("\\")) {
    _qMember(_qGet(this,"validationErrors",false),"push",true)?.("invalid-reverse-solidus");
    this.state = "relative slash";
  } else {
    _qGet(this,"url",false).username = _qGet(_qGet(this,"base",false),"username",false);
    _qGet(this,"url",false).password = _qGet(_qGet(this,"base",false),"password",false);
    _qGet(this,"url",false).host = _qGet(_qGet(this,"base",false),"host",false);
    _qGet(this,"url",false).port = _qGet(_qGet(this,"base",false),"port",false);
    _qGet(this,"url",false).path = _qMember(_qGet(_qGet(this,"base",false),"path",false),"slice",false)();
    _qGet(this,"url",false).query = _qGet(_qGet(this,"base",false),"query",false);
    if (c === p("?")) {
      _qGet(this,"url",false).query = "";
      this.state = "query";
    } else if (c === p("#")) {
      _qGet(this,"url",false).fragment = "";
      this.state = "fragment";
    } else if (!isNaN(c)) {
      _qGet(this,"url",false).query = null;
      _qMember(_qGet(_qGet(this,"url",false),"path",false),"pop",false)();
      this.state = "path";
      --this.pointer;
    }
  }

  return true;
};

_qGet(URLStateMachine,"prototype",false)["parse relative slash"] = function parseRelativeSlash(c) {
  if (isSpecial(_qGet(this,"url",false)) && (c === p("/") || c === p("\\"))) {
    if (c === p("\\")) {
      _qMember(_qGet(this,"validationErrors",false),"push",true)?.("invalid-reverse-solidus");
    }
    this.state = "special authority ignore slashes";
  } else if (c === p("/")) {
    this.state = "authority";
  } else {
    _qGet(this,"url",false).username = _qGet(_qGet(this,"base",false),"username",false);
    _qGet(this,"url",false).password = _qGet(_qGet(this,"base",false),"password",false);
    _qGet(this,"url",false).host = _qGet(_qGet(this,"base",false),"host",false);
    _qGet(this,"url",false).port = _qGet(_qGet(this,"base",false),"port",false);
    this.state = "path";
    --this.pointer;
  }

  return true;
};

_qGet(URLStateMachine,"prototype",false)["parse special authority slashes"] = function parseSpecialAuthoritySlashes(c) {
  if (c === p("/") && _qGet(_qGet(this,"input",false),_qGet(this,"pointer",false) + 1,false) === p("/")) {
    this.state = "special authority ignore slashes";
    ++this.pointer;
  } else {
    _qMember(_qGet(this,"validationErrors",false),"push",true)?.("special-scheme-missing-following-solidus");
    this.state = "special authority ignore slashes";
    --this.pointer;
  }

  return true;
};

_qGet(URLStateMachine,"prototype",false)["parse special authority ignore slashes"] = function parseSpecialAuthorityIgnoreSlashes(c) {
  if (c !== p("/") && c !== p("\\")) {
    this.state = "authority";
    --this.pointer;
  } else {
    _qMember(_qGet(this,"validationErrors",false),"push",true)?.("special-scheme-missing-following-solidus");
  }

  return true;
};

_qGet(URLStateMachine,"prototype",false)["parse authority"] = function parseAuthority(c, cStr) {
  if (c === p("@")) {
    _qMember(_qGet(this,"validationErrors",false),"push",true)?.("invalid-credentials");
    if (_qGet(this,"atSignSeen",false)) {
      this.buffer = `%40${_qGet(this,"buffer",false)}`;
    }
    this.atSignSeen = true;

    // careful, this iterates over the buffer's code points, independently of this.pointer
    for (const codePointStr of _qIterable(_qGet(this,"buffer",false))) {
      const codePoint = _qMember(codePointStr,"codePointAt",false)(0);

      if (codePoint === p(":") && !_qGet(this,"passwordTokenSeen",false)) {
        this.passwordTokenSeen = true;
        continue;
      }
      const encodedCodePoints = utf8PercentEncodeCodePoint(codePoint, isUserinfoPercentEncode);
      if (_qGet(this,"passwordTokenSeen",false)) {
        _qGet(this,"url",false).password += encodedCodePoints;
      } else {
        _qGet(this,"url",false).username += encodedCodePoints;
      }
    }
    this.buffer = "";
  } else if (isNaN(c) || c === p("/") || c === p("?") || c === p("#") ||
             (isSpecial(_qGet(this,"url",false)) && c === p("\\"))) {
    if (_qGet(this,"atSignSeen",false) && _qGet(this,"buffer",false) === "") {
      _qMember(_qGet(this,"validationErrors",false),"push",true)?.("host-missing");
      return failure;
    }
    this.pointer -= countSymbols(_qGet(this,"buffer",false)) + 1;
    this.buffer = "";
    this.state = "host";
  } else {
    this.buffer += cStr;
  }

  return true;
};

_qGet(URLStateMachine,"prototype",false)["parse hostname"] = _qGet(URLStateMachine,"prototype",false)["parse host"] = function parseHostName(c, cStr) {
  if (_qGet(this,"stateOverride",false) && _qGet(_qGet(this,"url",false),"scheme",false) === "file") {
    --this.pointer;
    this.state = "file host";
  } else if (c === p(":") && !_qGet(this,"insideBrackets",false)) {
    if (_qGet(this,"buffer",false) === "") {
      _qMember(_qGet(this,"validationErrors",false),"push",true)?.("host-missing");
      return failure;
    }

    if (_qGet(this,"stateOverride",false) === "hostname") {
      return failure;
    }

    const host = parseHost(_qGet(this,"buffer",false), _qGet(this,"validationErrors",false), isNotSpecial(_qGet(this,"url",false)));
    if (host === failure) {
      return failure;
    }

    _qGet(this,"url",false).host = host;
    this.buffer = "";
    this.state = "port";
  } else if (isNaN(c) || c === p("/") || c === p("?") || c === p("#") ||
             (isSpecial(_qGet(this,"url",false)) && c === p("\\"))) {
    --this.pointer;
    if (isSpecial(_qGet(this,"url",false)) && _qGet(this,"buffer",false) === "") {
      _qMember(_qGet(this,"validationErrors",false),"push",true)?.("host-missing");
      return failure;
    } else if (_qGet(this,"stateOverride",false) && _qGet(this,"buffer",false) === "" &&
               (includesCredentials(_qGet(this,"url",false)) || _qGet(_qGet(this,"url",false),"port",false) !== null)) {
      return failure;
    }

    const host = parseHost(_qGet(this,"buffer",false), _qGet(this,"validationErrors",false), isNotSpecial(_qGet(this,"url",false)));
    if (host === failure) {
      return failure;
    }

    _qGet(this,"url",false).host = host;
    this.buffer = "";
    this.state = "path start";
    if (_qGet(this,"stateOverride",false)) {
      return false;
    }
  } else {
    if (c === p("[")) {
      this.insideBrackets = true;
    } else if (c === p("]")) {
      this.insideBrackets = false;
    }
    this.buffer += cStr;
  }

  return true;
};

_qGet(URLStateMachine,"prototype",false)["parse port"] = function parsePort(c, cStr) {
  if (_qMember(infra,"isASCIIDigit",false)(c)) {
    this.buffer += cStr;
  } else if (isNaN(c) || c === p("/") || c === p("?") || c === p("#") ||
             (isSpecial(_qGet(this,"url",false)) && c === p("\\")) ||
             _qGet(this,"stateOverride",false)) {
    if (_qGet(this,"buffer",false) !== "") {
      const port = parseInt(_qGet(this,"buffer",false), 10);
      if (port > 2 ** 16 - 1) {
        _qMember(_qGet(this,"validationErrors",false),"push",true)?.("port-out-of-range");
        return failure;
      }
      _qGet(this,"url",false).port = port === defaultPort(_qGet(_qGet(this,"url",false),"scheme",false)) ? null : port;
      this.buffer = "";
      if (_qGet(this,"stateOverride",false)) {
        return false;
      }
    }
    if (_qGet(this,"stateOverride",false)) {
      return failure;
    }
    this.state = "path start";
    --this.pointer;
  } else {
    _qMember(_qGet(this,"validationErrors",false),"push",true)?.("port-invalid");
    return failure;
  }

  return true;
};

const fileOtherwiseCodePoints = new (Set)(_qArray([p("/"), p("\\"), p("?"), p("#")]));

function startsWithWindowsDriveLetter(input, pointer) {
  const length = _qGet(input,"length",false) - pointer;
  return length >= 2 &&
    isWindowsDriveLetterCodePoints(_qGet(input,pointer,false), _qGet(input,pointer + 1,false)) &&
    (length === 2 || _qMember(fileOtherwiseCodePoints,"has",false)(_qGet(input,pointer + 2,false)));
}

_qGet(URLStateMachine,"prototype",false)["parse file"] = function parseFile(c) {
  _qGet(this,"url",false).scheme = "file";
  _qGet(this,"url",false).host = "";

  if (c === p("/") || c === p("\\")) {
    if (c === p("\\")) {
      _qMember(_qGet(this,"validationErrors",false),"push",true)?.("invalid-reverse-solidus");
    }
    this.state = "file slash";
  } else if (_qGet(this,"base",false) !== null && _qGet(_qGet(this,"base",false),"scheme",false) === "file") {
    _qGet(this,"url",false).host = _qGet(_qGet(this,"base",false),"host",false);
    _qGet(this,"url",false).path = _qMember(_qGet(_qGet(this,"base",false),"path",false),"slice",false)();
    _qGet(this,"url",false).query = _qGet(_qGet(this,"base",false),"query",false);
    if (c === p("?")) {
      _qGet(this,"url",false).query = "";
      this.state = "query";
    } else if (c === p("#")) {
      _qGet(this,"url",false).fragment = "";
      this.state = "fragment";
    } else if (!isNaN(c)) {
      _qGet(this,"url",false).query = null;
      if (!startsWithWindowsDriveLetter(_qGet(this,"input",false), _qGet(this,"pointer",false))) {
        shortenPath(_qGet(this,"url",false));
      } else {
        _qMember(_qGet(this,"validationErrors",false),"push",true)?.("file-invalid-Windows-drive-letter");
        _qGet(this,"url",false).path = _qArray([]);
      }

      this.state = "path";
      --this.pointer;
    }
  } else {
    this.state = "path";
    --this.pointer;
  }

  return true;
};

_qGet(URLStateMachine,"prototype",false)["parse file slash"] = function parseFileSlash(c) {
  if (c === p("/") || c === p("\\")) {
    if (c === p("\\")) {
      _qMember(_qGet(this,"validationErrors",false),"push",true)?.("invalid-reverse-solidus");
    }
    this.state = "file host";
  } else {
    if (_qGet(this,"base",false) !== null && _qGet(_qGet(this,"base",false),"scheme",false) === "file") {
      if (!startsWithWindowsDriveLetter(_qGet(this,"input",false), _qGet(this,"pointer",false)) &&
          isNormalizedWindowsDriveLetterString(_qGet(_qGet(_qGet(this,"base",false),"path",false),0,false))) {
        _qMember(_qGet(_qGet(this,"url",false),"path",false),"push",false)(_qGet(_qGet(_qGet(this,"base",false),"path",false),0,false));
      }
      _qGet(this,"url",false).host = _qGet(_qGet(this,"base",false),"host",false);
    }
    this.state = "path";
    --this.pointer;
  }

  return true;
};

_qGet(URLStateMachine,"prototype",false)["parse file host"] = function parseFileHost(c, cStr) {
  if (isNaN(c) || c === p("/") || c === p("\\") || c === p("?") || c === p("#")) {
    --this.pointer;
    if (!_qGet(this,"stateOverride",false) && isWindowsDriveLetterString(_qGet(this,"buffer",false))) {
      _qMember(_qGet(this,"validationErrors",false),"push",true)?.("file-invalid-Windows-drive-letter-host");
      this.state = "path";
    } else if (_qGet(this,"buffer",false) === "") {
      _qGet(this,"url",false).host = "";
      if (_qGet(this,"stateOverride",false)) {
        return false;
      }
      this.state = "path start";
    } else {
      let host = parseHost(_qGet(this,"buffer",false), _qGet(this,"validationErrors",false), isNotSpecial(_qGet(this,"url",false)));
      if (host === failure) {
        return failure;
      }
      if (host === "localhost") {
        host = "";
      }
      _qGet(this,"url",false).host = host;

      if (_qGet(this,"stateOverride",false)) {
        return false;
      }

      this.buffer = "";
      this.state = "path start";
    }
  } else {
    this.buffer += cStr;
  }

  return true;
};

_qGet(URLStateMachine,"prototype",false)["parse path start"] = function parsePathStart(c) {
  if (isSpecial(_qGet(this,"url",false))) {
    if (c === p("\\")) {
      _qMember(_qGet(this,"validationErrors",false),"push",true)?.("invalid-reverse-solidus");
    }
    this.state = "path";

    if (c !== p("/") && c !== p("\\")) {
      --this.pointer;
    }
  } else if (!_qGet(this,"stateOverride",false) && c === p("?")) {
    _qGet(this,"url",false).query = "";
    this.state = "query";
  } else if (!_qGet(this,"stateOverride",false) && c === p("#")) {
    _qGet(this,"url",false).fragment = "";
    this.state = "fragment";
  } else if (c !== undefined) {
    this.state = "path";
    if (c !== p("/")) {
      --this.pointer;
    }
  } else if (_qGet(this,"stateOverride",false) && _qGet(_qGet(this,"url",false),"host",false) === null) {
    _qMember(_qGet(_qGet(this,"url",false),"path",false),"push",false)("");
  }

  return true;
};

_qGet(URLStateMachine,"prototype",false)["parse path"] = function parsePath(c) {
  if (isNaN(c) || c === p("/") || (isSpecial(_qGet(this,"url",false)) && c === p("\\")) ||
      (!_qGet(this,"stateOverride",false) && (c === p("?") || c === p("#")))) {
    if (isSpecial(_qGet(this,"url",false)) && c === p("\\")) {
      _qMember(_qGet(this,"validationErrors",false),"push",true)?.("invalid-reverse-solidus");
    }

    if (isDoubleDot(_qGet(this,"buffer",false))) {
      shortenPath(_qGet(this,"url",false));
      if (c !== p("/") && !(isSpecial(_qGet(this,"url",false)) && c === p("\\"))) {
        _qMember(_qGet(_qGet(this,"url",false),"path",false),"push",false)("");
      }
    } else if (isSingleDot(_qGet(this,"buffer",false)) && c !== p("/") &&
               !(isSpecial(_qGet(this,"url",false)) && c === p("\\"))) {
      _qMember(_qGet(_qGet(this,"url",false),"path",false),"push",false)("");
    } else if (!isSingleDot(_qGet(this,"buffer",false))) {
      if (_qGet(_qGet(this,"url",false),"scheme",false) === "file" && _qGet(_qGet(_qGet(this,"url",false),"path",false),"length",false) === 0 && isWindowsDriveLetterString(_qGet(this,"buffer",false))) {
        this.buffer = `${_qGet(_qGet(this,"buffer",false),0,false)}:`;
      }
      _qMember(_qGet(_qGet(this,"url",false),"path",false),"push",false)(_qGet(this,"buffer",false));
    }
    this.buffer = "";
    if (c === p("?")) {
      _qGet(this,"url",false).query = "";
      this.state = "query";
    }
    if (c === p("#")) {
      _qGet(this,"url",false).fragment = "";
      this.state = "fragment";
    }
  } else {
    if (_qGet(this,"validationErrors",false) === null) {
      const run = _qPathRun(_qGet(this,"input",false), _qGet(this,"pointer",false), isSpecial(_qGet(this,"url",false)), _qGet(this,"stateOverride",false));
      this.buffer += _qGet(run,"text",false);
      this.pointer = _qGet(run,"end",false) - 1;
    } else {
      _qMember(this,"validateURLUnit",false)(c);
      this.buffer += utf8PercentEncodeCodePoint(c, isPathPercentEncode);
    }
  }

  return true;
};

_qGet(URLStateMachine,"prototype",false)["parse opaque path"] = function parseOpaquePath(c) {
  if (c === p("?")) {
    _qGet(this,"url",false).query = "";
    this.state = "query";
  } else if (c === p("#")) {
    _qGet(this,"url",false).fragment = "";
    this.state = "fragment";
  } else if (c === p(" ")) {
    _qMember(_qGet(this,"validationErrors",false),"push",true)?.("invalid-URL-unit");

    const remaining = _qGet(_qGet(this,"input",false),_qGet(this,"pointer",false) + 1,false);
    if (remaining === p("?") || remaining === p("#")) {
      _qGet(this,"url",false).path += "%20";
    } else {
      _qGet(this,"url",false).path += " ";
    }
  } else if (!isNaN(c)) {
    _qMember(this,"validateURLUnit",false)(c);

    _qGet(this,"url",false).path += utf8PercentEncodeCodePoint(c, isC0ControlPercentEncode);
  }

  return true;
};

_qGet(URLStateMachine,"prototype",false)["parse query"] = function parseQuery(c, cStr) {
  if (!isSpecial(_qGet(this,"url",false)) || _qGet(_qGet(this,"url",false),"scheme",false) === "ws" || _qGet(_qGet(this,"url",false),"scheme",false) === "wss") {
    this.encoding = "utf-8";
  }

  if ((!_qGet(this,"stateOverride",false) && c === p("#")) || isNaN(c)) {
    const percentEncodeSet = isSpecial(_qGet(this,"url",false)) ? extraSpecialQueryPercentEncodeChars : extraQueryPercentEncodeChars;
    _qGet(this,"url",false).query += percentEncodeAfterEncoding(
      _qGet(this,"encoding",false),
      _qGet(this,"buffer",false),
      percentEncodeSet
    );

    this.buffer = "";

    if (c === p("#")) {
      _qGet(this,"url",false).fragment = "";
      this.state = "fragment";
    }
  } else if (!isNaN(c)) {
    if (_qGet(this,"validationErrors",false) === null) {
      const run = _qQueryRun(_qGet(this,"input",false), _qGet(this,"pointer",false), !_qGet(this,"stateOverride",false));
      this.buffer += _qGet(run,"text",false);
      this.pointer = _qGet(run,"end",false) - 1;
    } else {
      _qMember(this,"validateURLUnit",false)(c);
      this.buffer += cStr;
    }
  }

  return true;
};

_qGet(URLStateMachine,"prototype",false)["parse fragment"] = function parseFragment(c) {
  if (!isNaN(c)) {
    _qMember(this,"validateURLUnit",false)(c);

    _qGet(this,"url",false).fragment += utf8PercentEncodeCodePoint(c, isFragmentPercentEncode);
  }

  return true;
};

function serializeURL(url, excludeFragment) {
  let output = `${_qGet(url,"scheme",false)}:`;
  if (_qGet(url,"host",false) !== null) {
    output += "//";

    if (_qGet(url,"username",false) !== "" || _qGet(url,"password",false) !== "") {
      output += _qGet(url,"username",false);
      if (_qGet(url,"password",false) !== "") {
        output += `:${_qGet(url,"password",false)}`;
      }
      output += "@";
    }

    output += serializeHost(_qGet(url,"host",false));

    if (_qGet(url,"port",false) !== null) {
      output += `:${_qGet(url,"port",false)}`;
    }
  }

  if (_qGet(url,"host",false) === null && !hasAnOpaquePath(url) && _qGet(_qGet(url,"path",false),"length",false) > 1 && _qGet(_qGet(url,"path",false),0,false) === "") {
    output += "/.";
  }
  output += serializePath(url);

  if (_qGet(url,"query",false) !== null) {
    output += `?${_qGet(url,"query",false)}`;
  }

  if (!excludeFragment && _qGet(url,"fragment",false) !== null) {
    output += `#${_qGet(url,"fragment",false)}`;
  }

  return output;
}

function serializeOrigin(tuple) {
  let result = `${_qGet(tuple,"scheme",false)}://`;
  result += serializeHost(_qGet(tuple,"host",false));

  if (_qGet(tuple,"port",false) !== null) {
    result += `:${_qGet(tuple,"port",false)}`;
  }

  return result;
}

function serializePath(url) {
  if (hasAnOpaquePath(url)) {
    return _qGet(url,"path",false);
  }

  let output = "";
  for (const segment of _qIterable(_qGet(url,"path",false))) {
    output += `/${segment}`;
  }
  return output;
}

_qGet(module,"exports",false).serializeURL = serializeURL;

_qGet(module,"exports",false).serializePath = serializePath;

_qGet(module,"exports",false).serializeURLOrigin = function (url) {
  // https://url.spec.whatwg.org/#concept-url-origin
  switch (_qGet(url,"scheme",false)) {
    case "blob": {
      const pathURL = _qMember(_qGet(module,"exports",false),"parseURL",false)(serializePath(url));
      if (pathURL === null) {
        return "null";
      }
      if (_qGet(pathURL,"scheme",false) !== "http" && _qGet(pathURL,"scheme",false) !== "https") {
        return "null";
      }
      return _qMember(_qGet(module,"exports",false),"serializeURLOrigin",false)(pathURL);
    }
    case "ftp":
    case "http":
    case "https":
    case "ws":
    case "wss":
      return serializeOrigin(_qObject({
        scheme: _qGet(url,"scheme",false),
        host: _qGet(url,"host",false),
        port: _qGet(url,"port",false)
      }));
    case "file":
      // The spec says:
      // > Unfortunate as it is, this is left as an exercise to the reader. When in doubt, return a new opaque origin.
      // Browsers tested so far:
      // - Chrome says "file://", but treats file: URLs as cross-origin for most (all?) purposes; see e.g.
      //   https://bugs.chromium.org/p/chromium/issues/detail?id=37586
      // - Firefox says "null", but treats file: URLs as same-origin sometimes based on directory stuff; see
      //   https://developer.mozilla.org/en-US/docs/Archive/Misc_top_level/Same-origin_policy_for_file:_URIs
      return "null";
    default:
      // serializing an opaque origin returns "null"
      return "null";
  }
};

function basicURLParse(input, options = _qObject({}), validationErrors = null) {
  const usm = new (URLStateMachine)(input,_qGet(options,"baseURL",false),_qGet(options,"encoding",false),_qGet(options,"url",false),_qGet(options,"stateOverride",false),validationErrors);
  if (_qGet(usm,"failure",false)) {
    return null;
  }

  return _qGet(usm,"url",false);
}

_qGet(module,"exports",false).basicURLParse = function (input, options = _qObject({})) {
  return basicURLParse(input, options);
};

_qGet(module,"exports",false).setTheUsername = function (url, username) {
  url.username = utf8PercentEncodeString(username, isUserinfoPercentEncode);
};

_qGet(module,"exports",false).setThePassword = function (url, password) {
  url.password = utf8PercentEncodeString(password, isUserinfoPercentEncode);
};

_qGet(module,"exports",false).serializeHost = serializeHost;

_qGet(module,"exports",false).cannotHaveAUsernamePasswordPort = cannotHaveAUsernamePasswordPort;

_qGet(module,"exports",false).hasAnOpaquePath = hasAnOpaquePath;

_qGet(module,"exports",false).serializeInteger = function (integer) {
  return String(integer);
};

_qGet(module,"exports",false).parseURL = function (input, options = _qObject({})) {
  // We don't handle blobs, so this just delegates:
  return _qMember(_qGet(module,"exports",false),"basicURLParse",false)(input,_qObject({
    baseURL: _qGet(options,"baseURL",false),
    encoding: _qGet(options,"encoding",false)
  }));
};

_qGet(module,"exports",false).parseURLWithValidationErrors = function (input, options = _qObject({})) {
  const validationErrors = _qArray([]);

  // We don't handle blobs, so this just delegates:
  const url = basicURLParse(input, _qObject({
    baseURL: _qGet(options,"baseURL",false),
    encoding: _qGet(options,"encoding",false)
  }), validationErrors);

  return _qObject({ url, validationErrors });
};

if(exports.implementation)setProto(exports.implementation.prototype,null);
setProto(URLStateMachine.prototype,null);

};
factories["@exodus/bytes/encoding.js"]=function(require,module,exports){
const {Object,Array,String,Number,Boolean,Math,Reflect,RegExp,Set,Map,WeakMap,WeakSet,Symbol,Uint8Array,ArrayBuffer,SharedArrayBuffer,DataView,TypeError,RangeError,Error,TextEncoder,TextDecoder,Promise,parseInt,isNaN}=globals;
// Legacy encodings are not part of the selected public UTF-8 URL surface.

if(exports.implementation)setProto(exports.implementation.prototype,null);

};
factories["@exodus/bytes/whatwg.js"]=function(require,module,exports){
const {Object,Array,String,Number,Boolean,Math,Reflect,RegExp,Set,Map,WeakMap,WeakSet,Symbol,Uint8Array,ArrayBuffer,SharedArrayBuffer,DataView,TypeError,RangeError,Error,TextEncoder,TextDecoder,Promise,parseInt,isNaN}=globals;
const percent=require("whatwg-url/lib/percent-encoding.js");
const needsUTF8Encoding = _qRegex(/[^\x21-\x7E]/);
exports.percentEncodeAfterEncoding = (encoding, input, set) => {
  if (encoding !== "utf-8") throw new (TypeError)("Private URL encoding is UTF-8 only");
  if (_qMember(needsUTF8Encoding,"exec",false)(input) === null) {
    let needsEscaping = false;
    for (const char of _qIterable(set)) {
      if (_qMember(input,"includes",false)(char)) {
        needsEscaping = true;
        break;
      }
    }
    if (!needsEscaping) return input;
  }
  return _qMember(percent,"utf8PercentEncodeString",false)(input,c => c <= 31 || c > 126 || _qMember(set,"includes",false)(_qMember(String,"fromCodePoint",false)(c)));
};
if(exports.implementation)setProto(exports.implementation.prototype,null);

};
factories["whatwg-url/lib/percent-encoding.js"]=function(require,module,exports){
const {Object,Array,String,Number,Boolean,Math,Reflect,RegExp,Set,Map,WeakMap,WeakSet,Symbol,Uint8Array,ArrayBuffer,SharedArrayBuffer,DataView,TypeError,RangeError,Error,TextEncoder,TextDecoder,Promise,parseInt,isNaN}=globals;
"use strict";
const { isASCIIHex } = require("./infra");
const { utf8Encode } = require("./encoding");

function p(char) {
  return _qMember(char,"codePointAt",false)(0);
}

// https://url.spec.whatwg.org/#percent-encode
function percentEncode(c) {
  let hex = _qMember(_qMember(c,"toString",false)(16),"toUpperCase",false)();
  if (_qGet(hex,"length",false) === 1) {
    hex = `0${hex}`;
  }

  return `%${hex}`;
}

// https://url.spec.whatwg.org/#percent-decode
function percentDecodeBytes(input) {
  const output = _qView(new (Uint8Array)(_qGet(input,"byteLength",false)));
  let outputIndex = 0;
  for (let i = 0; i < _qGet(input,"byteLength",false); ++i) {
    const byte = _qGet(input,i,false);
    if (byte !== 0x25) {
      output[outputIndex++] = byte;
    } else if (byte === 0x25 && (!isASCIIHex(_qGet(input,i + 1,false)) || !isASCIIHex(_qGet(input,i + 2,false)))) {
      output[outputIndex++] = byte;
    } else {
      const bytePoint = parseInt(_qMember(String,"fromCodePoint",false)(_qGet(input,i + 1,false),_qGet(input,i + 2,false)), 16);
      output[outputIndex++] = bytePoint;
      i += 2;
    }
  }

  return _qMember(output,"slice",false)(0,outputIndex);
}

// https://url.spec.whatwg.org/#string-percent-decode
function percentDecodeString(input) {
  const bytes = utf8Encode(input);
  return percentDecodeBytes(bytes);
}

// https://url.spec.whatwg.org/#c0-control-percent-encode-set
function isC0ControlPercentEncode(c) {
  return c <= 0x1F || c > 0x7E;
}

// https://url.spec.whatwg.org/#fragment-percent-encode-set
const extraFragmentPercentEncodeSet = new (Set)(_qArray([p(" "), p("\""), p("<"), p(">"), p("`")]));
function isFragmentPercentEncode(c) {
  return isC0ControlPercentEncode(c) || _qMember(extraFragmentPercentEncodeSet,"has",false)(c);
}

// https://url.spec.whatwg.org/#query-percent-encode-set
const extraQueryPercentEncodeSet = new (Set)(_qArray([p(" "), p("\""), p("#"), p("<"), p(">")]));
const extraQueryPercentEncodeChars = _qMember(String,"fromCodePoint",false)(..._qIterable(_qMember(_qArray([..._qIterable(extraQueryPercentEncodeSet)]),"sort",false)()));
function isQueryPercentEncode(c) {
  return isC0ControlPercentEncode(c) || _qMember(extraQueryPercentEncodeSet,"has",false)(c);
}

// https://url.spec.whatwg.org/#special-query-percent-encode-set
const extraSpecialQueryPercentEncodeSet = new (Set)(_qArray([..._qIterable(extraQueryPercentEncodeSet), p("'")]));
const extraSpecialQueryPercentEncodeChars = _qMember(String,"fromCodePoint",false)(..._qIterable(_qMember(_qArray([..._qIterable(extraSpecialQueryPercentEncodeSet)]),"sort",false)()));
function isSpecialQueryPercentEncode(c) {
  return isC0ControlPercentEncode(c) || _qMember(extraSpecialQueryPercentEncodeSet,"has",false)(c);
}

// https://url.spec.whatwg.org/#path-percent-encode-set
const extraPathPercentEncodeSet = new (Set)(_qArray([p("?"), p("`"), p("{"), p("}"), p("^")]));
function isPathPercentEncode(c) {
  return isQueryPercentEncode(c) || _qMember(extraPathPercentEncodeSet,"has",false)(c);
}

// https://url.spec.whatwg.org/#userinfo-percent-encode-set
const extraUserinfoPercentEncodeSet =
  new (Set)(_qArray([p("/"), p(":"), p(";"), p("="), p("@"), p("["), p("\\"), p("]"), p("|")]));
function isUserinfoPercentEncode(c) {
  return isPathPercentEncode(c) || _qMember(extraUserinfoPercentEncodeSet,"has",false)(c);
}

// https://url.spec.whatwg.org/#component-percent-encode-set
const extraComponentPercentEncodeSet = new (Set)(_qArray([p("$"), p("%"), p("&"), p("+"), p(",")]));
function isComponentPercentEncode(c) {
  return isUserinfoPercentEncode(c) || _qMember(extraComponentPercentEncodeSet,"has",false)(c);
}

// https://url.spec.whatwg.org/#application-x-www-form-urlencoded-percent-encode-set
const extraURLEncodedPercentEncodeSet = new (Set)(_qArray([p("!"), p("'"), p("("), p(")"), p("~")]));
function isURLEncodedPercentEncode(c) {
  return isComponentPercentEncode(c) || _qMember(extraURLEncodedPercentEncodeSet,"has",false)(c);
}

// https://url.spec.whatwg.org/#code-point-percent-encode-after-encoding
// https://url.spec.whatwg.org/#utf-8-percent-encode
// Assuming encoding is always utf-8 allows us to trim one of the logic branches. TODO: support encoding.
// The "-Internal" variant here has code points as JS strings. The external version used by other files has code points
// as JS numbers, like the rest of the codebase.
function utf8PercentEncodeCodePointInternal(codePoint, percentEncodePredicate) {
  const bytes = utf8Encode(codePoint);
  let output = "";
  for (const byte of _qIterable(bytes)) {
    // Our percentEncodePredicate operates on bytes, not code points, so this is slightly different from the spec.
    if (!percentEncodePredicate(byte)) {
      output += _qMember(String,"fromCharCode",false)(byte);
    } else {
      output += percentEncode(byte);
    }
  }

  return output;
}

function utf8PercentEncodeCodePoint(codePoint, percentEncodePredicate) {
  return utf8PercentEncodeCodePointInternal(_qMember(String,"fromCodePoint",false)(codePoint), percentEncodePredicate);
}

// https://url.spec.whatwg.org/#string-percent-encode-after-encoding
// https://url.spec.whatwg.org/#string-utf-8-percent-encode
function utf8PercentEncodeString(input, percentEncodePredicate, spaceAsPlus = false) {
  let output = "";
  for (const codePoint of _qIterable(input)) {
    if (spaceAsPlus && codePoint === " ") {
      output += "+";
    } else {
      output += utf8PercentEncodeCodePointInternal(codePoint, percentEncodePredicate);
    }
  }
  return output;
}

module.exports = _qObject({
  isC0ControlPercentEncode,
  isFragmentPercentEncode,
  isQueryPercentEncode,
  isSpecialQueryPercentEncode,
  isPathPercentEncode,
  isUserinfoPercentEncode,
  isURLEncodedPercentEncode,
  extraQueryPercentEncodeChars,
  extraSpecialQueryPercentEncodeChars,
  percentDecodeString,
  percentDecodeBytes,
  utf8PercentEncodeString,
  utf8PercentEncodeCodePoint
});

if(exports.implementation)setProto(exports.implementation.prototype,null);

};
factories["whatwg-url/lib/infra.js"]=function(require,module,exports){
const {Object,Array,String,Number,Boolean,Math,Reflect,RegExp,Set,Map,WeakMap,WeakSet,Symbol,Uint8Array,ArrayBuffer,SharedArrayBuffer,DataView,TypeError,RangeError,Error,TextEncoder,TextDecoder,Promise,parseInt,isNaN}=globals;
"use strict";

// Note that we take code points as JS numbers, not JS strings.

function isASCIIDigit(c) {
  return c >= 0x30 && c <= 0x39;
}

function isASCIIAlpha(c) {
  return (c >= 0x41 && c <= 0x5A) || (c >= 0x61 && c <= 0x7A);
}

function isASCIIAlphanumeric(c) {
  return isASCIIAlpha(c) || isASCIIDigit(c);
}

function isASCIIHex(c) {
  return isASCIIDigit(c) || (c >= 0x41 && c <= 0x46) || (c >= 0x61 && c <= 0x66);
}

function isASCIIString(string) {
  return !_qMember(_qRegex(/[^\u0000-\u007F]/u),"test",false)(string);
}

function isNoncharacter(c) {
  return (c >= 0xFDD0 && c <= 0xFDEF) || (c & 0xFFFE) === 0xFFFE;
}

module.exports = _qObject({
  isASCIIDigit,
  isASCIIAlpha,
  isASCIIAlphanumeric,
  isASCIIHex,
  isASCIIString,
  isNoncharacter
});

if(exports.implementation)setProto(exports.implementation.prototype,null);

};
factories["whatwg-url/lib/encoding.js"]=function(require,module,exports){
const {Object,Array,String,Number,Boolean,Math,Reflect,RegExp,Set,Map,WeakMap,WeakSet,Symbol,Uint8Array,ArrayBuffer,SharedArrayBuffer,DataView,TypeError,RangeError,Error,TextEncoder,TextDecoder,Promise,parseInt,isNaN}=globals;
"use strict";
const utf8Encoder = new (TextEncoder)();
const utf8Decoder = new (TextDecoder)("utf-8",_qObject({ ignoreBOM: true }));

function utf8Encode(string) {
  if (!useModuleScratch()) return _qMember(utf8Encoder,"encode",false)(string);
  const scratch = _qView(new (Uint8Array)(_qGet(string,"length",false) * 3));
  const { written } = _qMember(utf8Encoder,"encodeInto",false)(string,scratch);
  return _qMember(scratch,"subarray",false)(0,written);
}

function utf8DecodeWithoutBOM(bytes) {
  return _qMember(utf8Decoder,"decode",false)(bytes);
}

module.exports = _qObject({
  utf8Encode,
  utf8DecodeWithoutBOM
});

if(exports.implementation)setProto(exports.implementation.prototype,null);

};
factories["whatwg-url/lib/url-miscellaneous.js"]=function(require,module,exports){
const {Object,Array,String,Number,Boolean,Math,Reflect,RegExp,Set,Map,WeakMap,WeakSet,Symbol,Uint8Array,ArrayBuffer,SharedArrayBuffer,DataView,TypeError,RangeError,Error,TextEncoder,TextDecoder,Promise,parseInt,isNaN}=globals;
"use strict";

const tr46 = require("tr46");

const infra = require("./infra");

function p(char) {
  return _qMember(char,"codePointAt",false)(0);
}

const failure = Symbol("failure");

const specialSchemes = new (Map)(_qArray([
  _qArray(["ftp", 21]),
  _qArray(["file", null]),
  _qArray(["http", 80]),
  _qArray(["https", 443]),
  _qArray(["ws", 80]),
  _qArray(["wss", 443])
]));

const urlCodePoints = new (Set)(_qArray([
  p("!"), p("$"), p("&"), p("'"), p("("), p(")"), p("*"), p("+"), p(","), p("-"), p("."), p("/"),
  p(":"), p(";"), p("="), p("?"), p("@"), p("_"), p("~")
]));

const forbiddenHostCodePoints = new (Set)(_qArray([
  0x00, 0x09, 0x0A, 0x0D, 0x20, p("#"), p("/"), p(":"), p("<"), p(">"), p("?"), p("@"), p("["),
  p("\\"), p("]"), p("^"), p("|")
]));

function isURLCodePoint(c) {
  return _qMember(infra,"isASCIIAlphanumeric",false)(c) ||
    _qMember(urlCodePoints,"has",false)(c) ||
    (c >= 0xA0 && c <= 0x10FFFD && (c < 0xD800 || c > 0xDFFF) && !_qMember(infra,"isNoncharacter",false)(c));
}

function isInvalidURLCodePoint(c) {
  return !isURLCodePoint(c) && c !== p("%");
}

function isPercentEncodedByteAt(input, index) {
  return index + 2 < _qGet(input,"length",false) &&
    _qGet(input,index,false) === "%" &&
    _qMember(infra,"isASCIIHex",false)(_qMember(input,"charCodeAt",false)(index + 1)) &&
    _qMember(infra,"isASCIIHex",false)(_qMember(input,"charCodeAt",false)(index + 2));
}

function containsPercentEncodedByte(input) {
  return _qMember(_qRegex(/%[0-9A-Fa-f]{2}/u),"test",false)(input);
}

function containsForbiddenHostCodePoint(string) {
  return _qMember(_qArray([..._qIterable(string)]),"some",false)(c => _qMember(forbiddenHostCodePoints,"has",false)(_qMember(c,"codePointAt",false)(0)));
}

function containsForbiddenDomainCodePoint(string) {
  return _qMember(_qArray([..._qIterable(string)]),"some",false)(c => {
    const cp = _qMember(c,"codePointAt",false)(0);
    return _qMember(forbiddenHostCodePoints,"has",false)(cp) || (cp >= 0x00 && cp <= 0x1F) || cp === p("%") || cp === 0x7F;
  });
}

function domainParserToASCII(domain, beStrict) {
  return _qMember(tr46,"toASCII",false)(domain,_qObject({
    checkHyphens: beStrict,
    checkBidi: true,
    checkJoiners: true,
    useSTD3ASCIIRules: beStrict,
    transitionalProcessing: false,
    verifyDNSLength: beStrict,
    ignoreInvalidPunycode: false
  }));
}

function parseIPv4Number(input, validationErrors = null) {
  if (input === "") {
    return failure;
  }

  let validationErrorSeen = false;
  let R = 10;

  if (_qGet(input,"length",false) >= 2 && _qMember(input,"charAt",false)(0) === "0" && _qMember(_qMember(input,"charAt",false)(1),"toLowerCase",false)() === "x") {
    validationErrorSeen = true;
    input = _qMember(input,"substring",false)(2);
    R = 16;
  } else if (_qGet(input,"length",false) >= 2 && _qMember(input,"charAt",false)(0) === "0") {
    validationErrorSeen = true;
    input = _qMember(input,"substring",false)(1);
    R = 8;
  }

  if (input === "") {
    _qMember(validationErrors,"push",true)?.("IPv4-non-decimal-part");
    return 0;
  }

  let regex = _qRegex(/[^0-7]/u);
  if (R === 10) {
    regex = _qRegex(/[^0-9]/u);
  }
  if (R === 16) {
    regex = _qRegex(/[^0-9A-Fa-f]/u);
  }

  if (_qMember(regex,"test",false)(input)) {
    return failure;
  }

  if (validationErrorSeen) {
    _qMember(validationErrors,"push",true)?.("IPv4-non-decimal-part");
  }

  return parseInt(input, R);
}

function endsInANumber(input) {
  const parts = _qMember(input,"split",false)(".");
  if (_qGet(parts,_qGet(parts,"length",false) - 1,false) === "") {
    if (_qGet(parts,"length",false) === 1) {
      return false;
    }
    _qMember(parts,"pop",false)();
  }

  const last = _qGet(parts,_qGet(parts,"length",false) - 1,false);
  if (_qMember(_qRegex(/^[0-9]+$/u),"test",false)(last)) {
    return true;
  }

  if (parseIPv4Number(last) !== failure) {
    return true;
  }

  return false;
}

function domainParser(domain, validationErrors = null, beStrict = false) {
  // A domain-to-ASCII validation error is reported whenever the strict Unicode ToASCII (CheckHyphens,
  // UseSTD3ASCIIRules, and VerifyDnsLength all true) fails, even when the relaxed parameters used
  // for non-strict parsing succeed. This step does not itself fail the algorithm.
  //
  // Spec divergence (performance): the URL Standard runs this strict pass unconditionally, but when
  // beStrict is false its only effect is that validation error, so we skip it when we are neither
  // being strict nor collecting validation errors.
  if (beStrict || validationErrors) {
    const strictResult = domainParserToASCII(domain, true);
    if (strictResult === null) {
      _qMember(validationErrors,"push",true)?.("domain-to-ASCII");
    }

    if (beStrict) {
      return strictResult === null ? failure : strictResult;
    }
  }

  let result;
  if (_qMember(infra,"isASCIIString",false)(domain)) {
    // For web compatibility an ASCII domain is returned lowercased regardless of ToASCII's outcome.
    result = _qMember(domain,"toLowerCase",false)();
  } else {
    result = domainParserToASCII(domain, false);
    if (result === null) {
      return failure;
    }
  }

  if (result === "") {
    return failure;
  }
  if (containsForbiddenDomainCodePoint(result)) {
    return failure;
  }

  return result;
}

function isSpecialScheme(scheme) {
  return _qMember(specialSchemes,"has",false)(_qMember(scheme,"toLowerCase",false)());
}

function isSpecialSchemeExceptFile(scheme) {
  return isSpecialScheme(scheme) && _qMember(scheme,"toLowerCase",false)() !== "file";
}

function defaultPort(scheme) {
  return _qMember(specialSchemes,"get",false)(_qMember(scheme,"toLowerCase",false)());
}

function isWindowsDriveLetterCodePoints(cp1, cp2) {
  return _qMember(infra,"isASCIIAlpha",false)(cp1) && (cp2 === p(":") || cp2 === p("|"));
}

function isWindowsDriveLetterString(string) {
  return _qGet(string,"length",false) === 2 && _qMember(infra,"isASCIIAlpha",false)(_qMember(string,"codePointAt",false)(0)) && (_qGet(string,1,false) === ":" || _qGet(string,1,false) === "|");
}

function isNormalizedWindowsDriveLetterString(string) {
  return _qGet(string,"length",false) === 2 && _qMember(infra,"isASCIIAlpha",false)(_qMember(string,"codePointAt",false)(0)) && _qGet(string,1,false) === ":";
}

module.exports = _qObject({
  containsForbiddenHostCodePoint,
  containsPercentEncodedByte,
  defaultPort,
  domainParser,
  endsInANumber,
  failure,
  forbiddenHostCodePoints,
  isInvalidURLCodePoint,
  isNormalizedWindowsDriveLetterString,
  isPercentEncodedByteAt,
  parseIPv4Number,
  isSpecialScheme,
  isSpecialSchemeExceptFile,
  isURLCodePoint,
  isWindowsDriveLetterCodePoints,
  isWindowsDriveLetterString,
  p
});

if(exports.implementation)setProto(exports.implementation.prototype,null);

};
factories["tr46/index.js"]=function(require,module,exports){
const {Object,Array,String,Number,Boolean,Math,Reflect,RegExp,Set,Map,WeakMap,WeakSet,Symbol,Uint8Array,ArrayBuffer,SharedArrayBuffer,DataView,TypeError,RangeError,Error,TextEncoder,TextDecoder,Promise,parseInt,isNaN}=globals;
"use strict";

const punycode = require("punycode/");
const regexes = require("./lib/regexes.js");
const mappingTable = require("./lib/mappingTable.json");
const { STATUS_MAPPING } = require("./lib/statusMapping.js");

function containsNonASCII(str) {
  return _qMember(_qRegex(/[^\x00-\x7F]/u),"test",false)(str);
}

function findStatus(val) {
  let start = 0;
  let end = _qGet(mappingTable,"length",false) - 1;

  while (start <= end) {
    const mid = _qMember(Math,"floor",false)((start + end) / 2);

    const target = _qGet(mappingTable,mid,false);
    const min = _qMember(Array,"isArray",false)(_qGet(target,0,false)) ? _qGet(_qGet(target,0,false),0,false) : _qGet(target,0,false);
    const max = _qMember(Array,"isArray",false)(_qGet(target,0,false)) ? _qGet(_qGet(target,0,false),1,false) : _qGet(target,0,false);

    if (min <= val && max >= val) {
      return _qMember(target,"slice",false)(1);
    } else if (min > val) {
      end = mid - 1;
    } else {
      start = mid + 1;
    }
  }

  return null;
}

function mapChars(domainName, { transitionalProcessing }) {
  let processed = "";

  for (const ch of _qIterable(domainName)) {
    const [status, mapping] = findStatus(_qMember(ch,"codePointAt",false)(0));

    switch (status) {
      case _qGet(STATUS_MAPPING,"disallowed",false):
        processed += ch;
        break;
      case _qGet(STATUS_MAPPING,"ignored",false):
        break;
      case _qGet(STATUS_MAPPING,"mapped",false):
        if (transitionalProcessing && ch === "ẞ") {
          processed += "ss";
        } else {
          processed += mapping;
        }
        break;
      case _qGet(STATUS_MAPPING,"deviation",false):
        if (transitionalProcessing) {
          processed += mapping;
        } else {
          processed += ch;
        }
        break;
      case _qGet(STATUS_MAPPING,"valid",false):
        processed += ch;
        break;
    }
  }

  return processed;
}

function validateLabel(label, {
  checkHyphens,
  checkBidi,
  checkJoiners,
  transitionalProcessing,
  useSTD3ASCIIRules,
  isBidi
}) {
  // "must be satisfied for a non-empty label"
  if (_qGet(label,"length",false) === 0) {
    return true;
  }

  // "1. The label must be in Unicode Normalization Form NFC."
  if (_qMember(label,"normalize",false)("NFC") !== label) {
    return false;
  }

  const codePoints = _qMember(Array,"from",false)(label);

  // "2. If CheckHyphens, the label must not contain a U+002D HYPHEN-MINUS character in both the
  // third and fourth positions."
  //
  // "3. If CheckHyphens, the label must neither begin nor end with a U+002D HYPHEN-MINUS character."
  if (checkHyphens) {
    if ((_qGet(codePoints,2,false) === "-" && _qGet(codePoints,3,false) === "-") ||
        (_qMember(label,"startsWith",false)("-") || _qMember(label,"endsWith",false)("-"))) {
      return false;
    }
  }

  // "4. If not CheckHyphens, the label must not begin with “xn--”."
  if (!checkHyphens) {
    if (_qMember(label,"startsWith",false)("xn--")) {
      return false;
    }
  }

  // "5. The label must not contain a U+002E ( . ) FULL STOP."
  if (_qMember(label,"includes",false)(".")) {
    return false;
  }

  // "6. The label must not begin with a combining mark, that is: General_Category=Mark."
  if (_qMember(_qGet(regexes,"combiningMarks",false),"test",false)(_qGet(codePoints,0,false))) {
    return false;
  }

  // "7. Each code point in the label must only have certain Status values according to Section 5"
  for (const ch of _qIterable(codePoints)) {
    const codePoint = _qMember(ch,"codePointAt",false)(0);
    const [status] = findStatus(codePoint);
    if (transitionalProcessing) {
      // "For Transitional Processing (deprecated), each value must be valid."
      if (status !== _qGet(STATUS_MAPPING,"valid",false)) {
        return false;
      }
    } else if (status !== _qGet(STATUS_MAPPING,"valid",false) && status !== _qGet(STATUS_MAPPING,"deviation",false)) {
      // "For Nontransitional Processing, each value must be either valid or deviation."
      return false;
    }
    // "In addition, if UseSTD3ASCIIRules=true and the code point is an ASCII code point (U+0000..U+007F), then it must
    // be a lowercase letter (a-z), a digit (0-9), or a hyphen-minus (U+002D). (Note: This excludes uppercase ASCII
    // A-Z which are mapped in UTS #46 and disallowed in IDNA2008.)"
    if (useSTD3ASCIIRules && codePoint <= 0x7F) {
      if (!_qMember(_qRegex(/^(?:[a-z]|[0-9]|-)$/u),"test",false)(ch)) {
        return false;
      }
    }
  }

  // "8. If CheckJoiners, the label must satisify the ContextJ rules"
  // https://tools.ietf.org/html/rfc5892#appendix-A
  if (checkJoiners) {
    let last = 0;
    for (const [i, ch] of _qIterable(_qMember(codePoints,"entries",false)())) {
      if (ch === "\u200C" || ch === "\u200D") {
        if (i > 0) {
          if (_qMember(_qGet(regexes,"combiningClassVirama",false),"test",false)(_qGet(codePoints,i - 1,false))) {
            continue;
          }
          if (ch === "\u200C") {
            // TODO: make this more efficient
            const next = _qMember(codePoints,"indexOf",false)("\u200C",i + 1);
            const test = next < 0 ? _qMember(codePoints,"slice",false)(last) : _qMember(codePoints,"slice",false)(last,next);
            if (_qMember(_qGet(regexes,"validZWNJ",false),"test",false)(_qMember(test,"join",false)(""))) {
              last = i + 1;
              continue;
            }
          }
        }
        return false;
      }
    }
  }

  // "9. If CheckBidi, and if the domain name is a Bidi domain name, then the label must satisfy..."
  // https://tools.ietf.org/html/rfc5893#section-2
  if (checkBidi && isBidi) {
    let rtl;

    // 1
    if (_qMember(_qGet(regexes,"bidiS1LTR",false),"test",false)(_qGet(codePoints,0,false))) {
      rtl = false;
    } else if (_qMember(_qGet(regexes,"bidiS1RTL",false),"test",false)(_qGet(codePoints,0,false))) {
      rtl = true;
    } else {
      return false;
    }

    if (rtl) {
      // 2-4
      if (!_qMember(_qGet(regexes,"bidiS2",false),"test",false)(label) ||
          !_qMember(_qGet(regexes,"bidiS3",false),"test",false)(label) ||
          (_qMember(_qGet(regexes,"bidiS4EN",false),"test",false)(label) && _qMember(_qGet(regexes,"bidiS4AN",false),"test",false)(label))) {
        return false;
      }
    } else if (!_qMember(_qGet(regexes,"bidiS5",false),"test",false)(label) ||
               !_qMember(_qGet(regexes,"bidiS6",false),"test",false)(label)) { // 5-6
      return false;
    }
  }

  return true;
}

function isBidiDomain(labels) {
  const domain = _qMember(_qMember(labels,"map",false)(label => {
    if (_qMember(label,"startsWith",false)("xn--")) {
      try {
        return _qMember(punycode,"decode",false)(_qMember(label,"substring",false)(4));
      } catch {
        return "";
      }
    }
    return label;
  }),"join",false)(".");
  return _qMember(_qGet(regexes,"bidiDomain",false),"test",false)(domain);
}

function processing(domainName, options) {
  // 1. Map.
  let string = mapChars(domainName, options);

  // 2. Normalize.
  string = _qMember(string,"normalize",false)("NFC");

  // 3. Break.
  const labels = _qMember(string,"split",false)(".");
  const isBidi = isBidiDomain(labels);

  // 4. Convert/Validate.
  let error = false;
  for (const [i, origLabel] of _qIterable(_qMember(labels,"entries",false)())) {
    let label = origLabel;
    let transitionalProcessingForThisLabel = _qGet(options,"transitionalProcessing",false);
    if (_qMember(label,"startsWith",false)("xn--")) {
      if (containsNonASCII(label)) {
        error = true;
        continue;
      }

      try {
        label = _qMember(punycode,"decode",false)(_qMember(label,"substring",false)(4));
      } catch {
        if (!_qGet(options,"ignoreInvalidPunycode",false)) {
          error = true;
          continue;
        }
      }
      labels[i] = label;

      if (label === "" || !containsNonASCII(label)) {
        error = true;
      }

      transitionalProcessingForThisLabel = false;
    }

    // No need to validate if we already know there is an error.
    if (error) {
      continue;
    }
    const validation = validateLabel(label, _qObject({
      ..._qIterable(options),
      transitionalProcessing: transitionalProcessingForThisLabel,
      isBidi
    }));
    if (!validation) {
      error = true;
    }
  }

  return _qObject({
    string: _qMember(labels,"join",false)("."),
    error
  });
}

function toASCII(domainName, {
  checkHyphens,
  checkBidi,
  checkJoiners,
  useSTD3ASCIIRules,
  verifyDNSLength,
  transitionalProcessing,
  ignoreInvalidPunycode
} = _qObject({})) {
  const result = processing(domainName, _qObject({
    checkHyphens,
    checkBidi,
    checkJoiners,
    useSTD3ASCIIRules,
    transitionalProcessing,
    ignoreInvalidPunycode
  }));
  let labels = _qMember(_qGet(result,"string",false),"split",false)(".");
  labels = _qMember(labels,"map",false)(l => {
    if (containsNonASCII(l)) {
      try {
        return `xn--${_qMember(punycode,"encode",false)(l)}`;
      } catch {
        result.error = true;
      }
    }
    return l;
  });

  if (verifyDNSLength) {
    const total = _qGet(_qMember(labels,"join",false)("."),"length",false);
    if (total > 253 || total === 0) {
      result.error = true;
    }

    for (let i = 0; i < _qGet(labels,"length",false); ++i) {
      if (_qGet(_qGet(labels,i,false),"length",false) > 63 || _qGet(_qGet(labels,i,false),"length",false) === 0) {
        result.error = true;
        break;
      }
    }
  }

  if (_qGet(result,"error",false)) {
    return null;
  }
  return _qMember(labels,"join",false)(".");
}

function toUnicode(domainName, {
  checkHyphens,
  checkBidi,
  checkJoiners,
  useSTD3ASCIIRules,
  transitionalProcessing,
  ignoreInvalidPunycode
} = _qObject({})) {
  const result = processing(domainName, _qObject({
    checkHyphens,
    checkBidi,
    checkJoiners,
    useSTD3ASCIIRules,
    transitionalProcessing,
    ignoreInvalidPunycode
  }));

  return _qObject({
    domain: _qGet(result,"string",false),
    error: _qGet(result,"error",false)
  });
}

module.exports = _qObject({
  toASCII,
  toUnicode
});

if(exports.implementation)setProto(exports.implementation.prototype,null);

};
factories["punycode/punycode.js"]=function(require,module,exports){
const {Object,Array,String,Number,Boolean,Math,Reflect,RegExp,Set,Map,WeakMap,WeakSet,Symbol,Uint8Array,ArrayBuffer,SharedArrayBuffer,DataView,TypeError,RangeError,Error,TextEncoder,TextDecoder,Promise,parseInt,isNaN}=globals;
'use strict';

/** Highest positive signed 32-bit float value */
const maxInt = 2147483647; // aka. 0x7FFFFFFF or 2^31-1

/** Bootstring parameters */
const base = 36;
const tMin = 1;
const tMax = 26;
const skew = 38;
const damp = 700;
const initialBias = 72;
const initialN = 128; // 0x80
const delimiter = '-'; // '\x2D'

/** Regular expressions */
const regexPunycode = _qRegex(/^xn--/);
const regexNonASCII = _qRegex(/[^\0-\x7F]/); // Note: U+007F DEL is excluded too.
const regexSeparators = _qRegex(/[\x2E\u3002\uFF0E\uFF61]/g); // RFC 3490 separators

/** Error messages */
const errors = _qObject({
	'overflow': 'Overflow: input needs wider integers to process',
	'not-basic': 'Illegal input >= 0x80 (not a basic code point)',
	'invalid-input': 'Invalid input'
});

/** Convenience shortcuts */
const baseMinusTMin = base - tMin;
const floor = _qGet(Math,"floor",false);
const stringFromCharCode = _qGet(String,"fromCharCode",false);

/*--------------------------------------------------------------------------*/

/**
 * A generic error utility function.
 * @private
 * @param {String} type The error type.
 * @returns {Error} Throws a `RangeError` with the applicable error message.
 */
function error(type) {
	throw new (RangeError)(_qGet(errors,type,false));
}

/**
 * A generic `Array#map` utility function.
 * @private
 * @param {Array} array The array to iterate over.
 * @param {Function} callback The function that gets called for every array
 * item.
 * @returns {Array} A new array of values returned by the callback function.
 */
function map(array, callback) {
	const result = _qArray([]);
	let length = _qGet(array,"length",false);
	while (length--) {
		result[length] = callback(_qGet(array,length,false));
	}
	return result;
}

/**
 * A simple `Array#map`-like wrapper to work with domain name strings or email
 * addresses.
 * @private
 * @param {String} domain The domain name or email address.
 * @param {Function} callback The function that gets called for every
 * character.
 * @returns {String} A new string of characters returned by the callback
 * function.
 */
function mapDomain(domain, callback) {
	const parts = _qMember(domain,"split",false)('@');
	let result = '';
	if (_qGet(parts,"length",false) > 1) {
		// In email addresses, only the domain name should be punycoded. Leave
		// the local part (i.e. everything up to `@`) intact.
		result = _qGet(parts,0,false) + '@';
		domain = _qGet(parts,1,false);
	}
	// Avoid `split(regex)` for IE8 compatibility. See #17.
	domain = _qMember(domain,"replace",false)(regexSeparators,'\x2E');
	const labels = _qMember(domain,"split",false)('.');
	const encoded = _qMember(map(labels, callback),"join",false)('.');
	return result + encoded;
}

/**
 * Creates an array containing the numeric code points of each Unicode
 * character in the string. While JavaScript uses UCS-2 internally,
 * this function will convert a pair of surrogate halves (each of which
 * UCS-2 exposes as separate characters) into a single code point,
 * matching UTF-16.
 * @see `punycode.ucs2.encode`
 * @see <https://mathiasbynens.be/notes/javascript-encoding>
 * @memberOf punycode.ucs2
 * @name decode
 * @param {String} string The Unicode input string (UCS-2).
 * @returns {Array} The new array of code points.
 */
function ucs2decode(string) {
	const output = _qArray([]);
	let counter = 0;
	const length = _qGet(string,"length",false);
	while (counter < length) {
		const value = _qMember(string,"charCodeAt",false)(counter++);
		if (value >= 0xD800 && value <= 0xDBFF && counter < length) {
			// It's a high surrogate, and there is a next character.
			const extra = _qMember(string,"charCodeAt",false)(counter++);
			if ((extra & 0xFC00) == 0xDC00) { // Low surrogate.
				_qMember(output,"push",false)(((value & 0x3FF) << 10) + (extra & 0x3FF) + 0x10000);
			} else {
				// It's an unmatched surrogate; only append this code unit, in case the
				// next code unit is the high surrogate of a surrogate pair.
				_qMember(output,"push",false)(value);
				counter--;
			}
		} else {
			_qMember(output,"push",false)(value);
		}
	}
	return output;
}

/**
 * Creates a string based on an array of numeric code points.
 * @see `punycode.ucs2.decode`
 * @memberOf punycode.ucs2
 * @name encode
 * @param {Array} codePoints The array of numeric code points.
 * @returns {String} The new Unicode string (UCS-2).
 */
const ucs2encode = codePoints => _qMember(String,"fromCodePoint",false)(..._qIterable(codePoints));

/**
 * Converts a basic code point into a digit/integer.
 * @see `digitToBasic()`
 * @private
 * @param {Number} codePoint The basic numeric code point value.
 * @returns {Number} The numeric value of a basic code point (for use in
 * representing integers) in the range `0` to `base - 1`, or `base` if
 * the code point does not represent a value.
 */
const basicToDigit = function(codePoint) {
	if (codePoint >= 0x30 && codePoint < 0x3A) {
		return 26 + (codePoint - 0x30);
	}
	if (codePoint >= 0x41 && codePoint < 0x5B) {
		return codePoint - 0x41;
	}
	if (codePoint >= 0x61 && codePoint < 0x7B) {
		return codePoint - 0x61;
	}
	return base;
};

/**
 * Converts a digit/integer into a basic code point.
 * @see `basicToDigit()`
 * @private
 * @param {Number} digit The numeric value of a basic code point.
 * @returns {Number} The basic code point whose value (when used for
 * representing integers) is `digit`, which needs to be in the range
 * `0` to `base - 1`. If `flag` is non-zero, the uppercase form is
 * used; else, the lowercase form is used. The behavior is undefined
 * if `flag` is non-zero and `digit` has no uppercase form.
 */
const digitToBasic = function(digit, flag) {
	//  0..25 map to ASCII a..z or A..Z
	// 26..35 map to ASCII 0..9
	return digit + 22 + 75 * (digit < 26) - ((flag != 0) << 5);
};

/**
 * Bias adaptation function as per section 3.4 of RFC 3492.
 * https://tools.ietf.org/html/rfc3492#section-3.4
 * @private
 */
const adapt = function(delta, numPoints, firstTime) {
	let k = 0;
	delta = firstTime ? floor(delta / damp) : delta >> 1;
	delta += floor(delta / numPoints);
	for (/* no initialization */; delta > baseMinusTMin * tMax >> 1; k += base) {
		delta = floor(delta / baseMinusTMin);
	}
	return floor(k + (baseMinusTMin + 1) * delta / (delta + skew));
};

/**
 * Converts a Punycode string of ASCII-only symbols to a string of Unicode
 * symbols.
 * @memberOf punycode
 * @param {String} input The Punycode string of ASCII-only symbols.
 * @returns {String} The resulting string of Unicode symbols.
 */
const decode = function(input) {
	// Don't use UCS-2.
	const output = _qArray([]);
	const inputLength = _qGet(input,"length",false);
	let i = 0;
	let n = initialN;
	let bias = initialBias;

	// Handle the basic code points: let `basic` be the number of input code
	// points before the last delimiter, or `0` if there is none, then copy
	// the first basic code points to the output.

	let basic = _qMember(input,"lastIndexOf",false)(delimiter);
	if (basic < 0) {
		basic = 0;
	}

	for (let j = 0; j < basic; ++j) {
		// if it's not a basic code point
		if (_qMember(input,"charCodeAt",false)(j) >= 0x80) {
			error('not-basic');
		}
		_qMember(output,"push",false)(_qMember(input,"charCodeAt",false)(j));
	}

	// Main decoding loop: start just after the last delimiter if any basic code
	// points were copied; start at the beginning otherwise.

	for (let index = basic > 0 ? basic + 1 : 0; index < inputLength; /* no final expression */) {

		// `index` is the index of the next character to be consumed.
		// Decode a generalized variable-length integer into `delta`,
		// which gets added to `i`. The overflow checking is easier
		// if we increase `i` as we go, then subtract off its starting
		// value at the end to obtain `delta`.
		const oldi = i;
		for (let w = 1, k = base; /* no condition */; k += base) {

			if (index >= inputLength) {
				error('invalid-input');
			}

			const digit = basicToDigit(_qMember(input,"charCodeAt",false)(index++));

			if (digit >= base) {
				error('invalid-input');
			}
			if (digit > floor((maxInt - i) / w)) {
				error('overflow');
			}

			i += digit * w;
			const t = k <= bias ? tMin : (k >= bias + tMax ? tMax : k - bias);

			if (digit < t) {
				break;
			}

			const baseMinusT = base - t;
			if (w > floor(maxInt / baseMinusT)) {
				error('overflow');
			}

			w *= baseMinusT;

		}

		const out = _qGet(output,"length",false) + 1;
		bias = adapt(i - oldi, out, oldi == 0);

		// `i` was supposed to wrap around from `out` to `0`,
		// incrementing `n` each time, so we'll fix that now:
		if (floor(i / out) > maxInt - n) {
			error('overflow');
		}

		n += floor(i / out);
		i %= out;

		// Insert `n` at position `i` of the output.
		_qMember(output,"splice",false)(i++,0,n);

	}

	return _qMember(String,"fromCodePoint",false)(..._qIterable(output));
};

/**
 * Converts a string of Unicode symbols (e.g. a domain name label) to a
 * Punycode string of ASCII-only symbols.
 * @memberOf punycode
 * @param {String} input The string of Unicode symbols.
 * @returns {String} The resulting Punycode string of ASCII-only symbols.
 */
const encode = function(input) {
	const output = _qArray([]);

	// Convert the input in UCS-2 to an array of Unicode code points.
	input = ucs2decode(input);

	// Cache the length.
	const inputLength = _qGet(input,"length",false);

	// Initialize the state.
	let n = initialN;
	let delta = 0;
	let bias = initialBias;

	// Handle the basic code points.
	for (const currentValue of _qIterable(input)) {
		if (currentValue < 0x80) {
			_qMember(output,"push",false)(stringFromCharCode(currentValue));
		}
	}

	const basicLength = _qGet(output,"length",false);
	let handledCPCount = basicLength;

	// `handledCPCount` is the number of code points that have been handled;
	// `basicLength` is the number of basic code points.

	// Finish the basic string with a delimiter unless it's empty.
	if (basicLength) {
		_qMember(output,"push",false)(delimiter);
	}

	// Main encoding loop:
	while (handledCPCount < inputLength) {

		// All non-basic code points < n have been handled already. Find the next
		// larger one:
		let m = maxInt;
		for (const currentValue of _qIterable(input)) {
			if (currentValue >= n && currentValue < m) {
				m = currentValue;
			}
		}

		// Increase `delta` enough to advance the decoder's <n,i> state to <m,0>,
		// but guard against overflow.
		const handledCPCountPlusOne = handledCPCount + 1;
		if (m - n > floor((maxInt - delta) / handledCPCountPlusOne)) {
			error('overflow');
		}

		delta += (m - n) * handledCPCountPlusOne;
		n = m;

		for (const currentValue of _qIterable(input)) {
			if (currentValue < n && ++delta > maxInt) {
				error('overflow');
			}
			if (currentValue === n) {
				// Represent delta as a generalized variable-length integer.
				let q = delta;
				for (let k = base; /* no condition */; k += base) {
					const t = k <= bias ? tMin : (k >= bias + tMax ? tMax : k - bias);
					if (q < t) {
						break;
					}
					const qMinusT = q - t;
					const baseMinusT = base - t;
					_qMember(output,"push",false)(stringFromCharCode(digitToBasic(t + qMinusT % baseMinusT, 0)));
					q = floor(qMinusT / baseMinusT);
				}

				_qMember(output,"push",false)(stringFromCharCode(digitToBasic(q, 0)));
				bias = adapt(delta, handledCPCountPlusOne, handledCPCount === basicLength);
				delta = 0;
				++handledCPCount;
			}
		}

		++delta;
		++n;

	}
	return _qMember(output,"join",false)('');
};

/**
 * Converts a Punycode string representing a domain name or an email address
 * to Unicode. Only the Punycoded parts of the input will be converted, i.e.
 * it doesn't matter if you call it on a string that has already been
 * converted to Unicode.
 * @memberOf punycode
 * @param {String} input The Punycoded domain name or email address to
 * convert to Unicode.
 * @returns {String} The Unicode representation of the given Punycode
 * string.
 */
const toUnicode = function(input) {
	return mapDomain(input, function(string) {
		return _qMember(regexPunycode,"test",false)(string)
			? decode(_qMember(_qMember(string,"slice",false)(4),"toLowerCase",false)())
			: string;
	});
};

/**
 * Converts a Unicode string representing a domain name or an email address to
 * Punycode. Only the non-ASCII parts of the domain name will be converted,
 * i.e. it doesn't matter if you call it with a domain that's already in
 * ASCII.
 * @memberOf punycode
 * @param {String} input The domain name or email address to convert, as a
 * Unicode string.
 * @returns {String} The Punycode representation of the given domain name or
 * email address.
 */
const toASCII = function(input) {
	return mapDomain(input, function(string) {
		return _qMember(regexNonASCII,"test",false)(string)
			? 'xn--' + encode(string)
			: string;
	});
};

/*--------------------------------------------------------------------------*/

/** Define the public API */
const punycode = _qObject({
	/**
	 * A string representing the current Punycode.js version number.
	 * @memberOf punycode
	 * @type String
	 */
	'version': '2.3.1',
	/**
	 * An object of methods to convert from JavaScript's internal character
	 * representation (UCS-2) to Unicode code points, and back.
	 * @see <https://mathiasbynens.be/notes/javascript-encoding>
	 * @memberOf punycode
	 * @type Object
	 */
	'ucs2': _qObject({
		'decode': ucs2decode,
		'encode': ucs2encode
	}),
	'decode': decode,
	'encode': encode,
	'toASCII': toASCII,
	'toUnicode': toUnicode
});

module.exports = punycode;

if(exports.implementation)setProto(exports.implementation.prototype,null);

};
factories["tr46/lib/regexes.js"]=function(require,module,exports){
const {Object,Array,String,Number,Boolean,Math,Reflect,RegExp,Set,Map,WeakMap,WeakSet,Symbol,Uint8Array,ArrayBuffer,SharedArrayBuffer,DataView,TypeError,RangeError,Error,TextEncoder,TextDecoder,Promise,parseInt,isNaN}=globals;
"use strict";

const combiningMarks = _qRegex(/[\u0300-\u036F\u0483-\u0489\u0591-\u05BD\u05BF\u05C1\u05C2\u05C4\u05C5\u05C7\u0610-\u061A\u064B-\u065F\u0670\u06D6-\u06DC\u06DF-\u06E4\u06E7\u06E8\u06EA-\u06ED\u0711\u0730-\u074A\u07A6-\u07B0\u07EB-\u07F3\u07FD\u0816-\u0819\u081B-\u0823\u0825-\u0827\u0829-\u082D\u0859-\u085B\u0897-\u089F\u08CA-\u08E1\u08E3-\u0903\u093A-\u093C\u093E-\u094F\u0951-\u0957\u0962\u0963\u0981-\u0983\u09BC\u09BE-\u09C4\u09C7\u09C8\u09CB-\u09CD\u09D7\u09E2\u09E3\u09FE\u0A01-\u0A03\u0A3C\u0A3E-\u0A42\u0A47\u0A48\u0A4B-\u0A4D\u0A51\u0A70\u0A71\u0A75\u0A81-\u0A83\u0ABC\u0ABE-\u0AC5\u0AC7-\u0AC9\u0ACB-\u0ACD\u0AE2\u0AE3\u0AFA-\u0AFF\u0B01-\u0B03\u0B3C\u0B3E-\u0B44\u0B47\u0B48\u0B4B-\u0B4D\u0B55-\u0B57\u0B62\u0B63\u0B82\u0BBE-\u0BC2\u0BC6-\u0BC8\u0BCA-\u0BCD\u0BD7\u0C00-\u0C04\u0C3C\u0C3E-\u0C44\u0C46-\u0C48\u0C4A-\u0C4D\u0C55\u0C56\u0C62\u0C63\u0C81-\u0C83\u0CBC\u0CBE-\u0CC4\u0CC6-\u0CC8\u0CCA-\u0CCD\u0CD5\u0CD6\u0CE2\u0CE3\u0CF3\u0D00-\u0D03\u0D3B\u0D3C\u0D3E-\u0D44\u0D46-\u0D48\u0D4A-\u0D4D\u0D57\u0D62\u0D63\u0D81-\u0D83\u0DCA\u0DCF-\u0DD4\u0DD6\u0DD8-\u0DDF\u0DF2\u0DF3\u0E31\u0E34-\u0E3A\u0E47-\u0E4E\u0EB1\u0EB4-\u0EBC\u0EC8-\u0ECE\u0F18\u0F19\u0F35\u0F37\u0F39\u0F3E\u0F3F\u0F71-\u0F84\u0F86\u0F87\u0F8D-\u0F97\u0F99-\u0FBC\u0FC6\u102B-\u103E\u1056-\u1059\u105E-\u1060\u1062-\u1064\u1067-\u106D\u1071-\u1074\u1082-\u108D\u108F\u109A-\u109D\u135D-\u135F\u1712-\u1715\u1732-\u1734\u1752\u1753\u1772\u1773\u17B4-\u17D3\u17DD\u180B-\u180D\u180F\u1885\u1886\u18A9\u1920-\u192B\u1930-\u193B\u1A17-\u1A1B\u1A55-\u1A5E\u1A60-\u1A7C\u1A7F\u1AB0-\u1ADD\u1AE0-\u1AEB\u1B00-\u1B04\u1B34-\u1B44\u1B6B-\u1B73\u1B80-\u1B82\u1BA1-\u1BAD\u1BE6-\u1BF3\u1C24-\u1C37\u1CD0-\u1CD2\u1CD4-\u1CE8\u1CED\u1CF4\u1CF7-\u1CF9\u1DC0-\u1DFF\u20D0-\u20F0\u2CEF-\u2CF1\u2D7F\u2DE0-\u2DFF\u302A-\u302F\u3099\u309A\uA66F-\uA672\uA674-\uA67D\uA69E\uA69F\uA6F0\uA6F1\uA802\uA806\uA80B\uA823-\uA827\uA82C\uA880\uA881\uA8B4-\uA8C5\uA8E0-\uA8F1\uA8FF\uA926-\uA92D\uA947-\uA953\uA980-\uA983\uA9B3-\uA9C0\uA9E5\uAA29-\uAA36\uAA43\uAA4C\uAA4D\uAA7B-\uAA7D\uAAB0\uAAB2-\uAAB4\uAAB7\uAAB8\uAABE\uAABF\uAAC1\uAAEB-\uAAEF\uAAF5\uAAF6\uABE3-\uABEA\uABEC\uABED\uFB1E\uFE00-\uFE0F\uFE20-\uFE2F\u{101FD}\u{102E0}\u{10376}-\u{1037A}\u{10A01}-\u{10A03}\u{10A05}\u{10A06}\u{10A0C}-\u{10A0F}\u{10A38}-\u{10A3A}\u{10A3F}\u{10AE5}\u{10AE6}\u{10D24}-\u{10D27}\u{10D69}-\u{10D6D}\u{10EAB}\u{10EAC}\u{10EFA}-\u{10EFF}\u{10F46}-\u{10F50}\u{10F82}-\u{10F85}\u{11000}-\u{11002}\u{11038}-\u{11046}\u{11070}\u{11073}\u{11074}\u{1107F}-\u{11082}\u{110B0}-\u{110BA}\u{110C2}\u{11100}-\u{11102}\u{11127}-\u{11134}\u{11145}\u{11146}\u{11173}\u{11180}-\u{11182}\u{111B3}-\u{111C0}\u{111C9}-\u{111CC}\u{111CE}\u{111CF}\u{1122C}-\u{11237}\u{1123E}\u{11241}\u{112DF}-\u{112EA}\u{11300}-\u{11303}\u{1133B}\u{1133C}\u{1133E}-\u{11344}\u{11347}\u{11348}\u{1134B}-\u{1134D}\u{11357}\u{11362}\u{11363}\u{11366}-\u{1136C}\u{11370}-\u{11374}\u{113B8}-\u{113C0}\u{113C2}\u{113C5}\u{113C7}-\u{113CA}\u{113CC}-\u{113D0}\u{113D2}\u{113E1}\u{113E2}\u{11435}-\u{11446}\u{1145E}\u{114B0}-\u{114C3}\u{115AF}-\u{115B5}\u{115B8}-\u{115C0}\u{115DC}\u{115DD}\u{11630}-\u{11640}\u{116AB}-\u{116B7}\u{1171D}-\u{1172B}\u{1182C}-\u{1183A}\u{11930}-\u{11935}\u{11937}\u{11938}\u{1193B}-\u{1193E}\u{11940}\u{11942}\u{11943}\u{119D1}-\u{119D7}\u{119DA}-\u{119E0}\u{119E4}\u{11A01}-\u{11A0A}\u{11A33}-\u{11A39}\u{11A3B}-\u{11A3E}\u{11A47}\u{11A51}-\u{11A5B}\u{11A8A}-\u{11A99}\u{11B60}-\u{11B67}\u{11C2F}-\u{11C36}\u{11C38}-\u{11C3F}\u{11C92}-\u{11CA7}\u{11CA9}-\u{11CB6}\u{11D31}-\u{11D36}\u{11D3A}\u{11D3C}\u{11D3D}\u{11D3F}-\u{11D45}\u{11D47}\u{11D8A}-\u{11D8E}\u{11D90}\u{11D91}\u{11D93}-\u{11D97}\u{11EF3}-\u{11EF6}\u{11F00}\u{11F01}\u{11F03}\u{11F34}-\u{11F3A}\u{11F3E}-\u{11F42}\u{11F5A}\u{13440}\u{13447}-\u{13455}\u{1611E}-\u{1612F}\u{16AF0}-\u{16AF4}\u{16B30}-\u{16B36}\u{16F4F}\u{16F51}-\u{16F87}\u{16F8F}-\u{16F92}\u{16FE4}\u{16FF0}\u{16FF1}\u{1BC9D}\u{1BC9E}\u{1CF00}-\u{1CF2D}\u{1CF30}-\u{1CF46}\u{1D165}-\u{1D169}\u{1D16D}-\u{1D172}\u{1D17B}-\u{1D182}\u{1D185}-\u{1D18B}\u{1D1AA}-\u{1D1AD}\u{1D242}-\u{1D244}\u{1DA00}-\u{1DA36}\u{1DA3B}-\u{1DA6C}\u{1DA75}\u{1DA84}\u{1DA9B}-\u{1DA9F}\u{1DAA1}-\u{1DAAF}\u{1E000}-\u{1E006}\u{1E008}-\u{1E018}\u{1E01B}-\u{1E021}\u{1E023}\u{1E024}\u{1E026}-\u{1E02A}\u{1E08F}\u{1E130}-\u{1E136}\u{1E2AE}\u{1E2EC}-\u{1E2EF}\u{1E4EC}-\u{1E4EF}\u{1E5EE}\u{1E5EF}\u{1E6E3}\u{1E6E6}\u{1E6EE}\u{1E6EF}\u{1E6F5}\u{1E8D0}-\u{1E8D6}\u{1E944}-\u{1E94A}\u{E0100}-\u{E01EF}]/u);
const combiningClassVirama = _qRegex(/[\u094D\u09CD\u0A4D\u0ACD\u0B4D\u0BCD\u0C4D\u0CCD\u0D3B\u0D3C\u0D4D\u0DCA\u0E3A\u0EBA\u0F84\u1039\u103A\u1714\u1715\u1734\u17D2\u1A60\u1B44\u1BAA\u1BAB\u1BF2\u1BF3\u2D7F\uA806\uA82C\uA8C4\uA953\uA9C0\uAAF6\uABED\u{10A3F}\u{11046}\u{11070}\u{1107F}\u{110B9}\u{11133}\u{11134}\u{111C0}\u{11235}\u{112EA}\u{1134D}\u{113CE}-\u{113D0}\u{11442}\u{114C2}\u{115BF}\u{1163F}\u{116B6}\u{1172B}\u{11839}\u{1193D}\u{1193E}\u{119E0}\u{11A34}\u{11A47}\u{11A99}\u{11C3F}\u{11D44}\u{11D45}\u{11D97}\u{11F41}\u{11F42}\u{1612F}]/u);
const validZWNJ = _qRegex(/[\u0620\u0626\u0628\u062A-\u062E\u0633-\u063F\u0641-\u0647\u0649\u064A\u066E\u066F\u0678-\u0687\u069A-\u06BF\u06C1\u06C2\u06CC\u06CE\u06D0\u06D1\u06FA-\u06FC\u06FF\u0712-\u0714\u071A-\u071D\u071F-\u0727\u0729\u072B\u072D\u072E\u074E-\u0758\u075C-\u076A\u076D-\u0770\u0772\u0775-\u0777\u077A-\u077F\u07CA-\u07EA\u0841-\u0845\u0848\u084A-\u0853\u0855\u0860\u0862-\u0865\u0868\u0886\u0889-\u088D\u088F\u08A0-\u08A9\u08AF\u08B0\u08B3-\u08B8\u08BA-\u08C8\u1807\u1820-\u1878\u1887-\u18A8\u18AA\uA840-\uA872\u{10AC0}-\u{10AC4}\u{10ACD}\u{10AD3}-\u{10ADC}\u{10ADE}-\u{10AE0}\u{10AEB}-\u{10AEE}\u{10B80}\u{10B82}\u{10B86}-\u{10B88}\u{10B8A}\u{10B8B}\u{10B8D}\u{10B90}\u{10BAD}\u{10BAE}\u{10D00}-\u{10D21}\u{10D23}\u{10EC3}\u{10EC4}\u{10EC6}\u{10EC7}\u{10F30}-\u{10F32}\u{10F34}-\u{10F44}\u{10F51}-\u{10F53}\u{10F70}-\u{10F73}\u{10F76}-\u{10F81}\u{10FB0}\u{10FB2}\u{10FB3}\u{10FB8}\u{10FBB}\u{10FBC}\u{10FBE}\u{10FBF}\u{10FC1}\u{10FC4}\u{10FCA}\u{10FCB}\u{1E900}-\u{1E943}][\xAD\u0300-\u036F\u0483-\u0489\u0591-\u05BD\u05BF\u05C1\u05C2\u05C4\u05C5\u05C7\u0610-\u061A\u061C\u064B-\u065F\u0670\u06D6-\u06DC\u06DF-\u06E4\u06E7\u06E8\u06EA-\u06ED\u070F\u0711\u0730-\u074A\u07A6-\u07B0\u07EB-\u07F3\u07FD\u0816-\u0819\u081B-\u0823\u0825-\u0827\u0829-\u082D\u0859-\u085B\u0897-\u089F\u08CA-\u08E1\u08E3-\u0902\u093A\u093C\u0941-\u0948\u094D\u0951-\u0957\u0962\u0963\u0981\u09BC\u09C1-\u09C4\u09CD\u09E2\u09E3\u09FE\u0A01\u0A02\u0A3C\u0A41\u0A42\u0A47\u0A48\u0A4B-\u0A4D\u0A51\u0A70\u0A71\u0A75\u0A81\u0A82\u0ABC\u0AC1-\u0AC5\u0AC7\u0AC8\u0ACD\u0AE2\u0AE3\u0AFA-\u0AFF\u0B01\u0B3C\u0B3F\u0B41-\u0B44\u0B4D\u0B55\u0B56\u0B62\u0B63\u0B82\u0BC0\u0BCD\u0C00\u0C04\u0C3C\u0C3E-\u0C40\u0C46-\u0C48\u0C4A-\u0C4D\u0C55\u0C56\u0C62\u0C63\u0C81\u0CBC\u0CBF\u0CC6\u0CCC\u0CCD\u0CE2\u0CE3\u0D00\u0D01\u0D3B\u0D3C\u0D41-\u0D44\u0D4D\u0D62\u0D63\u0D81\u0DCA\u0DD2-\u0DD4\u0DD6\u0E31\u0E34-\u0E3A\u0E47-\u0E4E\u0EB1\u0EB4-\u0EBC\u0EC8-\u0ECE\u0F18\u0F19\u0F35\u0F37\u0F39\u0F71-\u0F7E\u0F80-\u0F84\u0F86\u0F87\u0F8D-\u0F97\u0F99-\u0FBC\u0FC6\u102D-\u1030\u1032-\u1037\u1039\u103A\u103D\u103E\u1058\u1059\u105E-\u1060\u1071-\u1074\u1082\u1085\u1086\u108D\u109D\u135D-\u135F\u1712-\u1714\u1732\u1733\u1752\u1753\u1772\u1773\u17B4\u17B5\u17B7-\u17BD\u17C6\u17C9-\u17D3\u17DD\u180B-\u180D\u180F\u1885\u1886\u18A9\u1920-\u1922\u1927\u1928\u1932\u1939-\u193B\u1A17\u1A18\u1A1B\u1A56\u1A58-\u1A5E\u1A60\u1A62\u1A65-\u1A6C\u1A73-\u1A7C\u1A7F\u1AB0-\u1ADD\u1AE0-\u1AEB\u1B00-\u1B03\u1B34\u1B36-\u1B3A\u1B3C\u1B42\u1B6B-\u1B73\u1B80\u1B81\u1BA2-\u1BA5\u1BA8\u1BA9\u1BAB-\u1BAD\u1BE6\u1BE8\u1BE9\u1BED\u1BEF-\u1BF1\u1C2C-\u1C33\u1C36\u1C37\u1CD0-\u1CD2\u1CD4-\u1CE0\u1CE2-\u1CE8\u1CED\u1CF4\u1CF8\u1CF9\u1DC0-\u1DFF\u200B\u200E\u200F\u202A-\u202E\u2060-\u2064\u206A-\u206F\u20D0-\u20F0\u2CEF-\u2CF1\u2D7F\u2DE0-\u2DFF\u302A-\u302D\u3099\u309A\uA66F-\uA672\uA674-\uA67D\uA69E\uA69F\uA6F0\uA6F1\uA802\uA806\uA80B\uA825\uA826\uA82C\uA8C4\uA8C5\uA8E0-\uA8F1\uA8FF\uA926-\uA92D\uA947-\uA951\uA980-\uA982\uA9B3\uA9B6-\uA9B9\uA9BC\uA9BD\uA9E5\uAA29-\uAA2E\uAA31\uAA32\uAA35\uAA36\uAA43\uAA4C\uAA7C\uAAB0\uAAB2-\uAAB4\uAAB7\uAAB8\uAABE\uAABF\uAAC1\uAAEC\uAAED\uAAF6\uABE5\uABE8\uABED\uFB1E\uFE00-\uFE0F\uFE20-\uFE2F\uFEFF\uFFF9-\uFFFB\u{101FD}\u{102E0}\u{10376}-\u{1037A}\u{10A01}-\u{10A03}\u{10A05}\u{10A06}\u{10A0C}-\u{10A0F}\u{10A38}-\u{10A3A}\u{10A3F}\u{10AE5}\u{10AE6}\u{10D24}-\u{10D27}\u{10D69}-\u{10D6D}\u{10EAB}\u{10EAC}\u{10EFA}-\u{10EFF}\u{10F46}-\u{10F50}\u{10F82}-\u{10F85}\u{11001}\u{11038}-\u{11046}\u{11070}\u{11073}\u{11074}\u{1107F}-\u{11081}\u{110B3}-\u{110B6}\u{110B9}\u{110BA}\u{110C2}\u{11100}-\u{11102}\u{11127}-\u{1112B}\u{1112D}-\u{11134}\u{11173}\u{11180}\u{11181}\u{111B6}-\u{111BE}\u{111C9}-\u{111CC}\u{111CF}\u{1122F}-\u{11231}\u{11234}\u{11236}\u{11237}\u{1123E}\u{11241}\u{112DF}\u{112E3}-\u{112EA}\u{11300}\u{11301}\u{1133B}\u{1133C}\u{11340}\u{11366}-\u{1136C}\u{11370}-\u{11374}\u{113BB}-\u{113C0}\u{113CE}\u{113D0}\u{113D2}\u{113E1}\u{113E2}\u{11438}-\u{1143F}\u{11442}-\u{11444}\u{11446}\u{1145E}\u{114B3}-\u{114B8}\u{114BA}\u{114BF}\u{114C0}\u{114C2}\u{114C3}\u{115B2}-\u{115B5}\u{115BC}\u{115BD}\u{115BF}\u{115C0}\u{115DC}\u{115DD}\u{11633}-\u{1163A}\u{1163D}\u{1163F}\u{11640}\u{116AB}\u{116AD}\u{116B0}-\u{116B5}\u{116B7}\u{1171D}\u{1171F}\u{11722}-\u{11725}\u{11727}-\u{1172B}\u{1182F}-\u{11837}\u{11839}\u{1183A}\u{1193B}\u{1193C}\u{1193E}\u{11943}\u{119D4}-\u{119D7}\u{119DA}\u{119DB}\u{119E0}\u{11A01}-\u{11A0A}\u{11A33}-\u{11A38}\u{11A3B}-\u{11A3E}\u{11A47}\u{11A51}-\u{11A56}\u{11A59}-\u{11A5B}\u{11A8A}-\u{11A96}\u{11A98}\u{11A99}\u{11B60}\u{11B62}-\u{11B64}\u{11B66}\u{11C30}-\u{11C36}\u{11C38}-\u{11C3D}\u{11C3F}\u{11C92}-\u{11CA7}\u{11CAA}-\u{11CB0}\u{11CB2}\u{11CB3}\u{11CB5}\u{11CB6}\u{11D31}-\u{11D36}\u{11D3A}\u{11D3C}\u{11D3D}\u{11D3F}-\u{11D45}\u{11D47}\u{11D90}\u{11D91}\u{11D95}\u{11D97}\u{11EF3}\u{11EF4}\u{11F00}\u{11F01}\u{11F36}-\u{11F3A}\u{11F40}\u{11F42}\u{11F5A}\u{13430}-\u{13440}\u{13447}-\u{13455}\u{1611E}-\u{16129}\u{1612D}-\u{1612F}\u{16AF0}-\u{16AF4}\u{16B30}-\u{16B36}\u{16F4F}\u{16F8F}-\u{16F92}\u{16FE4}\u{1BC9D}\u{1BC9E}\u{1BCA0}-\u{1BCA3}\u{1CF00}-\u{1CF2D}\u{1CF30}-\u{1CF46}\u{1D167}-\u{1D169}\u{1D173}-\u{1D182}\u{1D185}-\u{1D18B}\u{1D1AA}-\u{1D1AD}\u{1D242}-\u{1D244}\u{1DA00}-\u{1DA36}\u{1DA3B}-\u{1DA6C}\u{1DA75}\u{1DA84}\u{1DA9B}-\u{1DA9F}\u{1DAA1}-\u{1DAAF}\u{1E000}-\u{1E006}\u{1E008}-\u{1E018}\u{1E01B}-\u{1E021}\u{1E023}\u{1E024}\u{1E026}-\u{1E02A}\u{1E08F}\u{1E130}-\u{1E136}\u{1E2AE}\u{1E2EC}-\u{1E2EF}\u{1E4EC}-\u{1E4EF}\u{1E5EE}\u{1E5EF}\u{1E6E3}\u{1E6E6}\u{1E6EE}\u{1E6EF}\u{1E6F5}\u{1E8D0}-\u{1E8D6}\u{1E944}-\u{1E94B}\u{E0001}\u{E0020}-\u{E007F}\u{E0100}-\u{E01EF}]*\u200C[\xAD\u0300-\u036F\u0483-\u0489\u0591-\u05BD\u05BF\u05C1\u05C2\u05C4\u05C5\u05C7\u0610-\u061A\u061C\u064B-\u065F\u0670\u06D6-\u06DC\u06DF-\u06E4\u06E7\u06E8\u06EA-\u06ED\u070F\u0711\u0730-\u074A\u07A6-\u07B0\u07EB-\u07F3\u07FD\u0816-\u0819\u081B-\u0823\u0825-\u0827\u0829-\u082D\u0859-\u085B\u0897-\u089F\u08CA-\u08E1\u08E3-\u0902\u093A\u093C\u0941-\u0948\u094D\u0951-\u0957\u0962\u0963\u0981\u09BC\u09C1-\u09C4\u09CD\u09E2\u09E3\u09FE\u0A01\u0A02\u0A3C\u0A41\u0A42\u0A47\u0A48\u0A4B-\u0A4D\u0A51\u0A70\u0A71\u0A75\u0A81\u0A82\u0ABC\u0AC1-\u0AC5\u0AC7\u0AC8\u0ACD\u0AE2\u0AE3\u0AFA-\u0AFF\u0B01\u0B3C\u0B3F\u0B41-\u0B44\u0B4D\u0B55\u0B56\u0B62\u0B63\u0B82\u0BC0\u0BCD\u0C00\u0C04\u0C3C\u0C3E-\u0C40\u0C46-\u0C48\u0C4A-\u0C4D\u0C55\u0C56\u0C62\u0C63\u0C81\u0CBC\u0CBF\u0CC6\u0CCC\u0CCD\u0CE2\u0CE3\u0D00\u0D01\u0D3B\u0D3C\u0D41-\u0D44\u0D4D\u0D62\u0D63\u0D81\u0DCA\u0DD2-\u0DD4\u0DD6\u0E31\u0E34-\u0E3A\u0E47-\u0E4E\u0EB1\u0EB4-\u0EBC\u0EC8-\u0ECE\u0F18\u0F19\u0F35\u0F37\u0F39\u0F71-\u0F7E\u0F80-\u0F84\u0F86\u0F87\u0F8D-\u0F97\u0F99-\u0FBC\u0FC6\u102D-\u1030\u1032-\u1037\u1039\u103A\u103D\u103E\u1058\u1059\u105E-\u1060\u1071-\u1074\u1082\u1085\u1086\u108D\u109D\u135D-\u135F\u1712-\u1714\u1732\u1733\u1752\u1753\u1772\u1773\u17B4\u17B5\u17B7-\u17BD\u17C6\u17C9-\u17D3\u17DD\u180B-\u180D\u180F\u1885\u1886\u18A9\u1920-\u1922\u1927\u1928\u1932\u1939-\u193B\u1A17\u1A18\u1A1B\u1A56\u1A58-\u1A5E\u1A60\u1A62\u1A65-\u1A6C\u1A73-\u1A7C\u1A7F\u1AB0-\u1ADD\u1AE0-\u1AEB\u1B00-\u1B03\u1B34\u1B36-\u1B3A\u1B3C\u1B42\u1B6B-\u1B73\u1B80\u1B81\u1BA2-\u1BA5\u1BA8\u1BA9\u1BAB-\u1BAD\u1BE6\u1BE8\u1BE9\u1BED\u1BEF-\u1BF1\u1C2C-\u1C33\u1C36\u1C37\u1CD0-\u1CD2\u1CD4-\u1CE0\u1CE2-\u1CE8\u1CED\u1CF4\u1CF8\u1CF9\u1DC0-\u1DFF\u200B\u200E\u200F\u202A-\u202E\u2060-\u2064\u206A-\u206F\u20D0-\u20F0\u2CEF-\u2CF1\u2D7F\u2DE0-\u2DFF\u302A-\u302D\u3099\u309A\uA66F-\uA672\uA674-\uA67D\uA69E\uA69F\uA6F0\uA6F1\uA802\uA806\uA80B\uA825\uA826\uA82C\uA8C4\uA8C5\uA8E0-\uA8F1\uA8FF\uA926-\uA92D\uA947-\uA951\uA980-\uA982\uA9B3\uA9B6-\uA9B9\uA9BC\uA9BD\uA9E5\uAA29-\uAA2E\uAA31\uAA32\uAA35\uAA36\uAA43\uAA4C\uAA7C\uAAB0\uAAB2-\uAAB4\uAAB7\uAAB8\uAABE\uAABF\uAAC1\uAAEC\uAAED\uAAF6\uABE5\uABE8\uABED\uFB1E\uFE00-\uFE0F\uFE20-\uFE2F\uFEFF\uFFF9-\uFFFB\u{101FD}\u{102E0}\u{10376}-\u{1037A}\u{10A01}-\u{10A03}\u{10A05}\u{10A06}\u{10A0C}-\u{10A0F}\u{10A38}-\u{10A3A}\u{10A3F}\u{10AE5}\u{10AE6}\u{10D24}-\u{10D27}\u{10D69}-\u{10D6D}\u{10EAB}\u{10EAC}\u{10EFA}-\u{10EFF}\u{10F46}-\u{10F50}\u{10F82}-\u{10F85}\u{11001}\u{11038}-\u{11046}\u{11070}\u{11073}\u{11074}\u{1107F}-\u{11081}\u{110B3}-\u{110B6}\u{110B9}\u{110BA}\u{110C2}\u{11100}-\u{11102}\u{11127}-\u{1112B}\u{1112D}-\u{11134}\u{11173}\u{11180}\u{11181}\u{111B6}-\u{111BE}\u{111C9}-\u{111CC}\u{111CF}\u{1122F}-\u{11231}\u{11234}\u{11236}\u{11237}\u{1123E}\u{11241}\u{112DF}\u{112E3}-\u{112EA}\u{11300}\u{11301}\u{1133B}\u{1133C}\u{11340}\u{11366}-\u{1136C}\u{11370}-\u{11374}\u{113BB}-\u{113C0}\u{113CE}\u{113D0}\u{113D2}\u{113E1}\u{113E2}\u{11438}-\u{1143F}\u{11442}-\u{11444}\u{11446}\u{1145E}\u{114B3}-\u{114B8}\u{114BA}\u{114BF}\u{114C0}\u{114C2}\u{114C3}\u{115B2}-\u{115B5}\u{115BC}\u{115BD}\u{115BF}\u{115C0}\u{115DC}\u{115DD}\u{11633}-\u{1163A}\u{1163D}\u{1163F}\u{11640}\u{116AB}\u{116AD}\u{116B0}-\u{116B5}\u{116B7}\u{1171D}\u{1171F}\u{11722}-\u{11725}\u{11727}-\u{1172B}\u{1182F}-\u{11837}\u{11839}\u{1183A}\u{1193B}\u{1193C}\u{1193E}\u{11943}\u{119D4}-\u{119D7}\u{119DA}\u{119DB}\u{119E0}\u{11A01}-\u{11A0A}\u{11A33}-\u{11A38}\u{11A3B}-\u{11A3E}\u{11A47}\u{11A51}-\u{11A56}\u{11A59}-\u{11A5B}\u{11A8A}-\u{11A96}\u{11A98}\u{11A99}\u{11B60}\u{11B62}-\u{11B64}\u{11B66}\u{11C30}-\u{11C36}\u{11C38}-\u{11C3D}\u{11C3F}\u{11C92}-\u{11CA7}\u{11CAA}-\u{11CB0}\u{11CB2}\u{11CB3}\u{11CB5}\u{11CB6}\u{11D31}-\u{11D36}\u{11D3A}\u{11D3C}\u{11D3D}\u{11D3F}-\u{11D45}\u{11D47}\u{11D90}\u{11D91}\u{11D95}\u{11D97}\u{11EF3}\u{11EF4}\u{11F00}\u{11F01}\u{11F36}-\u{11F3A}\u{11F40}\u{11F42}\u{11F5A}\u{13430}-\u{13440}\u{13447}-\u{13455}\u{1611E}-\u{16129}\u{1612D}-\u{1612F}\u{16AF0}-\u{16AF4}\u{16B30}-\u{16B36}\u{16F4F}\u{16F8F}-\u{16F92}\u{16FE4}\u{1BC9D}\u{1BC9E}\u{1BCA0}-\u{1BCA3}\u{1CF00}-\u{1CF2D}\u{1CF30}-\u{1CF46}\u{1D167}-\u{1D169}\u{1D173}-\u{1D182}\u{1D185}-\u{1D18B}\u{1D1AA}-\u{1D1AD}\u{1D242}-\u{1D244}\u{1DA00}-\u{1DA36}\u{1DA3B}-\u{1DA6C}\u{1DA75}\u{1DA84}\u{1DA9B}-\u{1DA9F}\u{1DAA1}-\u{1DAAF}\u{1E000}-\u{1E006}\u{1E008}-\u{1E018}\u{1E01B}-\u{1E021}\u{1E023}\u{1E024}\u{1E026}-\u{1E02A}\u{1E08F}\u{1E130}-\u{1E136}\u{1E2AE}\u{1E2EC}-\u{1E2EF}\u{1E4EC}-\u{1E4EF}\u{1E5EE}\u{1E5EF}\u{1E6E3}\u{1E6E6}\u{1E6EE}\u{1E6EF}\u{1E6F5}\u{1E8D0}-\u{1E8D6}\u{1E944}-\u{1E94B}\u{E0001}\u{E0020}-\u{E007F}\u{E0100}-\u{E01EF}]*[\u0620\u0622-\u063F\u0641-\u064A\u066E\u066F\u0671-\u0673\u0675-\u06D3\u06D5\u06EE\u06EF\u06FA-\u06FC\u06FF\u0710\u0712-\u072F\u074D-\u077F\u07CA-\u07EA\u0840-\u0858\u0860\u0862-\u0865\u0867-\u086A\u0870-\u0882\u0886\u0889-\u088F\u08A0-\u08AC\u08AE-\u08C8\u1807\u1820-\u1878\u1887-\u18A8\u18AA\uA840-\uA871\u{10AC0}-\u{10AC5}\u{10AC7}\u{10AC9}\u{10ACA}\u{10ACE}-\u{10AD6}\u{10AD8}-\u{10AE1}\u{10AE4}\u{10AEB}-\u{10AEF}\u{10B80}-\u{10B91}\u{10BA9}-\u{10BAE}\u{10D01}-\u{10D23}\u{10EC2}-\u{10EC4}\u{10EC6}\u{10EC7}\u{10F30}-\u{10F44}\u{10F51}-\u{10F54}\u{10F70}-\u{10F81}\u{10FB0}\u{10FB2}-\u{10FB6}\u{10FB8}-\u{10FBF}\u{10FC1}-\u{10FC4}\u{10FC9}\u{10FCA}\u{1E900}-\u{1E943}]/u);
const bidiDomain = _qRegex(/[\u05BE\u05C0\u05C3\u05C6\u05D0-\u05EA\u05EF-\u05F4\u0600-\u0605\u0608\u060B\u060D\u061B-\u064A\u0660-\u0669\u066B-\u066F\u0671-\u06D5\u06DD\u06E5\u06E6\u06EE\u06EF\u06FA-\u070D\u070F\u0710\u0712-\u072F\u074D-\u07A5\u07B1\u07C0-\u07EA\u07F4\u07F5\u07FA\u07FE-\u0815\u081A\u0824\u0828\u0830-\u083E\u0840-\u0858\u085E\u0860-\u086A\u0870-\u0891\u08A0-\u08C9\u08E2\u200F\uFB1D\uFB1F-\uFB28\uFB2A-\uFB36\uFB38-\uFB3C\uFB3E\uFB40\uFB41\uFB43\uFB44\uFB46-\uFBC2\uFBD3-\uFD3D\uFD50-\uFD8F\uFD92-\uFDC7\uFDF0-\uFDFC\uFE70-\uFE74\uFE76-\uFEFC\u{10800}-\u{10805}\u{10808}\u{1080A}-\u{10835}\u{10837}\u{10838}\u{1083C}\u{1083F}-\u{10855}\u{10857}-\u{1089E}\u{108A7}-\u{108AF}\u{108E0}-\u{108F2}\u{108F4}\u{108F5}\u{108FB}-\u{1091B}\u{10920}-\u{10939}\u{1093F}-\u{10959}\u{10980}-\u{109B7}\u{109BC}-\u{109CF}\u{109D2}-\u{10A00}\u{10A10}-\u{10A13}\u{10A15}-\u{10A17}\u{10A19}-\u{10A35}\u{10A40}-\u{10A48}\u{10A50}-\u{10A58}\u{10A60}-\u{10A9F}\u{10AC0}-\u{10AE4}\u{10AEB}-\u{10AF6}\u{10B00}-\u{10B35}\u{10B40}-\u{10B55}\u{10B58}-\u{10B72}\u{10B78}-\u{10B91}\u{10B99}-\u{10B9C}\u{10BA9}-\u{10BAF}\u{10C00}-\u{10C48}\u{10C80}-\u{10CB2}\u{10CC0}-\u{10CF2}\u{10CFA}-\u{10D23}\u{10D30}-\u{10D39}\u{10D40}-\u{10D65}\u{10D6F}-\u{10D85}\u{10D8E}\u{10D8F}\u{10E60}-\u{10E7E}\u{10E80}-\u{10EA9}\u{10EAD}\u{10EB0}\u{10EB1}\u{10EC2}-\u{10EC7}\u{10F00}-\u{10F27}\u{10F30}-\u{10F45}\u{10F51}-\u{10F59}\u{10F70}-\u{10F81}\u{10F86}-\u{10F89}\u{10FB0}-\u{10FCB}\u{10FE0}-\u{10FF6}\u{1E800}-\u{1E8C4}\u{1E8C7}-\u{1E8CF}\u{1E900}-\u{1E943}\u{1E94B}\u{1E950}-\u{1E959}\u{1E95E}\u{1E95F}\u{1EC71}-\u{1ECB4}\u{1ED01}-\u{1ED3D}\u{1EE00}-\u{1EE03}\u{1EE05}-\u{1EE1F}\u{1EE21}\u{1EE22}\u{1EE24}\u{1EE27}\u{1EE29}-\u{1EE32}\u{1EE34}-\u{1EE37}\u{1EE39}\u{1EE3B}\u{1EE42}\u{1EE47}\u{1EE49}\u{1EE4B}\u{1EE4D}-\u{1EE4F}\u{1EE51}\u{1EE52}\u{1EE54}\u{1EE57}\u{1EE59}\u{1EE5B}\u{1EE5D}\u{1EE5F}\u{1EE61}\u{1EE62}\u{1EE64}\u{1EE67}-\u{1EE6A}\u{1EE6C}-\u{1EE72}\u{1EE74}-\u{1EE77}\u{1EE79}-\u{1EE7C}\u{1EE7E}\u{1EE80}-\u{1EE89}\u{1EE8B}-\u{1EE9B}\u{1EEA1}-\u{1EEA3}\u{1EEA5}-\u{1EEA9}\u{1EEAB}-\u{1EEBB}]/u);
const bidiS1LTR = _qRegex(/[A-Za-z\xAA\xB5\xBA\xC0-\xD6\xD8-\xF6\xF8-\u02B8\u02BB-\u02C1\u02D0\u02D1\u02E0-\u02E4\u02EE\u0370-\u0373\u0376\u0377\u037A-\u037D\u037F\u0386\u0388-\u038A\u038C\u038E-\u03A1\u03A3-\u03F5\u03F7-\u0482\u048A-\u052F\u0531-\u0556\u0559-\u0589\u0903-\u0939\u093B\u093D-\u0940\u0949-\u094C\u094E-\u0950\u0958-\u0961\u0964-\u0980\u0982\u0983\u0985-\u098C\u098F\u0990\u0993-\u09A8\u09AA-\u09B0\u09B2\u09B6-\u09B9\u09BD-\u09C0\u09C7\u09C8\u09CB\u09CC\u09CE\u09D7\u09DC\u09DD\u09DF-\u09E1\u09E6-\u09F1\u09F4-\u09FA\u09FC\u09FD\u0A03\u0A05-\u0A0A\u0A0F\u0A10\u0A13-\u0A28\u0A2A-\u0A30\u0A32\u0A33\u0A35\u0A36\u0A38\u0A39\u0A3E-\u0A40\u0A59-\u0A5C\u0A5E\u0A66-\u0A6F\u0A72-\u0A74\u0A76\u0A83\u0A85-\u0A8D\u0A8F-\u0A91\u0A93-\u0AA8\u0AAA-\u0AB0\u0AB2\u0AB3\u0AB5-\u0AB9\u0ABD-\u0AC0\u0AC9\u0ACB\u0ACC\u0AD0\u0AE0\u0AE1\u0AE6-\u0AF0\u0AF9\u0B02\u0B03\u0B05-\u0B0C\u0B0F\u0B10\u0B13-\u0B28\u0B2A-\u0B30\u0B32\u0B33\u0B35-\u0B39\u0B3D\u0B3E\u0B40\u0B47\u0B48\u0B4B\u0B4C\u0B57\u0B5C\u0B5D\u0B5F-\u0B61\u0B66-\u0B77\u0B83\u0B85-\u0B8A\u0B8E-\u0B90\u0B92-\u0B95\u0B99\u0B9A\u0B9C\u0B9E\u0B9F\u0BA3\u0BA4\u0BA8-\u0BAA\u0BAE-\u0BB9\u0BBE\u0BBF\u0BC1\u0BC2\u0BC6-\u0BC8\u0BCA-\u0BCC\u0BD0\u0BD7\u0BE6-\u0BF2\u0C01-\u0C03\u0C05-\u0C0C\u0C0E-\u0C10\u0C12-\u0C28\u0C2A-\u0C39\u0C3D\u0C41-\u0C44\u0C58-\u0C5A\u0C5C\u0C5D\u0C60\u0C61\u0C66-\u0C6F\u0C77\u0C7F\u0C80\u0C82-\u0C8C\u0C8E-\u0C90\u0C92-\u0CA8\u0CAA-\u0CB3\u0CB5-\u0CB9\u0CBD-\u0CC4\u0CC6-\u0CC8\u0CCA\u0CCB\u0CD5\u0CD6\u0CDC-\u0CDE\u0CE0\u0CE1\u0CE6-\u0CEF\u0CF1-\u0CF3\u0D02-\u0D0C\u0D0E-\u0D10\u0D12-\u0D3A\u0D3D-\u0D40\u0D46-\u0D48\u0D4A-\u0D4C\u0D4E\u0D4F\u0D54-\u0D61\u0D66-\u0D7F\u0D82\u0D83\u0D85-\u0D96\u0D9A-\u0DB1\u0DB3-\u0DBB\u0DBD\u0DC0-\u0DC6\u0DCF-\u0DD1\u0DD8-\u0DDF\u0DE6-\u0DEF\u0DF2-\u0DF4\u0E01-\u0E30\u0E32\u0E33\u0E40-\u0E46\u0E4F-\u0E5B\u0E81\u0E82\u0E84\u0E86-\u0E8A\u0E8C-\u0EA3\u0EA5\u0EA7-\u0EB0\u0EB2\u0EB3\u0EBD\u0EC0-\u0EC4\u0EC6\u0ED0-\u0ED9\u0EDC-\u0EDF\u0F00-\u0F17\u0F1A-\u0F34\u0F36\u0F38\u0F3E-\u0F47\u0F49-\u0F6C\u0F7F\u0F85\u0F88-\u0F8C\u0FBE-\u0FC5\u0FC7-\u0FCC\u0FCE-\u0FDA\u1000-\u102C\u1031\u1038\u103B\u103C\u103F-\u1057\u105A-\u105D\u1061-\u1070\u1075-\u1081\u1083\u1084\u1087-\u108C\u108E-\u109C\u109E-\u10C5\u10C7\u10CD\u10D0-\u1248\u124A-\u124D\u1250-\u1256\u1258\u125A-\u125D\u1260-\u1288\u128A-\u128D\u1290-\u12B0\u12B2-\u12B5\u12B8-\u12BE\u12C0\u12C2-\u12C5\u12C8-\u12D6\u12D8-\u1310\u1312-\u1315\u1318-\u135A\u1360-\u137C\u1380-\u138F\u13A0-\u13F5\u13F8-\u13FD\u1401-\u167F\u1681-\u169A\u16A0-\u16F8\u1700-\u1711\u1715\u171F-\u1731\u1734-\u1736\u1740-\u1751\u1760-\u176C\u176E-\u1770\u1780-\u17B3\u17B6\u17BE-\u17C5\u17C7\u17C8\u17D4-\u17DA\u17DC\u17E0-\u17E9\u1810-\u1819\u1820-\u1878\u1880-\u1884\u1887-\u18A8\u18AA\u18B0-\u18F5\u1900-\u191E\u1923-\u1926\u1929-\u192B\u1930\u1931\u1933-\u1938\u1946-\u196D\u1970-\u1974\u1980-\u19AB\u19B0-\u19C9\u19D0-\u19DA\u1A00-\u1A16\u1A19\u1A1A\u1A1E-\u1A55\u1A57\u1A61\u1A63\u1A64\u1A6D-\u1A72\u1A80-\u1A89\u1A90-\u1A99\u1AA0-\u1AAD\u1B04-\u1B33\u1B35\u1B3B\u1B3D-\u1B41\u1B43-\u1B4C\u1B4E-\u1B6A\u1B74-\u1B7F\u1B82-\u1BA1\u1BA6\u1BA7\u1BAA\u1BAE-\u1BE5\u1BE7\u1BEA-\u1BEC\u1BEE\u1BF2\u1BF3\u1BFC-\u1C2B\u1C34\u1C35\u1C3B-\u1C49\u1C4D-\u1C8A\u1C90-\u1CBA\u1CBD-\u1CC7\u1CD3\u1CE1\u1CE9-\u1CEC\u1CEE-\u1CF3\u1CF5-\u1CF7\u1CFA\u1D00-\u1DBF\u1E00-\u1F15\u1F18-\u1F1D\u1F20-\u1F45\u1F48-\u1F4D\u1F50-\u1F57\u1F59\u1F5B\u1F5D\u1F5F-\u1F7D\u1F80-\u1FB4\u1FB6-\u1FBC\u1FBE\u1FC2-\u1FC4\u1FC6-\u1FCC\u1FD0-\u1FD3\u1FD6-\u1FDB\u1FE0-\u1FEC\u1FF2-\u1FF4\u1FF6-\u1FFC\u200E\u2071\u207F\u2090-\u209C\u2102\u2107\u210A-\u2113\u2115\u2119-\u211D\u2124\u2126\u2128\u212A-\u212D\u212F-\u2139\u213C-\u213F\u2145-\u2149\u214E\u214F\u2160-\u2188\u2336-\u237A\u2395\u249C-\u24E9\u26AC\u2800-\u28FF\u2C00-\u2CE4\u2CEB-\u2CEE\u2CF2\u2CF3\u2D00-\u2D25\u2D27\u2D2D\u2D30-\u2D67\u2D6F\u2D70\u2D80-\u2D96\u2DA0-\u2DA6\u2DA8-\u2DAE\u2DB0-\u2DB6\u2DB8-\u2DBE\u2DC0-\u2DC6\u2DC8-\u2DCE\u2DD0-\u2DD6\u2DD8-\u2DDE\u3005-\u3007\u3021-\u3029\u302E\u302F\u3031-\u3035\u3038-\u303C\u3041-\u3096\u309D-\u309F\u30A1-\u30FA\u30FC-\u30FF\u3105-\u312F\u3131-\u318E\u3190-\u31BF\u31F0-\u321C\u3220-\u324F\u3260-\u327B\u327F-\u32B0\u32C0-\u32CB\u32D0-\u3376\u337B-\u33DD\u33E0-\u33FE\u3400-\u4DBF\u4E00-\uA48C\uA4D0-\uA60C\uA610-\uA62B\uA640-\uA66E\uA680-\uA69D\uA6A0-\uA6EF\uA6F2-\uA6F7\uA722-\uA787\uA789-\uA7DC\uA7F1-\uA801\uA803-\uA805\uA807-\uA80A\uA80C-\uA824\uA827\uA830-\uA837\uA840-\uA873\uA880-\uA8C3\uA8CE-\uA8D9\uA8F2-\uA8FE\uA900-\uA925\uA92E-\uA946\uA952\uA953\uA95F-\uA97C\uA983-\uA9B2\uA9B4\uA9B5\uA9BA\uA9BB\uA9BE-\uA9CD\uA9CF-\uA9D9\uA9DE-\uA9E4\uA9E6-\uA9FE\uAA00-\uAA28\uAA2F\uAA30\uAA33\uAA34\uAA40-\uAA42\uAA44-\uAA4B\uAA4D\uAA50-\uAA59\uAA5C-\uAA7B\uAA7D-\uAAAF\uAAB1\uAAB5\uAAB6\uAAB9-\uAABD\uAAC0\uAAC2\uAADB-\uAAEB\uAAEE-\uAAF5\uAB01-\uAB06\uAB09-\uAB0E\uAB11-\uAB16\uAB20-\uAB26\uAB28-\uAB2E\uAB30-\uAB69\uAB70-\uABE4\uABE6\uABE7\uABE9-\uABEC\uABF0-\uABF9\uAC00-\uD7A3\uD7B0-\uD7C6\uD7CB-\uD7FB\uD800-\uFA6D\uFA70-\uFAD9\uFB00-\uFB06\uFB13-\uFB17\uFF21-\uFF3A\uFF41-\uFF5A\uFF66-\uFFBE\uFFC2-\uFFC7\uFFCA-\uFFCF\uFFD2-\uFFD7\uFFDA-\uFFDC\u{10000}-\u{1000B}\u{1000D}-\u{10026}\u{10028}-\u{1003A}\u{1003C}\u{1003D}\u{1003F}-\u{1004D}\u{10050}-\u{1005D}\u{10080}-\u{100FA}\u{10100}\u{10102}\u{10107}-\u{10133}\u{10137}-\u{1013F}\u{1018D}\u{1018E}\u{101D0}-\u{101FC}\u{10280}-\u{1029C}\u{102A0}-\u{102D0}\u{10300}-\u{10323}\u{1032D}-\u{1034A}\u{10350}-\u{10375}\u{10380}-\u{1039D}\u{1039F}-\u{103C3}\u{103C8}-\u{103D5}\u{10400}-\u{1049D}\u{104A0}-\u{104A9}\u{104B0}-\u{104D3}\u{104D8}-\u{104FB}\u{10500}-\u{10527}\u{10530}-\u{10563}\u{1056F}-\u{1057A}\u{1057C}-\u{1058A}\u{1058C}-\u{10592}\u{10594}\u{10595}\u{10597}-\u{105A1}\u{105A3}-\u{105B1}\u{105B3}-\u{105B9}\u{105BB}\u{105BC}\u{105C0}-\u{105F3}\u{10600}-\u{10736}\u{10740}-\u{10755}\u{10760}-\u{10767}\u{10780}-\u{10785}\u{10787}-\u{107B0}\u{107B2}-\u{107BA}\u{11000}\u{11002}-\u{11037}\u{11047}-\u{1104D}\u{11066}-\u{1106F}\u{11071}\u{11072}\u{11075}\u{11082}-\u{110B2}\u{110B7}\u{110B8}\u{110BB}-\u{110C1}\u{110CD}\u{110D0}-\u{110E8}\u{110F0}-\u{110F9}\u{11103}-\u{11126}\u{1112C}\u{11136}-\u{11147}\u{11150}-\u{11172}\u{11174}-\u{11176}\u{11182}-\u{111B5}\u{111BF}-\u{111C8}\u{111CD}\u{111CE}\u{111D0}-\u{111DF}\u{111E1}-\u{111F4}\u{11200}-\u{11211}\u{11213}-\u{1122E}\u{11232}\u{11233}\u{11235}\u{11238}-\u{1123D}\u{1123F}\u{11240}\u{11280}-\u{11286}\u{11288}\u{1128A}-\u{1128D}\u{1128F}-\u{1129D}\u{1129F}-\u{112A9}\u{112B0}-\u{112DE}\u{112E0}-\u{112E2}\u{112F0}-\u{112F9}\u{11302}\u{11303}\u{11305}-\u{1130C}\u{1130F}\u{11310}\u{11313}-\u{11328}\u{1132A}-\u{11330}\u{11332}\u{11333}\u{11335}-\u{11339}\u{1133D}-\u{1133F}\u{11341}-\u{11344}\u{11347}\u{11348}\u{1134B}-\u{1134D}\u{11350}\u{11357}\u{1135D}-\u{11363}\u{11380}-\u{11389}\u{1138B}\u{1138E}\u{11390}-\u{113B5}\u{113B7}-\u{113BA}\u{113C2}\u{113C5}\u{113C7}-\u{113CA}\u{113CC}\u{113CD}\u{113CF}\u{113D1}\u{113D3}-\u{113D5}\u{113D7}\u{113D8}\u{11400}-\u{11437}\u{11440}\u{11441}\u{11445}\u{11447}-\u{1145B}\u{1145D}\u{1145F}-\u{11461}\u{11480}-\u{114B2}\u{114B9}\u{114BB}-\u{114BE}\u{114C1}\u{114C4}-\u{114C7}\u{114D0}-\u{114D9}\u{11580}-\u{115B1}\u{115B8}-\u{115BB}\u{115BE}\u{115C1}-\u{115DB}\u{11600}-\u{11632}\u{1163B}\u{1163C}\u{1163E}\u{11641}-\u{11644}\u{11650}-\u{11659}\u{11680}-\u{116AA}\u{116AC}\u{116AE}\u{116AF}\u{116B6}\u{116B8}\u{116B9}\u{116C0}-\u{116C9}\u{116D0}-\u{116E3}\u{11700}-\u{1171A}\u{1171E}\u{11720}\u{11721}\u{11726}\u{11730}-\u{11746}\u{11800}-\u{1182E}\u{11838}\u{1183B}\u{118A0}-\u{118F2}\u{118FF}-\u{11906}\u{11909}\u{1190C}-\u{11913}\u{11915}\u{11916}\u{11918}-\u{11935}\u{11937}\u{11938}\u{1193D}\u{1193F}-\u{11942}\u{11944}-\u{11946}\u{11950}-\u{11959}\u{119A0}-\u{119A7}\u{119AA}-\u{119D3}\u{119DC}-\u{119DF}\u{119E1}-\u{119E4}\u{11A00}\u{11A07}\u{11A08}\u{11A0B}-\u{11A32}\u{11A39}\u{11A3A}\u{11A3F}-\u{11A46}\u{11A50}\u{11A57}\u{11A58}\u{11A5C}-\u{11A89}\u{11A97}\u{11A9A}-\u{11AA2}\u{11AB0}-\u{11AF8}\u{11B00}-\u{11B09}\u{11B61}\u{11B65}\u{11B67}\u{11BC0}-\u{11BE1}\u{11BF0}-\u{11BF9}\u{11C00}-\u{11C08}\u{11C0A}-\u{11C2F}\u{11C3E}-\u{11C45}\u{11C50}-\u{11C6C}\u{11C70}-\u{11C8F}\u{11CA9}\u{11CB1}\u{11CB4}\u{11D00}-\u{11D06}\u{11D08}\u{11D09}\u{11D0B}-\u{11D30}\u{11D46}\u{11D50}-\u{11D59}\u{11D60}-\u{11D65}\u{11D67}\u{11D68}\u{11D6A}-\u{11D8E}\u{11D93}\u{11D94}\u{11D96}\u{11D98}\u{11DA0}-\u{11DA9}\u{11DB0}-\u{11DDB}\u{11DE0}-\u{11DE9}\u{11EE0}-\u{11EF2}\u{11EF5}-\u{11EF8}\u{11F02}-\u{11F10}\u{11F12}-\u{11F35}\u{11F3E}\u{11F3F}\u{11F41}\u{11F43}-\u{11F59}\u{11FB0}\u{11FC0}-\u{11FD4}\u{11FFF}-\u{12399}\u{12400}-\u{1246E}\u{12470}-\u{12474}\u{12480}-\u{12543}\u{12F90}-\u{12FF2}\u{13000}-\u{1343F}\u{13441}-\u{13446}\u{13460}-\u{143FA}\u{14400}-\u{14646}\u{16100}-\u{1611D}\u{1612A}-\u{1612C}\u{16130}-\u{16139}\u{16800}-\u{16A38}\u{16A40}-\u{16A5E}\u{16A60}-\u{16A69}\u{16A6E}-\u{16ABE}\u{16AC0}-\u{16AC9}\u{16AD0}-\u{16AED}\u{16AF5}\u{16B00}-\u{16B2F}\u{16B37}-\u{16B45}\u{16B50}-\u{16B59}\u{16B5B}-\u{16B61}\u{16B63}-\u{16B77}\u{16B7D}-\u{16B8F}\u{16D40}-\u{16D79}\u{16E40}-\u{16E9A}\u{16EA0}-\u{16EB8}\u{16EBB}-\u{16ED3}\u{16F00}-\u{16F4A}\u{16F50}-\u{16F87}\u{16F93}-\u{16F9F}\u{16FE0}\u{16FE1}\u{16FE3}\u{16FF0}-\u{16FF6}\u{17000}-\u{18CD5}\u{18CFF}-\u{18D1E}\u{18D80}-\u{18DF2}\u{1AFF0}-\u{1AFF3}\u{1AFF5}-\u{1AFFB}\u{1AFFD}\u{1AFFE}\u{1B000}-\u{1B122}\u{1B132}\u{1B150}-\u{1B152}\u{1B155}\u{1B164}-\u{1B167}\u{1B170}-\u{1B2FB}\u{1BC00}-\u{1BC6A}\u{1BC70}-\u{1BC7C}\u{1BC80}-\u{1BC88}\u{1BC90}-\u{1BC99}\u{1BC9C}\u{1BC9F}\u{1CCD6}-\u{1CCEF}\u{1CF50}-\u{1CFC3}\u{1D000}-\u{1D0F5}\u{1D100}-\u{1D126}\u{1D129}-\u{1D166}\u{1D16A}-\u{1D172}\u{1D183}\u{1D184}\u{1D18C}-\u{1D1A9}\u{1D1AE}-\u{1D1E8}\u{1D2C0}-\u{1D2D3}\u{1D2E0}-\u{1D2F3}\u{1D360}-\u{1D378}\u{1D400}-\u{1D454}\u{1D456}-\u{1D49C}\u{1D49E}\u{1D49F}\u{1D4A2}\u{1D4A5}\u{1D4A6}\u{1D4A9}-\u{1D4AC}\u{1D4AE}-\u{1D4B9}\u{1D4BB}\u{1D4BD}-\u{1D4C3}\u{1D4C5}-\u{1D505}\u{1D507}-\u{1D50A}\u{1D50D}-\u{1D514}\u{1D516}-\u{1D51C}\u{1D51E}-\u{1D539}\u{1D53B}-\u{1D53E}\u{1D540}-\u{1D544}\u{1D546}\u{1D54A}-\u{1D550}\u{1D552}-\u{1D6A5}\u{1D6A8}-\u{1D6C0}\u{1D6C2}-\u{1D6DA}\u{1D6DC}-\u{1D6FA}\u{1D6FC}-\u{1D714}\u{1D716}-\u{1D734}\u{1D736}-\u{1D74E}\u{1D750}-\u{1D76E}\u{1D770}-\u{1D788}\u{1D78A}-\u{1D7A8}\u{1D7AA}-\u{1D7C2}\u{1D7C4}-\u{1D7CB}\u{1D800}-\u{1D9FF}\u{1DA37}-\u{1DA3A}\u{1DA6D}-\u{1DA74}\u{1DA76}-\u{1DA83}\u{1DA85}-\u{1DA8B}\u{1DF00}-\u{1DF1E}\u{1DF25}-\u{1DF2A}\u{1E030}-\u{1E06D}\u{1E100}-\u{1E12C}\u{1E137}-\u{1E13D}\u{1E140}-\u{1E149}\u{1E14E}\u{1E14F}\u{1E290}-\u{1E2AD}\u{1E2C0}-\u{1E2EB}\u{1E2F0}-\u{1E2F9}\u{1E4D0}-\u{1E4EB}\u{1E4F0}-\u{1E4F9}\u{1E5D0}-\u{1E5ED}\u{1E5F0}-\u{1E5FA}\u{1E5FF}\u{1E6C0}-\u{1E6DE}\u{1E6E0}-\u{1E6E2}\u{1E6E4}\u{1E6E5}\u{1E6E7}-\u{1E6ED}\u{1E6F0}-\u{1E6F4}\u{1E6FE}\u{1E6FF}\u{1E7E0}-\u{1E7E6}\u{1E7E8}-\u{1E7EB}\u{1E7ED}\u{1E7EE}\u{1E7F0}-\u{1E7FE}\u{1F110}-\u{1F12E}\u{1F130}-\u{1F169}\u{1F170}-\u{1F1AC}\u{1F1E6}-\u{1F202}\u{1F210}-\u{1F23B}\u{1F240}-\u{1F248}\u{1F250}\u{1F251}\u{20000}-\u{2A6DF}\u{2A700}-\u{2B81D}\u{2B820}-\u{2CEAD}\u{2CEB0}-\u{2EBE0}\u{2EBF0}-\u{2EE5D}\u{2F800}-\u{2FA1D}\u{30000}-\u{3134A}\u{31350}-\u{33479}\u{F0000}-\u{FFFFD}\u{100000}-\u{10FFFD}]/u);
const bidiS1RTL = _qRegex(/[\u05BE\u05C0\u05C3\u05C6\u05D0-\u05EA\u05EF-\u05F4\u0608\u060B\u060D\u061B-\u064A\u066D-\u066F\u0671-\u06D5\u06E5\u06E6\u06EE\u06EF\u06FA-\u070D\u070F\u0710\u0712-\u072F\u074D-\u07A5\u07B1\u07C0-\u07EA\u07F4\u07F5\u07FA\u07FE-\u0815\u081A\u0824\u0828\u0830-\u083E\u0840-\u0858\u085E\u0860-\u086A\u0870-\u088F\u08A0-\u08C9\u200F\uFB1D\uFB1F-\uFB28\uFB2A-\uFB36\uFB38-\uFB3C\uFB3E\uFB40\uFB41\uFB43\uFB44\uFB46-\uFBC2\uFBD3-\uFD3D\uFD50-\uFD8F\uFD92-\uFDC7\uFDF0-\uFDFC\uFE70-\uFE74\uFE76-\uFEFC\u{10800}-\u{10805}\u{10808}\u{1080A}-\u{10835}\u{10837}\u{10838}\u{1083C}\u{1083F}-\u{10855}\u{10857}-\u{1089E}\u{108A7}-\u{108AF}\u{108E0}-\u{108F2}\u{108F4}\u{108F5}\u{108FB}-\u{1091B}\u{10920}-\u{10939}\u{1093F}-\u{10959}\u{10980}-\u{109B7}\u{109BC}-\u{109CF}\u{109D2}-\u{10A00}\u{10A10}-\u{10A13}\u{10A15}-\u{10A17}\u{10A19}-\u{10A35}\u{10A40}-\u{10A48}\u{10A50}-\u{10A58}\u{10A60}-\u{10A9F}\u{10AC0}-\u{10AE4}\u{10AEB}-\u{10AF6}\u{10B00}-\u{10B35}\u{10B40}-\u{10B55}\u{10B58}-\u{10B72}\u{10B78}-\u{10B91}\u{10B99}-\u{10B9C}\u{10BA9}-\u{10BAF}\u{10C00}-\u{10C48}\u{10C80}-\u{10CB2}\u{10CC0}-\u{10CF2}\u{10CFA}-\u{10D23}\u{10D4A}-\u{10D65}\u{10D6F}-\u{10D85}\u{10D8E}\u{10D8F}\u{10E80}-\u{10EA9}\u{10EAD}\u{10EB0}\u{10EB1}\u{10EC2}-\u{10EC7}\u{10F00}-\u{10F27}\u{10F30}-\u{10F45}\u{10F51}-\u{10F59}\u{10F70}-\u{10F81}\u{10F86}-\u{10F89}\u{10FB0}-\u{10FCB}\u{10FE0}-\u{10FF6}\u{1E800}-\u{1E8C4}\u{1E8C7}-\u{1E8CF}\u{1E900}-\u{1E943}\u{1E94B}\u{1E950}-\u{1E959}\u{1E95E}\u{1E95F}\u{1EC71}-\u{1ECB4}\u{1ED01}-\u{1ED3D}\u{1EE00}-\u{1EE03}\u{1EE05}-\u{1EE1F}\u{1EE21}\u{1EE22}\u{1EE24}\u{1EE27}\u{1EE29}-\u{1EE32}\u{1EE34}-\u{1EE37}\u{1EE39}\u{1EE3B}\u{1EE42}\u{1EE47}\u{1EE49}\u{1EE4B}\u{1EE4D}-\u{1EE4F}\u{1EE51}\u{1EE52}\u{1EE54}\u{1EE57}\u{1EE59}\u{1EE5B}\u{1EE5D}\u{1EE5F}\u{1EE61}\u{1EE62}\u{1EE64}\u{1EE67}-\u{1EE6A}\u{1EE6C}-\u{1EE72}\u{1EE74}-\u{1EE77}\u{1EE79}-\u{1EE7C}\u{1EE7E}\u{1EE80}-\u{1EE89}\u{1EE8B}-\u{1EE9B}\u{1EEA1}-\u{1EEA3}\u{1EEA5}-\u{1EEA9}\u{1EEAB}-\u{1EEBB}]/u);
const bidiS2 = _qRegex(/^[\0-\x08\x0E-\x1B!-@\[-`\{-\x84\x86-\xA9\xAB-\xB4\xB6-\xB9\xBB-\xBF\xD7\xF7\u02B9\u02BA\u02C2-\u02CF\u02D2-\u02DF\u02E5-\u02ED\u02EF-\u036F\u0374\u0375\u037E\u0384\u0385\u0387\u03F6\u0483-\u0489\u058A\u058D-\u058F\u0591-\u05C7\u05D0-\u05EA\u05EF-\u05F4\u0600-\u070D\u070F-\u074A\u074D-\u07B1\u07C0-\u07FA\u07FD-\u082D\u0830-\u083E\u0840-\u085B\u085E\u0860-\u086A\u0870-\u0891\u0897-\u0902\u093A\u093C\u0941-\u0948\u094D\u0951-\u0957\u0962\u0963\u0981\u09BC\u09C1-\u09C4\u09CD\u09E2\u09E3\u09F2\u09F3\u09FB\u09FE\u0A01\u0A02\u0A3C\u0A41\u0A42\u0A47\u0A48\u0A4B-\u0A4D\u0A51\u0A70\u0A71\u0A75\u0A81\u0A82\u0ABC\u0AC1-\u0AC5\u0AC7\u0AC8\u0ACD\u0AE2\u0AE3\u0AF1\u0AFA-\u0AFF\u0B01\u0B3C\u0B3F\u0B41-\u0B44\u0B4D\u0B55\u0B56\u0B62\u0B63\u0B82\u0BC0\u0BCD\u0BF3-\u0BFA\u0C00\u0C04\u0C3C\u0C3E-\u0C40\u0C46-\u0C48\u0C4A-\u0C4D\u0C55\u0C56\u0C62\u0C63\u0C78-\u0C7E\u0C81\u0CBC\u0CCC\u0CCD\u0CE2\u0CE3\u0D00\u0D01\u0D3B\u0D3C\u0D41-\u0D44\u0D4D\u0D62\u0D63\u0D81\u0DCA\u0DD2-\u0DD4\u0DD6\u0E31\u0E34-\u0E3A\u0E3F\u0E47-\u0E4E\u0EB1\u0EB4-\u0EBC\u0EC8-\u0ECE\u0F18\u0F19\u0F35\u0F37\u0F39-\u0F3D\u0F71-\u0F7E\u0F80-\u0F84\u0F86\u0F87\u0F8D-\u0F97\u0F99-\u0FBC\u0FC6\u102D-\u1030\u1032-\u1037\u1039\u103A\u103D\u103E\u1058\u1059\u105E-\u1060\u1071-\u1074\u1082\u1085\u1086\u108D\u109D\u135D-\u135F\u1390-\u1399\u1400\u169B\u169C\u1712-\u1714\u1732\u1733\u1752\u1753\u1772\u1773\u17B4\u17B5\u17B7-\u17BD\u17C6\u17C9-\u17D3\u17DB\u17DD\u17F0-\u17F9\u1800-\u180F\u1885\u1886\u18A9\u1920-\u1922\u1927\u1928\u1932\u1939-\u193B\u1940\u1944\u1945\u19DE-\u19FF\u1A17\u1A18\u1A1B\u1A56\u1A58-\u1A5E\u1A60\u1A62\u1A65-\u1A6C\u1A73-\u1A7C\u1A7F\u1AB0-\u1ADD\u1AE0-\u1AEB\u1B00-\u1B03\u1B34\u1B36-\u1B3A\u1B3C\u1B42\u1B6B-\u1B73\u1B80\u1B81\u1BA2-\u1BA5\u1BA8\u1BA9\u1BAB-\u1BAD\u1BE6\u1BE8\u1BE9\u1BED\u1BEF-\u1BF1\u1C2C-\u1C33\u1C36\u1C37\u1CD0-\u1CD2\u1CD4-\u1CE0\u1CE2-\u1CE8\u1CED\u1CF4\u1CF8\u1CF9\u1DC0-\u1DFF\u1FBD\u1FBF-\u1FC1\u1FCD-\u1FCF\u1FDD-\u1FDF\u1FED-\u1FEF\u1FFD\u1FFE\u200B-\u200D\u200F-\u2027\u202F-\u205E\u2060-\u2064\u206A-\u2070\u2074-\u207E\u2080-\u208E\u20A0-\u20C1\u20D0-\u20F0\u2100\u2101\u2103-\u2106\u2108\u2109\u2114\u2116-\u2118\u211E-\u2123\u2125\u2127\u2129\u212E\u213A\u213B\u2140-\u2144\u214A-\u214D\u2150-\u215F\u2189-\u218B\u2190-\u2335\u237B-\u2394\u2396-\u2429\u2440-\u244A\u2460-\u249B\u24EA-\u26AB\u26AD-\u27FF\u2900-\u2B73\u2B76-\u2BFF\u2CE5-\u2CEA\u2CEF-\u2CF1\u2CF9-\u2CFF\u2D7F\u2DE0-\u2E5D\u2E80-\u2E99\u2E9B-\u2EF3\u2F00-\u2FD5\u2FF0-\u2FFF\u3001-\u3004\u3008-\u3020\u302A-\u302D\u3030\u3036\u3037\u303D-\u303F\u3099-\u309C\u30A0\u30FB\u31C0-\u31E5\u31EF\u321D\u321E\u3250-\u325F\u327C-\u327E\u32B1-\u32BF\u32CC-\u32CF\u3377-\u337A\u33DE\u33DF\u33FF\u4DC0-\u4DFF\uA490-\uA4C6\uA60D-\uA60F\uA66F-\uA67F\uA69E\uA69F\uA6F0\uA6F1\uA700-\uA721\uA788\uA802\uA806\uA80B\uA825\uA826\uA828-\uA82C\uA838\uA839\uA874-\uA877\uA8C4\uA8C5\uA8E0-\uA8F1\uA8FF\uA926-\uA92D\uA947-\uA951\uA980-\uA982\uA9B3\uA9B6-\uA9B9\uA9BC\uA9BD\uA9E5\uAA29-\uAA2E\uAA31\uAA32\uAA35\uAA36\uAA43\uAA4C\uAA7C\uAAB0\uAAB2-\uAAB4\uAAB7\uAAB8\uAABE\uAABF\uAAC1\uAAEC\uAAED\uAAF6\uAB6A\uAB6B\uABE5\uABE8\uABED\uFB1D-\uFB36\uFB38-\uFB3C\uFB3E\uFB40\uFB41\uFB43\uFB44\uFB46-\uFDCF\uFDF0-\uFE19\uFE20-\uFE52\uFE54-\uFE66\uFE68-\uFE6B\uFE70-\uFE74\uFE76-\uFEFC\uFEFF\uFF01-\uFF20\uFF3B-\uFF40\uFF5B-\uFF65\uFFE0-\uFFE6\uFFE8-\uFFEE\uFFF9-\uFFFD\u{10101}\u{10140}-\u{1018C}\u{10190}-\u{1019C}\u{101A0}\u{101FD}\u{102E0}-\u{102FB}\u{10376}-\u{1037A}\u{10800}-\u{10805}\u{10808}\u{1080A}-\u{10835}\u{10837}\u{10838}\u{1083C}\u{1083F}-\u{10855}\u{10857}-\u{1089E}\u{108A7}-\u{108AF}\u{108E0}-\u{108F2}\u{108F4}\u{108F5}\u{108FB}-\u{1091B}\u{1091F}-\u{10939}\u{1093F}-\u{10959}\u{10980}-\u{109B7}\u{109BC}-\u{109CF}\u{109D2}-\u{10A03}\u{10A05}\u{10A06}\u{10A0C}-\u{10A13}\u{10A15}-\u{10A17}\u{10A19}-\u{10A35}\u{10A38}-\u{10A3A}\u{10A3F}-\u{10A48}\u{10A50}-\u{10A58}\u{10A60}-\u{10A9F}\u{10AC0}-\u{10AE6}\u{10AEB}-\u{10AF6}\u{10B00}-\u{10B35}\u{10B39}-\u{10B55}\u{10B58}-\u{10B72}\u{10B78}-\u{10B91}\u{10B99}-\u{10B9C}\u{10BA9}-\u{10BAF}\u{10C00}-\u{10C48}\u{10C80}-\u{10CB2}\u{10CC0}-\u{10CF2}\u{10CFA}-\u{10D27}\u{10D30}-\u{10D39}\u{10D40}-\u{10D65}\u{10D69}-\u{10D85}\u{10D8E}\u{10D8F}\u{10E60}-\u{10E7E}\u{10E80}-\u{10EA9}\u{10EAB}-\u{10EAD}\u{10EB0}\u{10EB1}\u{10EC2}-\u{10EC7}\u{10ED0}-\u{10ED8}\u{10EFA}-\u{10F27}\u{10F30}-\u{10F59}\u{10F70}-\u{10F89}\u{10FB0}-\u{10FCB}\u{10FE0}-\u{10FF6}\u{11001}\u{11038}-\u{11046}\u{11052}-\u{11065}\u{11070}\u{11073}\u{11074}\u{1107F}-\u{11081}\u{110B3}-\u{110B6}\u{110B9}\u{110BA}\u{110C2}\u{11100}-\u{11102}\u{11127}-\u{1112B}\u{1112D}-\u{11134}\u{11173}\u{11180}\u{11181}\u{111B6}-\u{111BE}\u{111C9}-\u{111CC}\u{111CF}\u{1122F}-\u{11231}\u{11234}\u{11236}\u{11237}\u{1123E}\u{11241}\u{112DF}\u{112E3}-\u{112EA}\u{11300}\u{11301}\u{1133B}\u{1133C}\u{11340}\u{11366}-\u{1136C}\u{11370}-\u{11374}\u{113BB}-\u{113C0}\u{113CE}\u{113D0}\u{113D2}\u{113E1}\u{113E2}\u{11438}-\u{1143F}\u{11442}-\u{11444}\u{11446}\u{1145E}\u{114B3}-\u{114B8}\u{114BA}\u{114BF}\u{114C0}\u{114C2}\u{114C3}\u{115B2}-\u{115B5}\u{115BC}\u{115BD}\u{115BF}\u{115C0}\u{115DC}\u{115DD}\u{11633}-\u{1163A}\u{1163D}\u{1163F}\u{11640}\u{11660}-\u{1166C}\u{116AB}\u{116AD}\u{116B0}-\u{116B5}\u{116B7}\u{1171D}\u{1171F}\u{11722}-\u{11725}\u{11727}-\u{1172B}\u{1182F}-\u{11837}\u{11839}\u{1183A}\u{1193B}\u{1193C}\u{1193E}\u{11943}\u{119D4}-\u{119D7}\u{119DA}\u{119DB}\u{119E0}\u{11A01}-\u{11A06}\u{11A09}\u{11A0A}\u{11A33}-\u{11A38}\u{11A3B}-\u{11A3E}\u{11A47}\u{11A51}-\u{11A56}\u{11A59}-\u{11A5B}\u{11A8A}-\u{11A96}\u{11A98}\u{11A99}\u{11B60}\u{11B62}-\u{11B64}\u{11B66}\u{11C30}-\u{11C36}\u{11C38}-\u{11C3D}\u{11C92}-\u{11CA7}\u{11CAA}-\u{11CB0}\u{11CB2}\u{11CB3}\u{11CB5}\u{11CB6}\u{11D31}-\u{11D36}\u{11D3A}\u{11D3C}\u{11D3D}\u{11D3F}-\u{11D45}\u{11D47}\u{11D90}\u{11D91}\u{11D95}\u{11D97}\u{11EF3}\u{11EF4}\u{11F00}\u{11F01}\u{11F36}-\u{11F3A}\u{11F40}\u{11F42}\u{11F5A}\u{11FD5}-\u{11FF1}\u{13440}\u{13447}-\u{13455}\u{1611E}-\u{16129}\u{1612D}-\u{1612F}\u{16AF0}-\u{16AF4}\u{16B30}-\u{16B36}\u{16F4F}\u{16F8F}-\u{16F92}\u{16FE2}\u{16FE4}\u{1BC9D}\u{1BC9E}\u{1BCA0}-\u{1BCA3}\u{1CC00}-\u{1CCD5}\u{1CCF0}-\u{1CCFC}\u{1CD00}-\u{1CEB3}\u{1CEBA}-\u{1CED0}\u{1CEE0}-\u{1CEF0}\u{1CF00}-\u{1CF2D}\u{1CF30}-\u{1CF46}\u{1D167}-\u{1D169}\u{1D173}-\u{1D182}\u{1D185}-\u{1D18B}\u{1D1AA}-\u{1D1AD}\u{1D1E9}\u{1D1EA}\u{1D200}-\u{1D245}\u{1D300}-\u{1D356}\u{1D6C1}\u{1D6DB}\u{1D6FB}\u{1D715}\u{1D735}\u{1D74F}\u{1D76F}\u{1D789}\u{1D7A9}\u{1D7C3}\u{1D7CE}-\u{1D7FF}\u{1DA00}-\u{1DA36}\u{1DA3B}-\u{1DA6C}\u{1DA75}\u{1DA84}\u{1DA9B}-\u{1DA9F}\u{1DAA1}-\u{1DAAF}\u{1E000}-\u{1E006}\u{1E008}-\u{1E018}\u{1E01B}-\u{1E021}\u{1E023}\u{1E024}\u{1E026}-\u{1E02A}\u{1E08F}\u{1E130}-\u{1E136}\u{1E2AE}\u{1E2EC}-\u{1E2EF}\u{1E2FF}\u{1E4EC}-\u{1E4EF}\u{1E5EE}\u{1E5EF}\u{1E6E3}\u{1E6E6}\u{1E6EE}\u{1E6EF}\u{1E6F5}\u{1E800}-\u{1E8C4}\u{1E8C7}-\u{1E8D6}\u{1E900}-\u{1E94B}\u{1E950}-\u{1E959}\u{1E95E}\u{1E95F}\u{1EC71}-\u{1ECB4}\u{1ED01}-\u{1ED3D}\u{1EE00}-\u{1EE03}\u{1EE05}-\u{1EE1F}\u{1EE21}\u{1EE22}\u{1EE24}\u{1EE27}\u{1EE29}-\u{1EE32}\u{1EE34}-\u{1EE37}\u{1EE39}\u{1EE3B}\u{1EE42}\u{1EE47}\u{1EE49}\u{1EE4B}\u{1EE4D}-\u{1EE4F}\u{1EE51}\u{1EE52}\u{1EE54}\u{1EE57}\u{1EE59}\u{1EE5B}\u{1EE5D}\u{1EE5F}\u{1EE61}\u{1EE62}\u{1EE64}\u{1EE67}-\u{1EE6A}\u{1EE6C}-\u{1EE72}\u{1EE74}-\u{1EE77}\u{1EE79}-\u{1EE7C}\u{1EE7E}\u{1EE80}-\u{1EE89}\u{1EE8B}-\u{1EE9B}\u{1EEA1}-\u{1EEA3}\u{1EEA5}-\u{1EEA9}\u{1EEAB}-\u{1EEBB}\u{1EEF0}\u{1EEF1}\u{1F000}-\u{1F02B}\u{1F030}-\u{1F093}\u{1F0A0}-\u{1F0AE}\u{1F0B1}-\u{1F0BF}\u{1F0C1}-\u{1F0CF}\u{1F0D1}-\u{1F0F5}\u{1F100}-\u{1F10F}\u{1F12F}\u{1F16A}-\u{1F16F}\u{1F1AD}\u{1F260}-\u{1F265}\u{1F300}-\u{1F6D8}\u{1F6DC}-\u{1F6EC}\u{1F6F0}-\u{1F6FC}\u{1F700}-\u{1F7D9}\u{1F7E0}-\u{1F7EB}\u{1F7F0}\u{1F800}-\u{1F80B}\u{1F810}-\u{1F847}\u{1F850}-\u{1F859}\u{1F860}-\u{1F887}\u{1F890}-\u{1F8AD}\u{1F8B0}-\u{1F8BB}\u{1F8C0}\u{1F8C1}\u{1F8D0}-\u{1F8D8}\u{1F900}-\u{1FA57}\u{1FA60}-\u{1FA6D}\u{1FA70}-\u{1FA7C}\u{1FA80}-\u{1FA8A}\u{1FA8E}-\u{1FAC6}\u{1FAC8}\u{1FACD}-\u{1FADC}\u{1FADF}-\u{1FAEA}\u{1FAEF}-\u{1FAF8}\u{1FB00}-\u{1FB92}\u{1FB94}-\u{1FBFA}\u{E0001}\u{E0020}-\u{E007F}\u{E0100}-\u{E01EF}]*$/u);
const bidiS3 = _qRegex(/[0-9\xB2\xB3\xB9\u05BE\u05C0\u05C3\u05C6\u05D0-\u05EA\u05EF-\u05F4\u0600-\u0605\u0608\u060B\u060D\u061B-\u064A\u0660-\u0669\u066B-\u066F\u0671-\u06D5\u06DD\u06E5\u06E6\u06EE-\u070D\u070F\u0710\u0712-\u072F\u074D-\u07A5\u07B1\u07C0-\u07EA\u07F4\u07F5\u07FA\u07FE-\u0815\u081A\u0824\u0828\u0830-\u083E\u0840-\u0858\u085E\u0860-\u086A\u0870-\u0891\u08A0-\u08C9\u08E2\u200F\u2070\u2074-\u2079\u2080-\u2089\u2488-\u249B\uFB1D\uFB1F-\uFB28\uFB2A-\uFB36\uFB38-\uFB3C\uFB3E\uFB40\uFB41\uFB43\uFB44\uFB46-\uFBC2\uFBD3-\uFD3D\uFD50-\uFD8F\uFD92-\uFDC7\uFDF0-\uFDFC\uFE70-\uFE74\uFE76-\uFEFC\uFF10-\uFF19\u{102E1}-\u{102FB}\u{10800}-\u{10805}\u{10808}\u{1080A}-\u{10835}\u{10837}\u{10838}\u{1083C}\u{1083F}-\u{10855}\u{10857}-\u{1089E}\u{108A7}-\u{108AF}\u{108E0}-\u{108F2}\u{108F4}\u{108F5}\u{108FB}-\u{1091B}\u{10920}-\u{10939}\u{1093F}-\u{10959}\u{10980}-\u{109B7}\u{109BC}-\u{109CF}\u{109D2}-\u{10A00}\u{10A10}-\u{10A13}\u{10A15}-\u{10A17}\u{10A19}-\u{10A35}\u{10A40}-\u{10A48}\u{10A50}-\u{10A58}\u{10A60}-\u{10A9F}\u{10AC0}-\u{10AE4}\u{10AEB}-\u{10AF6}\u{10B00}-\u{10B35}\u{10B40}-\u{10B55}\u{10B58}-\u{10B72}\u{10B78}-\u{10B91}\u{10B99}-\u{10B9C}\u{10BA9}-\u{10BAF}\u{10C00}-\u{10C48}\u{10C80}-\u{10CB2}\u{10CC0}-\u{10CF2}\u{10CFA}-\u{10D23}\u{10D30}-\u{10D39}\u{10D40}-\u{10D65}\u{10D6F}-\u{10D85}\u{10D8E}\u{10D8F}\u{10E60}-\u{10E7E}\u{10E80}-\u{10EA9}\u{10EAD}\u{10EB0}\u{10EB1}\u{10EC2}-\u{10EC7}\u{10F00}-\u{10F27}\u{10F30}-\u{10F45}\u{10F51}-\u{10F59}\u{10F70}-\u{10F81}\u{10F86}-\u{10F89}\u{10FB0}-\u{10FCB}\u{10FE0}-\u{10FF6}\u{1CCF0}-\u{1CCF9}\u{1D7CE}-\u{1D7FF}\u{1E800}-\u{1E8C4}\u{1E8C7}-\u{1E8CF}\u{1E900}-\u{1E943}\u{1E94B}\u{1E950}-\u{1E959}\u{1E95E}\u{1E95F}\u{1EC71}-\u{1ECB4}\u{1ED01}-\u{1ED3D}\u{1EE00}-\u{1EE03}\u{1EE05}-\u{1EE1F}\u{1EE21}\u{1EE22}\u{1EE24}\u{1EE27}\u{1EE29}-\u{1EE32}\u{1EE34}-\u{1EE37}\u{1EE39}\u{1EE3B}\u{1EE42}\u{1EE47}\u{1EE49}\u{1EE4B}\u{1EE4D}-\u{1EE4F}\u{1EE51}\u{1EE52}\u{1EE54}\u{1EE57}\u{1EE59}\u{1EE5B}\u{1EE5D}\u{1EE5F}\u{1EE61}\u{1EE62}\u{1EE64}\u{1EE67}-\u{1EE6A}\u{1EE6C}-\u{1EE72}\u{1EE74}-\u{1EE77}\u{1EE79}-\u{1EE7C}\u{1EE7E}\u{1EE80}-\u{1EE89}\u{1EE8B}-\u{1EE9B}\u{1EEA1}-\u{1EEA3}\u{1EEA5}-\u{1EEA9}\u{1EEAB}-\u{1EEBB}\u{1F100}-\u{1F10A}\u{1FBF0}-\u{1FBF9}][\u0300-\u036F\u0483-\u0489\u0591-\u05BD\u05BF\u05C1\u05C2\u05C4\u05C5\u05C7\u0610-\u061A\u064B-\u065F\u0670\u06D6-\u06DC\u06DF-\u06E4\u06E7\u06E8\u06EA-\u06ED\u0711\u0730-\u074A\u07A6-\u07B0\u07EB-\u07F3\u07FD\u0816-\u0819\u081B-\u0823\u0825-\u0827\u0829-\u082D\u0859-\u085B\u0897-\u089F\u08CA-\u08E1\u08E3-\u0902\u093A\u093C\u0941-\u0948\u094D\u0951-\u0957\u0962\u0963\u0981\u09BC\u09C1-\u09C4\u09CD\u09E2\u09E3\u09FE\u0A01\u0A02\u0A3C\u0A41\u0A42\u0A47\u0A48\u0A4B-\u0A4D\u0A51\u0A70\u0A71\u0A75\u0A81\u0A82\u0ABC\u0AC1-\u0AC5\u0AC7\u0AC8\u0ACD\u0AE2\u0AE3\u0AFA-\u0AFF\u0B01\u0B3C\u0B3F\u0B41-\u0B44\u0B4D\u0B55\u0B56\u0B62\u0B63\u0B82\u0BC0\u0BCD\u0C00\u0C04\u0C3C\u0C3E-\u0C40\u0C46-\u0C48\u0C4A-\u0C4D\u0C55\u0C56\u0C62\u0C63\u0C81\u0CBC\u0CCC\u0CCD\u0CE2\u0CE3\u0D00\u0D01\u0D3B\u0D3C\u0D41-\u0D44\u0D4D\u0D62\u0D63\u0D81\u0DCA\u0DD2-\u0DD4\u0DD6\u0E31\u0E34-\u0E3A\u0E47-\u0E4E\u0EB1\u0EB4-\u0EBC\u0EC8-\u0ECE\u0F18\u0F19\u0F35\u0F37\u0F39\u0F71-\u0F7E\u0F80-\u0F84\u0F86\u0F87\u0F8D-\u0F97\u0F99-\u0FBC\u0FC6\u102D-\u1030\u1032-\u1037\u1039\u103A\u103D\u103E\u1058\u1059\u105E-\u1060\u1071-\u1074\u1082\u1085\u1086\u108D\u109D\u135D-\u135F\u1712-\u1714\u1732\u1733\u1752\u1753\u1772\u1773\u17B4\u17B5\u17B7-\u17BD\u17C6\u17C9-\u17D3\u17DD\u180B-\u180D\u180F\u1885\u1886\u18A9\u1920-\u1922\u1927\u1928\u1932\u1939-\u193B\u1A17\u1A18\u1A1B\u1A56\u1A58-\u1A5E\u1A60\u1A62\u1A65-\u1A6C\u1A73-\u1A7C\u1A7F\u1AB0-\u1ADD\u1AE0-\u1AEB\u1B00-\u1B03\u1B34\u1B36-\u1B3A\u1B3C\u1B42\u1B6B-\u1B73\u1B80\u1B81\u1BA2-\u1BA5\u1BA8\u1BA9\u1BAB-\u1BAD\u1BE6\u1BE8\u1BE9\u1BED\u1BEF-\u1BF1\u1C2C-\u1C33\u1C36\u1C37\u1CD0-\u1CD2\u1CD4-\u1CE0\u1CE2-\u1CE8\u1CED\u1CF4\u1CF8\u1CF9\u1DC0-\u1DFF\u20D0-\u20F0\u2CEF-\u2CF1\u2D7F\u2DE0-\u2DFF\u302A-\u302D\u3099\u309A\uA66F-\uA672\uA674-\uA67D\uA69E\uA69F\uA6F0\uA6F1\uA802\uA806\uA80B\uA825\uA826\uA82C\uA8C4\uA8C5\uA8E0-\uA8F1\uA8FF\uA926-\uA92D\uA947-\uA951\uA980-\uA982\uA9B3\uA9B6-\uA9B9\uA9BC\uA9BD\uA9E5\uAA29-\uAA2E\uAA31\uAA32\uAA35\uAA36\uAA43\uAA4C\uAA7C\uAAB0\uAAB2-\uAAB4\uAAB7\uAAB8\uAABE\uAABF\uAAC1\uAAEC\uAAED\uAAF6\uABE5\uABE8\uABED\uFB1E\uFE00-\uFE0F\uFE20-\uFE2F\u{101FD}\u{102E0}\u{10376}-\u{1037A}\u{10A01}-\u{10A03}\u{10A05}\u{10A06}\u{10A0C}-\u{10A0F}\u{10A38}-\u{10A3A}\u{10A3F}\u{10AE5}\u{10AE6}\u{10D24}-\u{10D27}\u{10D69}-\u{10D6D}\u{10EAB}\u{10EAC}\u{10EFA}-\u{10EFF}\u{10F46}-\u{10F50}\u{10F82}-\u{10F85}\u{11001}\u{11038}-\u{11046}\u{11070}\u{11073}\u{11074}\u{1107F}-\u{11081}\u{110B3}-\u{110B6}\u{110B9}\u{110BA}\u{110C2}\u{11100}-\u{11102}\u{11127}-\u{1112B}\u{1112D}-\u{11134}\u{11173}\u{11180}\u{11181}\u{111B6}-\u{111BE}\u{111C9}-\u{111CC}\u{111CF}\u{1122F}-\u{11231}\u{11234}\u{11236}\u{11237}\u{1123E}\u{11241}\u{112DF}\u{112E3}-\u{112EA}\u{11300}\u{11301}\u{1133B}\u{1133C}\u{11340}\u{11366}-\u{1136C}\u{11370}-\u{11374}\u{113BB}-\u{113C0}\u{113CE}\u{113D0}\u{113D2}\u{113E1}\u{113E2}\u{11438}-\u{1143F}\u{11442}-\u{11444}\u{11446}\u{1145E}\u{114B3}-\u{114B8}\u{114BA}\u{114BF}\u{114C0}\u{114C2}\u{114C3}\u{115B2}-\u{115B5}\u{115BC}\u{115BD}\u{115BF}\u{115C0}\u{115DC}\u{115DD}\u{11633}-\u{1163A}\u{1163D}\u{1163F}\u{11640}\u{116AB}\u{116AD}\u{116B0}-\u{116B5}\u{116B7}\u{1171D}\u{1171F}\u{11722}-\u{11725}\u{11727}-\u{1172B}\u{1182F}-\u{11837}\u{11839}\u{1183A}\u{1193B}\u{1193C}\u{1193E}\u{11943}\u{119D4}-\u{119D7}\u{119DA}\u{119DB}\u{119E0}\u{11A01}-\u{11A06}\u{11A09}\u{11A0A}\u{11A33}-\u{11A38}\u{11A3B}-\u{11A3E}\u{11A47}\u{11A51}-\u{11A56}\u{11A59}-\u{11A5B}\u{11A8A}-\u{11A96}\u{11A98}\u{11A99}\u{11B60}\u{11B62}-\u{11B64}\u{11B66}\u{11C30}-\u{11C36}\u{11C38}-\u{11C3D}\u{11C92}-\u{11CA7}\u{11CAA}-\u{11CB0}\u{11CB2}\u{11CB3}\u{11CB5}\u{11CB6}\u{11D31}-\u{11D36}\u{11D3A}\u{11D3C}\u{11D3D}\u{11D3F}-\u{11D45}\u{11D47}\u{11D90}\u{11D91}\u{11D95}\u{11D97}\u{11EF3}\u{11EF4}\u{11F00}\u{11F01}\u{11F36}-\u{11F3A}\u{11F40}\u{11F42}\u{11F5A}\u{13440}\u{13447}-\u{13455}\u{1611E}-\u{16129}\u{1612D}-\u{1612F}\u{16AF0}-\u{16AF4}\u{16B30}-\u{16B36}\u{16F4F}\u{16F8F}-\u{16F92}\u{16FE4}\u{1BC9D}\u{1BC9E}\u{1CF00}-\u{1CF2D}\u{1CF30}-\u{1CF46}\u{1D167}-\u{1D169}\u{1D17B}-\u{1D182}\u{1D185}-\u{1D18B}\u{1D1AA}-\u{1D1AD}\u{1D242}-\u{1D244}\u{1DA00}-\u{1DA36}\u{1DA3B}-\u{1DA6C}\u{1DA75}\u{1DA84}\u{1DA9B}-\u{1DA9F}\u{1DAA1}-\u{1DAAF}\u{1E000}-\u{1E006}\u{1E008}-\u{1E018}\u{1E01B}-\u{1E021}\u{1E023}\u{1E024}\u{1E026}-\u{1E02A}\u{1E08F}\u{1E130}-\u{1E136}\u{1E2AE}\u{1E2EC}-\u{1E2EF}\u{1E4EC}-\u{1E4EF}\u{1E5EE}\u{1E5EF}\u{1E6E3}\u{1E6E6}\u{1E6EE}\u{1E6EF}\u{1E6F5}\u{1E8D0}-\u{1E8D6}\u{1E944}-\u{1E94A}\u{E0100}-\u{E01EF}]*$/u);
const bidiS4EN = _qRegex(/[0-9\xB2\xB3\xB9\u06F0-\u06F9\u2070\u2074-\u2079\u2080-\u2089\u2488-\u249B\uFF10-\uFF19\u{102E1}-\u{102FB}\u{1CCF0}-\u{1CCF9}\u{1D7CE}-\u{1D7FF}\u{1F100}-\u{1F10A}\u{1FBF0}-\u{1FBF9}]/u);
const bidiS4AN = _qRegex(/[\u0600-\u0605\u0660-\u0669\u066B\u066C\u06DD\u0890\u0891\u08E2\u{10D30}-\u{10D39}\u{10D40}-\u{10D49}\u{10E60}-\u{10E7E}]/u);
const bidiS5 = _qRegex(/^[\0-\x08\x0E-\x1B!-\x84\x86-\u0377\u037A-\u037F\u0384-\u038A\u038C\u038E-\u03A1\u03A3-\u052F\u0531-\u0556\u0559-\u058A\u058D-\u058F\u0591-\u05BD\u05BF\u05C1\u05C2\u05C4\u05C5\u05C7\u0606\u0607\u0609\u060A\u060C\u060E-\u061A\u064B-\u065F\u066A\u0670\u06D6-\u06DC\u06DE-\u06E4\u06E7-\u06ED\u06F0-\u06F9\u0711\u0730-\u074A\u07A6-\u07B0\u07EB-\u07F3\u07F6-\u07F9\u07FD\u0816-\u0819\u081B-\u0823\u0825-\u0827\u0829-\u082D\u0859-\u085B\u0897-\u089F\u08CA-\u08E1\u08E3-\u0983\u0985-\u098C\u098F\u0990\u0993-\u09A8\u09AA-\u09B0\u09B2\u09B6-\u09B9\u09BC-\u09C4\u09C7\u09C8\u09CB-\u09CE\u09D7\u09DC\u09DD\u09DF-\u09E3\u09E6-\u09FE\u0A01-\u0A03\u0A05-\u0A0A\u0A0F\u0A10\u0A13-\u0A28\u0A2A-\u0A30\u0A32\u0A33\u0A35\u0A36\u0A38\u0A39\u0A3C\u0A3E-\u0A42\u0A47\u0A48\u0A4B-\u0A4D\u0A51\u0A59-\u0A5C\u0A5E\u0A66-\u0A76\u0A81-\u0A83\u0A85-\u0A8D\u0A8F-\u0A91\u0A93-\u0AA8\u0AAA-\u0AB0\u0AB2\u0AB3\u0AB5-\u0AB9\u0ABC-\u0AC5\u0AC7-\u0AC9\u0ACB-\u0ACD\u0AD0\u0AE0-\u0AE3\u0AE6-\u0AF1\u0AF9-\u0AFF\u0B01-\u0B03\u0B05-\u0B0C\u0B0F\u0B10\u0B13-\u0B28\u0B2A-\u0B30\u0B32\u0B33\u0B35-\u0B39\u0B3C-\u0B44\u0B47\u0B48\u0B4B-\u0B4D\u0B55-\u0B57\u0B5C\u0B5D\u0B5F-\u0B63\u0B66-\u0B77\u0B82\u0B83\u0B85-\u0B8A\u0B8E-\u0B90\u0B92-\u0B95\u0B99\u0B9A\u0B9C\u0B9E\u0B9F\u0BA3\u0BA4\u0BA8-\u0BAA\u0BAE-\u0BB9\u0BBE-\u0BC2\u0BC6-\u0BC8\u0BCA-\u0BCD\u0BD0\u0BD7\u0BE6-\u0BFA\u0C00-\u0C0C\u0C0E-\u0C10\u0C12-\u0C28\u0C2A-\u0C39\u0C3C-\u0C44\u0C46-\u0C48\u0C4A-\u0C4D\u0C55\u0C56\u0C58-\u0C5A\u0C5C\u0C5D\u0C60-\u0C63\u0C66-\u0C6F\u0C77-\u0C8C\u0C8E-\u0C90\u0C92-\u0CA8\u0CAA-\u0CB3\u0CB5-\u0CB9\u0CBC-\u0CC4\u0CC6-\u0CC8\u0CCA-\u0CCD\u0CD5\u0CD6\u0CDC-\u0CDE\u0CE0-\u0CE3\u0CE6-\u0CEF\u0CF1-\u0CF3\u0D00-\u0D0C\u0D0E-\u0D10\u0D12-\u0D44\u0D46-\u0D48\u0D4A-\u0D4F\u0D54-\u0D63\u0D66-\u0D7F\u0D81-\u0D83\u0D85-\u0D96\u0D9A-\u0DB1\u0DB3-\u0DBB\u0DBD\u0DC0-\u0DC6\u0DCA\u0DCF-\u0DD4\u0DD6\u0DD8-\u0DDF\u0DE6-\u0DEF\u0DF2-\u0DF4\u0E01-\u0E3A\u0E3F-\u0E5B\u0E81\u0E82\u0E84\u0E86-\u0E8A\u0E8C-\u0EA3\u0EA5\u0EA7-\u0EBD\u0EC0-\u0EC4\u0EC6\u0EC8-\u0ECE\u0ED0-\u0ED9\u0EDC-\u0EDF\u0F00-\u0F47\u0F49-\u0F6C\u0F71-\u0F97\u0F99-\u0FBC\u0FBE-\u0FCC\u0FCE-\u0FDA\u1000-\u10C5\u10C7\u10CD\u10D0-\u1248\u124A-\u124D\u1250-\u1256\u1258\u125A-\u125D\u1260-\u1288\u128A-\u128D\u1290-\u12B0\u12B2-\u12B5\u12B8-\u12BE\u12C0\u12C2-\u12C5\u12C8-\u12D6\u12D8-\u1310\u1312-\u1315\u1318-\u135A\u135D-\u137C\u1380-\u1399\u13A0-\u13F5\u13F8-\u13FD\u1400-\u167F\u1681-\u169C\u16A0-\u16F8\u1700-\u1715\u171F-\u1736\u1740-\u1753\u1760-\u176C\u176E-\u1770\u1772\u1773\u1780-\u17DD\u17E0-\u17E9\u17F0-\u17F9\u1800-\u1819\u1820-\u1878\u1880-\u18AA\u18B0-\u18F5\u1900-\u191E\u1920-\u192B\u1930-\u193B\u1940\u1944-\u196D\u1970-\u1974\u1980-\u19AB\u19B0-\u19C9\u19D0-\u19DA\u19DE-\u1A1B\u1A1E-\u1A5E\u1A60-\u1A7C\u1A7F-\u1A89\u1A90-\u1A99\u1AA0-\u1AAD\u1AB0-\u1ADD\u1AE0-\u1AEB\u1B00-\u1B4C\u1B4E-\u1BF3\u1BFC-\u1C37\u1C3B-\u1C49\u1C4D-\u1C8A\u1C90-\u1CBA\u1CBD-\u1CC7\u1CD0-\u1CFA\u1D00-\u1F15\u1F18-\u1F1D\u1F20-\u1F45\u1F48-\u1F4D\u1F50-\u1F57\u1F59\u1F5B\u1F5D\u1F5F-\u1F7D\u1F80-\u1FB4\u1FB6-\u1FC4\u1FC6-\u1FD3\u1FD6-\u1FDB\u1FDD-\u1FEF\u1FF2-\u1FF4\u1FF6-\u1FFE\u200B-\u200E\u2010-\u2027\u202F-\u205E\u2060-\u2064\u206A-\u2071\u2074-\u208E\u2090-\u209C\u20A0-\u20C1\u20D0-\u20F0\u2100-\u218B\u2190-\u2429\u2440-\u244A\u2460-\u2B73\u2B76-\u2CF3\u2CF9-\u2D25\u2D27\u2D2D\u2D30-\u2D67\u2D6F\u2D70\u2D7F-\u2D96\u2DA0-\u2DA6\u2DA8-\u2DAE\u2DB0-\u2DB6\u2DB8-\u2DBE\u2DC0-\u2DC6\u2DC8-\u2DCE\u2DD0-\u2DD6\u2DD8-\u2DDE\u2DE0-\u2E5D\u2E80-\u2E99\u2E9B-\u2EF3\u2F00-\u2FD5\u2FF0-\u2FFF\u3001-\u303F\u3041-\u3096\u3099-\u30FF\u3105-\u312F\u3131-\u318E\u3190-\u31E5\u31EF-\u321E\u3220-\uA48C\uA490-\uA4C6\uA4D0-\uA62B\uA640-\uA6F7\uA700-\uA7DC\uA7F1-\uA82C\uA830-\uA839\uA840-\uA877\uA880-\uA8C5\uA8CE-\uA8D9\uA8E0-\uA953\uA95F-\uA97C\uA980-\uA9CD\uA9CF-\uA9D9\uA9DE-\uA9FE\uAA00-\uAA36\uAA40-\uAA4D\uAA50-\uAA59\uAA5C-\uAAC2\uAADB-\uAAF6\uAB01-\uAB06\uAB09-\uAB0E\uAB11-\uAB16\uAB20-\uAB26\uAB28-\uAB2E\uAB30-\uAB6B\uAB70-\uABED\uABF0-\uABF9\uAC00-\uD7A3\uD7B0-\uD7C6\uD7CB-\uD7FB\uD800-\uFA6D\uFA70-\uFAD9\uFB00-\uFB06\uFB13-\uFB17\uFB1E\uFB29\uFBC3-\uFBD2\uFD3E-\uFD4F\uFD90\uFD91\uFDC8-\uFDCF\uFDFD-\uFE19\uFE20-\uFE52\uFE54-\uFE66\uFE68-\uFE6B\uFEFF\uFF01-\uFFBE\uFFC2-\uFFC7\uFFCA-\uFFCF\uFFD2-\uFFD7\uFFDA-\uFFDC\uFFE0-\uFFE6\uFFE8-\uFFEE\uFFF9-\uFFFD\u{10000}-\u{1000B}\u{1000D}-\u{10026}\u{10028}-\u{1003A}\u{1003C}\u{1003D}\u{1003F}-\u{1004D}\u{10050}-\u{1005D}\u{10080}-\u{100FA}\u{10100}-\u{10102}\u{10107}-\u{10133}\u{10137}-\u{1018E}\u{10190}-\u{1019C}\u{101A0}\u{101D0}-\u{101FD}\u{10280}-\u{1029C}\u{102A0}-\u{102D0}\u{102E0}-\u{102FB}\u{10300}-\u{10323}\u{1032D}-\u{1034A}\u{10350}-\u{1037A}\u{10380}-\u{1039D}\u{1039F}-\u{103C3}\u{103C8}-\u{103D5}\u{10400}-\u{1049D}\u{104A0}-\u{104A9}\u{104B0}-\u{104D3}\u{104D8}-\u{104FB}\u{10500}-\u{10527}\u{10530}-\u{10563}\u{1056F}-\u{1057A}\u{1057C}-\u{1058A}\u{1058C}-\u{10592}\u{10594}\u{10595}\u{10597}-\u{105A1}\u{105A3}-\u{105B1}\u{105B3}-\u{105B9}\u{105BB}\u{105BC}\u{105C0}-\u{105F3}\u{10600}-\u{10736}\u{10740}-\u{10755}\u{10760}-\u{10767}\u{10780}-\u{10785}\u{10787}-\u{107B0}\u{107B2}-\u{107BA}\u{1091F}\u{10A01}-\u{10A03}\u{10A05}\u{10A06}\u{10A0C}-\u{10A0F}\u{10A38}-\u{10A3A}\u{10A3F}\u{10AE5}\u{10AE6}\u{10B39}-\u{10B3F}\u{10D24}-\u{10D27}\u{10D69}-\u{10D6E}\u{10EAB}\u{10EAC}\u{10ED0}-\u{10ED8}\u{10EFA}-\u{10EFF}\u{10F46}-\u{10F50}\u{10F82}-\u{10F85}\u{11000}-\u{1104D}\u{11052}-\u{11075}\u{1107F}-\u{110C2}\u{110CD}\u{110D0}-\u{110E8}\u{110F0}-\u{110F9}\u{11100}-\u{11134}\u{11136}-\u{11147}\u{11150}-\u{11176}\u{11180}-\u{111DF}\u{111E1}-\u{111F4}\u{11200}-\u{11211}\u{11213}-\u{11241}\u{11280}-\u{11286}\u{11288}\u{1128A}-\u{1128D}\u{1128F}-\u{1129D}\u{1129F}-\u{112A9}\u{112B0}-\u{112EA}\u{112F0}-\u{112F9}\u{11300}-\u{11303}\u{11305}-\u{1130C}\u{1130F}\u{11310}\u{11313}-\u{11328}\u{1132A}-\u{11330}\u{11332}\u{11333}\u{11335}-\u{11339}\u{1133B}-\u{11344}\u{11347}\u{11348}\u{1134B}-\u{1134D}\u{11350}\u{11357}\u{1135D}-\u{11363}\u{11366}-\u{1136C}\u{11370}-\u{11374}\u{11380}-\u{11389}\u{1138B}\u{1138E}\u{11390}-\u{113B5}\u{113B7}-\u{113C0}\u{113C2}\u{113C5}\u{113C7}-\u{113CA}\u{113CC}-\u{113D5}\u{113D7}\u{113D8}\u{113E1}\u{113E2}\u{11400}-\u{1145B}\u{1145D}-\u{11461}\u{11480}-\u{114C7}\u{114D0}-\u{114D9}\u{11580}-\u{115B5}\u{115B8}-\u{115DD}\u{11600}-\u{11644}\u{11650}-\u{11659}\u{11660}-\u{1166C}\u{11680}-\u{116B9}\u{116C0}-\u{116C9}\u{116D0}-\u{116E3}\u{11700}-\u{1171A}\u{1171D}-\u{1172B}\u{11730}-\u{11746}\u{11800}-\u{1183B}\u{118A0}-\u{118F2}\u{118FF}-\u{11906}\u{11909}\u{1190C}-\u{11913}\u{11915}\u{11916}\u{11918}-\u{11935}\u{11937}\u{11938}\u{1193B}-\u{11946}\u{11950}-\u{11959}\u{119A0}-\u{119A7}\u{119AA}-\u{119D7}\u{119DA}-\u{119E4}\u{11A00}-\u{11A47}\u{11A50}-\u{11AA2}\u{11AB0}-\u{11AF8}\u{11B00}-\u{11B09}\u{11B60}-\u{11B67}\u{11BC0}-\u{11BE1}\u{11BF0}-\u{11BF9}\u{11C00}-\u{11C08}\u{11C0A}-\u{11C36}\u{11C38}-\u{11C45}\u{11C50}-\u{11C6C}\u{11C70}-\u{11C8F}\u{11C92}-\u{11CA7}\u{11CA9}-\u{11CB6}\u{11D00}-\u{11D06}\u{11D08}\u{11D09}\u{11D0B}-\u{11D36}\u{11D3A}\u{11D3C}\u{11D3D}\u{11D3F}-\u{11D47}\u{11D50}-\u{11D59}\u{11D60}-\u{11D65}\u{11D67}\u{11D68}\u{11D6A}-\u{11D8E}\u{11D90}\u{11D91}\u{11D93}-\u{11D98}\u{11DA0}-\u{11DA9}\u{11DB0}-\u{11DDB}\u{11DE0}-\u{11DE9}\u{11EE0}-\u{11EF8}\u{11F00}-\u{11F10}\u{11F12}-\u{11F3A}\u{11F3E}-\u{11F5A}\u{11FB0}\u{11FC0}-\u{11FF1}\u{11FFF}-\u{12399}\u{12400}-\u{1246E}\u{12470}-\u{12474}\u{12480}-\u{12543}\u{12F90}-\u{12FF2}\u{13000}-\u{13455}\u{13460}-\u{143FA}\u{14400}-\u{14646}\u{16100}-\u{16139}\u{16800}-\u{16A38}\u{16A40}-\u{16A5E}\u{16A60}-\u{16A69}\u{16A6E}-\u{16ABE}\u{16AC0}-\u{16AC9}\u{16AD0}-\u{16AED}\u{16AF0}-\u{16AF5}\u{16B00}-\u{16B45}\u{16B50}-\u{16B59}\u{16B5B}-\u{16B61}\u{16B63}-\u{16B77}\u{16B7D}-\u{16B8F}\u{16D40}-\u{16D79}\u{16E40}-\u{16E9A}\u{16EA0}-\u{16EB8}\u{16EBB}-\u{16ED3}\u{16F00}-\u{16F4A}\u{16F4F}-\u{16F87}\u{16F8F}-\u{16F9F}\u{16FE0}-\u{16FE4}\u{16FF0}-\u{16FF6}\u{17000}-\u{18CD5}\u{18CFF}-\u{18D1E}\u{18D80}-\u{18DF2}\u{1AFF0}-\u{1AFF3}\u{1AFF5}-\u{1AFFB}\u{1AFFD}\u{1AFFE}\u{1B000}-\u{1B122}\u{1B132}\u{1B150}-\u{1B152}\u{1B155}\u{1B164}-\u{1B167}\u{1B170}-\u{1B2FB}\u{1BC00}-\u{1BC6A}\u{1BC70}-\u{1BC7C}\u{1BC80}-\u{1BC88}\u{1BC90}-\u{1BC99}\u{1BC9C}-\u{1BCA3}\u{1CC00}-\u{1CCFC}\u{1CD00}-\u{1CEB3}\u{1CEBA}-\u{1CED0}\u{1CEE0}-\u{1CEF0}\u{1CF00}-\u{1CF2D}\u{1CF30}-\u{1CF46}\u{1CF50}-\u{1CFC3}\u{1D000}-\u{1D0F5}\u{1D100}-\u{1D126}\u{1D129}-\u{1D1EA}\u{1D200}-\u{1D245}\u{1D2C0}-\u{1D2D3}\u{1D2E0}-\u{1D2F3}\u{1D300}-\u{1D356}\u{1D360}-\u{1D378}\u{1D400}-\u{1D454}\u{1D456}-\u{1D49C}\u{1D49E}\u{1D49F}\u{1D4A2}\u{1D4A5}\u{1D4A6}\u{1D4A9}-\u{1D4AC}\u{1D4AE}-\u{1D4B9}\u{1D4BB}\u{1D4BD}-\u{1D4C3}\u{1D4C5}-\u{1D505}\u{1D507}-\u{1D50A}\u{1D50D}-\u{1D514}\u{1D516}-\u{1D51C}\u{1D51E}-\u{1D539}\u{1D53B}-\u{1D53E}\u{1D540}-\u{1D544}\u{1D546}\u{1D54A}-\u{1D550}\u{1D552}-\u{1D6A5}\u{1D6A8}-\u{1D7CB}\u{1D7CE}-\u{1DA8B}\u{1DA9B}-\u{1DA9F}\u{1DAA1}-\u{1DAAF}\u{1DF00}-\u{1DF1E}\u{1DF25}-\u{1DF2A}\u{1E000}-\u{1E006}\u{1E008}-\u{1E018}\u{1E01B}-\u{1E021}\u{1E023}\u{1E024}\u{1E026}-\u{1E02A}\u{1E030}-\u{1E06D}\u{1E08F}\u{1E100}-\u{1E12C}\u{1E130}-\u{1E13D}\u{1E140}-\u{1E149}\u{1E14E}\u{1E14F}\u{1E290}-\u{1E2AE}\u{1E2C0}-\u{1E2F9}\u{1E2FF}\u{1E4D0}-\u{1E4F9}\u{1E5D0}-\u{1E5FA}\u{1E5FF}\u{1E6C0}-\u{1E6DE}\u{1E6E0}-\u{1E6F5}\u{1E6FE}\u{1E6FF}\u{1E7E0}-\u{1E7E6}\u{1E7E8}-\u{1E7EB}\u{1E7ED}\u{1E7EE}\u{1E7F0}-\u{1E7FE}\u{1E8D0}-\u{1E8D6}\u{1E944}-\u{1E94A}\u{1EEF0}\u{1EEF1}\u{1F000}-\u{1F02B}\u{1F030}-\u{1F093}\u{1F0A0}-\u{1F0AE}\u{1F0B1}-\u{1F0BF}\u{1F0C1}-\u{1F0CF}\u{1F0D1}-\u{1F0F5}\u{1F100}-\u{1F1AD}\u{1F1E6}-\u{1F202}\u{1F210}-\u{1F23B}\u{1F240}-\u{1F248}\u{1F250}\u{1F251}\u{1F260}-\u{1F265}\u{1F300}-\u{1F6D8}\u{1F6DC}-\u{1F6EC}\u{1F6F0}-\u{1F6FC}\u{1F700}-\u{1F7D9}\u{1F7E0}-\u{1F7EB}\u{1F7F0}\u{1F800}-\u{1F80B}\u{1F810}-\u{1F847}\u{1F850}-\u{1F859}\u{1F860}-\u{1F887}\u{1F890}-\u{1F8AD}\u{1F8B0}-\u{1F8BB}\u{1F8C0}\u{1F8C1}\u{1F8D0}-\u{1F8D8}\u{1F900}-\u{1FA57}\u{1FA60}-\u{1FA6D}\u{1FA70}-\u{1FA7C}\u{1FA80}-\u{1FA8A}\u{1FA8E}-\u{1FAC6}\u{1FAC8}\u{1FACD}-\u{1FADC}\u{1FADF}-\u{1FAEA}\u{1FAEF}-\u{1FAF8}\u{1FB00}-\u{1FB92}\u{1FB94}-\u{1FBFA}\u{20000}-\u{2A6DF}\u{2A700}-\u{2B81D}\u{2B820}-\u{2CEAD}\u{2CEB0}-\u{2EBE0}\u{2EBF0}-\u{2EE5D}\u{2F800}-\u{2FA1D}\u{30000}-\u{3134A}\u{31350}-\u{33479}\u{E0001}\u{E0020}-\u{E007F}\u{E0100}-\u{E01EF}\u{F0000}-\u{FFFFD}\u{100000}-\u{10FFFD}]*$/u);
const bidiS6 = _qRegex(/[0-9A-Za-z\xAA\xB2\xB3\xB5\xB9\xBA\xC0-\xD6\xD8-\xF6\xF8-\u02B8\u02BB-\u02C1\u02D0\u02D1\u02E0-\u02E4\u02EE\u0370-\u0373\u0376\u0377\u037A-\u037D\u037F\u0386\u0388-\u038A\u038C\u038E-\u03A1\u03A3-\u03F5\u03F7-\u0482\u048A-\u052F\u0531-\u0556\u0559-\u0589\u06F0-\u06F9\u0903-\u0939\u093B\u093D-\u0940\u0949-\u094C\u094E-\u0950\u0958-\u0961\u0964-\u0980\u0982\u0983\u0985-\u098C\u098F\u0990\u0993-\u09A8\u09AA-\u09B0\u09B2\u09B6-\u09B9\u09BD-\u09C0\u09C7\u09C8\u09CB\u09CC\u09CE\u09D7\u09DC\u09DD\u09DF-\u09E1\u09E6-\u09F1\u09F4-\u09FA\u09FC\u09FD\u0A03\u0A05-\u0A0A\u0A0F\u0A10\u0A13-\u0A28\u0A2A-\u0A30\u0A32\u0A33\u0A35\u0A36\u0A38\u0A39\u0A3E-\u0A40\u0A59-\u0A5C\u0A5E\u0A66-\u0A6F\u0A72-\u0A74\u0A76\u0A83\u0A85-\u0A8D\u0A8F-\u0A91\u0A93-\u0AA8\u0AAA-\u0AB0\u0AB2\u0AB3\u0AB5-\u0AB9\u0ABD-\u0AC0\u0AC9\u0ACB\u0ACC\u0AD0\u0AE0\u0AE1\u0AE6-\u0AF0\u0AF9\u0B02\u0B03\u0B05-\u0B0C\u0B0F\u0B10\u0B13-\u0B28\u0B2A-\u0B30\u0B32\u0B33\u0B35-\u0B39\u0B3D\u0B3E\u0B40\u0B47\u0B48\u0B4B\u0B4C\u0B57\u0B5C\u0B5D\u0B5F-\u0B61\u0B66-\u0B77\u0B83\u0B85-\u0B8A\u0B8E-\u0B90\u0B92-\u0B95\u0B99\u0B9A\u0B9C\u0B9E\u0B9F\u0BA3\u0BA4\u0BA8-\u0BAA\u0BAE-\u0BB9\u0BBE\u0BBF\u0BC1\u0BC2\u0BC6-\u0BC8\u0BCA-\u0BCC\u0BD0\u0BD7\u0BE6-\u0BF2\u0C01-\u0C03\u0C05-\u0C0C\u0C0E-\u0C10\u0C12-\u0C28\u0C2A-\u0C39\u0C3D\u0C41-\u0C44\u0C58-\u0C5A\u0C5C\u0C5D\u0C60\u0C61\u0C66-\u0C6F\u0C77\u0C7F\u0C80\u0C82-\u0C8C\u0C8E-\u0C90\u0C92-\u0CA8\u0CAA-\u0CB3\u0CB5-\u0CB9\u0CBD-\u0CC4\u0CC6-\u0CC8\u0CCA\u0CCB\u0CD5\u0CD6\u0CDC-\u0CDE\u0CE0\u0CE1\u0CE6-\u0CEF\u0CF1-\u0CF3\u0D02-\u0D0C\u0D0E-\u0D10\u0D12-\u0D3A\u0D3D-\u0D40\u0D46-\u0D48\u0D4A-\u0D4C\u0D4E\u0D4F\u0D54-\u0D61\u0D66-\u0D7F\u0D82\u0D83\u0D85-\u0D96\u0D9A-\u0DB1\u0DB3-\u0DBB\u0DBD\u0DC0-\u0DC6\u0DCF-\u0DD1\u0DD8-\u0DDF\u0DE6-\u0DEF\u0DF2-\u0DF4\u0E01-\u0E30\u0E32\u0E33\u0E40-\u0E46\u0E4F-\u0E5B\u0E81\u0E82\u0E84\u0E86-\u0E8A\u0E8C-\u0EA3\u0EA5\u0EA7-\u0EB0\u0EB2\u0EB3\u0EBD\u0EC0-\u0EC4\u0EC6\u0ED0-\u0ED9\u0EDC-\u0EDF\u0F00-\u0F17\u0F1A-\u0F34\u0F36\u0F38\u0F3E-\u0F47\u0F49-\u0F6C\u0F7F\u0F85\u0F88-\u0F8C\u0FBE-\u0FC5\u0FC7-\u0FCC\u0FCE-\u0FDA\u1000-\u102C\u1031\u1038\u103B\u103C\u103F-\u1057\u105A-\u105D\u1061-\u1070\u1075-\u1081\u1083\u1084\u1087-\u108C\u108E-\u109C\u109E-\u10C5\u10C7\u10CD\u10D0-\u1248\u124A-\u124D\u1250-\u1256\u1258\u125A-\u125D\u1260-\u1288\u128A-\u128D\u1290-\u12B0\u12B2-\u12B5\u12B8-\u12BE\u12C0\u12C2-\u12C5\u12C8-\u12D6\u12D8-\u1310\u1312-\u1315\u1318-\u135A\u1360-\u137C\u1380-\u138F\u13A0-\u13F5\u13F8-\u13FD\u1401-\u167F\u1681-\u169A\u16A0-\u16F8\u1700-\u1711\u1715\u171F-\u1731\u1734-\u1736\u1740-\u1751\u1760-\u176C\u176E-\u1770\u1780-\u17B3\u17B6\u17BE-\u17C5\u17C7\u17C8\u17D4-\u17DA\u17DC\u17E0-\u17E9\u1810-\u1819\u1820-\u1878\u1880-\u1884\u1887-\u18A8\u18AA\u18B0-\u18F5\u1900-\u191E\u1923-\u1926\u1929-\u192B\u1930\u1931\u1933-\u1938\u1946-\u196D\u1970-\u1974\u1980-\u19AB\u19B0-\u19C9\u19D0-\u19DA\u1A00-\u1A16\u1A19\u1A1A\u1A1E-\u1A55\u1A57\u1A61\u1A63\u1A64\u1A6D-\u1A72\u1A80-\u1A89\u1A90-\u1A99\u1AA0-\u1AAD\u1B04-\u1B33\u1B35\u1B3B\u1B3D-\u1B41\u1B43-\u1B4C\u1B4E-\u1B6A\u1B74-\u1B7F\u1B82-\u1BA1\u1BA6\u1BA7\u1BAA\u1BAE-\u1BE5\u1BE7\u1BEA-\u1BEC\u1BEE\u1BF2\u1BF3\u1BFC-\u1C2B\u1C34\u1C35\u1C3B-\u1C49\u1C4D-\u1C8A\u1C90-\u1CBA\u1CBD-\u1CC7\u1CD3\u1CE1\u1CE9-\u1CEC\u1CEE-\u1CF3\u1CF5-\u1CF7\u1CFA\u1D00-\u1DBF\u1E00-\u1F15\u1F18-\u1F1D\u1F20-\u1F45\u1F48-\u1F4D\u1F50-\u1F57\u1F59\u1F5B\u1F5D\u1F5F-\u1F7D\u1F80-\u1FB4\u1FB6-\u1FBC\u1FBE\u1FC2-\u1FC4\u1FC6-\u1FCC\u1FD0-\u1FD3\u1FD6-\u1FDB\u1FE0-\u1FEC\u1FF2-\u1FF4\u1FF6-\u1FFC\u200E\u2070\u2071\u2074-\u2079\u207F-\u2089\u2090-\u209C\u2102\u2107\u210A-\u2113\u2115\u2119-\u211D\u2124\u2126\u2128\u212A-\u212D\u212F-\u2139\u213C-\u213F\u2145-\u2149\u214E\u214F\u2160-\u2188\u2336-\u237A\u2395\u2488-\u24E9\u26AC\u2800-\u28FF\u2C00-\u2CE4\u2CEB-\u2CEE\u2CF2\u2CF3\u2D00-\u2D25\u2D27\u2D2D\u2D30-\u2D67\u2D6F\u2D70\u2D80-\u2D96\u2DA0-\u2DA6\u2DA8-\u2DAE\u2DB0-\u2DB6\u2DB8-\u2DBE\u2DC0-\u2DC6\u2DC8-\u2DCE\u2DD0-\u2DD6\u2DD8-\u2DDE\u3005-\u3007\u3021-\u3029\u302E\u302F\u3031-\u3035\u3038-\u303C\u3041-\u3096\u309D-\u309F\u30A1-\u30FA\u30FC-\u30FF\u3105-\u312F\u3131-\u318E\u3190-\u31BF\u31F0-\u321C\u3220-\u324F\u3260-\u327B\u327F-\u32B0\u32C0-\u32CB\u32D0-\u3376\u337B-\u33DD\u33E0-\u33FE\u3400-\u4DBF\u4E00-\uA48C\uA4D0-\uA60C\uA610-\uA62B\uA640-\uA66E\uA680-\uA69D\uA6A0-\uA6EF\uA6F2-\uA6F7\uA722-\uA787\uA789-\uA7DC\uA7F1-\uA801\uA803-\uA805\uA807-\uA80A\uA80C-\uA824\uA827\uA830-\uA837\uA840-\uA873\uA880-\uA8C3\uA8CE-\uA8D9\uA8F2-\uA8FE\uA900-\uA925\uA92E-\uA946\uA952\uA953\uA95F-\uA97C\uA983-\uA9B2\uA9B4\uA9B5\uA9BA\uA9BB\uA9BE-\uA9CD\uA9CF-\uA9D9\uA9DE-\uA9E4\uA9E6-\uA9FE\uAA00-\uAA28\uAA2F\uAA30\uAA33\uAA34\uAA40-\uAA42\uAA44-\uAA4B\uAA4D\uAA50-\uAA59\uAA5C-\uAA7B\uAA7D-\uAAAF\uAAB1\uAAB5\uAAB6\uAAB9-\uAABD\uAAC0\uAAC2\uAADB-\uAAEB\uAAEE-\uAAF5\uAB01-\uAB06\uAB09-\uAB0E\uAB11-\uAB16\uAB20-\uAB26\uAB28-\uAB2E\uAB30-\uAB69\uAB70-\uABE4\uABE6\uABE7\uABE9-\uABEC\uABF0-\uABF9\uAC00-\uD7A3\uD7B0-\uD7C6\uD7CB-\uD7FB\uD800-\uFA6D\uFA70-\uFAD9\uFB00-\uFB06\uFB13-\uFB17\uFF10-\uFF19\uFF21-\uFF3A\uFF41-\uFF5A\uFF66-\uFFBE\uFFC2-\uFFC7\uFFCA-\uFFCF\uFFD2-\uFFD7\uFFDA-\uFFDC\u{10000}-\u{1000B}\u{1000D}-\u{10026}\u{10028}-\u{1003A}\u{1003C}\u{1003D}\u{1003F}-\u{1004D}\u{10050}-\u{1005D}\u{10080}-\u{100FA}\u{10100}\u{10102}\u{10107}-\u{10133}\u{10137}-\u{1013F}\u{1018D}\u{1018E}\u{101D0}-\u{101FC}\u{10280}-\u{1029C}\u{102A0}-\u{102D0}\u{102E1}-\u{102FB}\u{10300}-\u{10323}\u{1032D}-\u{1034A}\u{10350}-\u{10375}\u{10380}-\u{1039D}\u{1039F}-\u{103C3}\u{103C8}-\u{103D5}\u{10400}-\u{1049D}\u{104A0}-\u{104A9}\u{104B0}-\u{104D3}\u{104D8}-\u{104FB}\u{10500}-\u{10527}\u{10530}-\u{10563}\u{1056F}-\u{1057A}\u{1057C}-\u{1058A}\u{1058C}-\u{10592}\u{10594}\u{10595}\u{10597}-\u{105A1}\u{105A3}-\u{105B1}\u{105B3}-\u{105B9}\u{105BB}\u{105BC}\u{105C0}-\u{105F3}\u{10600}-\u{10736}\u{10740}-\u{10755}\u{10760}-\u{10767}\u{10780}-\u{10785}\u{10787}-\u{107B0}\u{107B2}-\u{107BA}\u{11000}\u{11002}-\u{11037}\u{11047}-\u{1104D}\u{11066}-\u{1106F}\u{11071}\u{11072}\u{11075}\u{11082}-\u{110B2}\u{110B7}\u{110B8}\u{110BB}-\u{110C1}\u{110CD}\u{110D0}-\u{110E8}\u{110F0}-\u{110F9}\u{11103}-\u{11126}\u{1112C}\u{11136}-\u{11147}\u{11150}-\u{11172}\u{11174}-\u{11176}\u{11182}-\u{111B5}\u{111BF}-\u{111C8}\u{111CD}\u{111CE}\u{111D0}-\u{111DF}\u{111E1}-\u{111F4}\u{11200}-\u{11211}\u{11213}-\u{1122E}\u{11232}\u{11233}\u{11235}\u{11238}-\u{1123D}\u{1123F}\u{11240}\u{11280}-\u{11286}\u{11288}\u{1128A}-\u{1128D}\u{1128F}-\u{1129D}\u{1129F}-\u{112A9}\u{112B0}-\u{112DE}\u{112E0}-\u{112E2}\u{112F0}-\u{112F9}\u{11302}\u{11303}\u{11305}-\u{1130C}\u{1130F}\u{11310}\u{11313}-\u{11328}\u{1132A}-\u{11330}\u{11332}\u{11333}\u{11335}-\u{11339}\u{1133D}-\u{1133F}\u{11341}-\u{11344}\u{11347}\u{11348}\u{1134B}-\u{1134D}\u{11350}\u{11357}\u{1135D}-\u{11363}\u{11380}-\u{11389}\u{1138B}\u{1138E}\u{11390}-\u{113B5}\u{113B7}-\u{113BA}\u{113C2}\u{113C5}\u{113C7}-\u{113CA}\u{113CC}\u{113CD}\u{113CF}\u{113D1}\u{113D3}-\u{113D5}\u{113D7}\u{113D8}\u{11400}-\u{11437}\u{11440}\u{11441}\u{11445}\u{11447}-\u{1145B}\u{1145D}\u{1145F}-\u{11461}\u{11480}-\u{114B2}\u{114B9}\u{114BB}-\u{114BE}\u{114C1}\u{114C4}-\u{114C7}\u{114D0}-\u{114D9}\u{11580}-\u{115B1}\u{115B8}-\u{115BB}\u{115BE}\u{115C1}-\u{115DB}\u{11600}-\u{11632}\u{1163B}\u{1163C}\u{1163E}\u{11641}-\u{11644}\u{11650}-\u{11659}\u{11680}-\u{116AA}\u{116AC}\u{116AE}\u{116AF}\u{116B6}\u{116B8}\u{116B9}\u{116C0}-\u{116C9}\u{116D0}-\u{116E3}\u{11700}-\u{1171A}\u{1171E}\u{11720}\u{11721}\u{11726}\u{11730}-\u{11746}\u{11800}-\u{1182E}\u{11838}\u{1183B}\u{118A0}-\u{118F2}\u{118FF}-\u{11906}\u{11909}\u{1190C}-\u{11913}\u{11915}\u{11916}\u{11918}-\u{11935}\u{11937}\u{11938}\u{1193D}\u{1193F}-\u{11942}\u{11944}-\u{11946}\u{11950}-\u{11959}\u{119A0}-\u{119A7}\u{119AA}-\u{119D3}\u{119DC}-\u{119DF}\u{119E1}-\u{119E4}\u{11A00}\u{11A07}\u{11A08}\u{11A0B}-\u{11A32}\u{11A39}\u{11A3A}\u{11A3F}-\u{11A46}\u{11A50}\u{11A57}\u{11A58}\u{11A5C}-\u{11A89}\u{11A97}\u{11A9A}-\u{11AA2}\u{11AB0}-\u{11AF8}\u{11B00}-\u{11B09}\u{11B61}\u{11B65}\u{11B67}\u{11BC0}-\u{11BE1}\u{11BF0}-\u{11BF9}\u{11C00}-\u{11C08}\u{11C0A}-\u{11C2F}\u{11C3E}-\u{11C45}\u{11C50}-\u{11C6C}\u{11C70}-\u{11C8F}\u{11CA9}\u{11CB1}\u{11CB4}\u{11D00}-\u{11D06}\u{11D08}\u{11D09}\u{11D0B}-\u{11D30}\u{11D46}\u{11D50}-\u{11D59}\u{11D60}-\u{11D65}\u{11D67}\u{11D68}\u{11D6A}-\u{11D8E}\u{11D93}\u{11D94}\u{11D96}\u{11D98}\u{11DA0}-\u{11DA9}\u{11DB0}-\u{11DDB}\u{11DE0}-\u{11DE9}\u{11EE0}-\u{11EF2}\u{11EF5}-\u{11EF8}\u{11F02}-\u{11F10}\u{11F12}-\u{11F35}\u{11F3E}\u{11F3F}\u{11F41}\u{11F43}-\u{11F59}\u{11FB0}\u{11FC0}-\u{11FD4}\u{11FFF}-\u{12399}\u{12400}-\u{1246E}\u{12470}-\u{12474}\u{12480}-\u{12543}\u{12F90}-\u{12FF2}\u{13000}-\u{1343F}\u{13441}-\u{13446}\u{13460}-\u{143FA}\u{14400}-\u{14646}\u{16100}-\u{1611D}\u{1612A}-\u{1612C}\u{16130}-\u{16139}\u{16800}-\u{16A38}\u{16A40}-\u{16A5E}\u{16A60}-\u{16A69}\u{16A6E}-\u{16ABE}\u{16AC0}-\u{16AC9}\u{16AD0}-\u{16AED}\u{16AF5}\u{16B00}-\u{16B2F}\u{16B37}-\u{16B45}\u{16B50}-\u{16B59}\u{16B5B}-\u{16B61}\u{16B63}-\u{16B77}\u{16B7D}-\u{16B8F}\u{16D40}-\u{16D79}\u{16E40}-\u{16E9A}\u{16EA0}-\u{16EB8}\u{16EBB}-\u{16ED3}\u{16F00}-\u{16F4A}\u{16F50}-\u{16F87}\u{16F93}-\u{16F9F}\u{16FE0}\u{16FE1}\u{16FE3}\u{16FF0}-\u{16FF6}\u{17000}-\u{18CD5}\u{18CFF}-\u{18D1E}\u{18D80}-\u{18DF2}\u{1AFF0}-\u{1AFF3}\u{1AFF5}-\u{1AFFB}\u{1AFFD}\u{1AFFE}\u{1B000}-\u{1B122}\u{1B132}\u{1B150}-\u{1B152}\u{1B155}\u{1B164}-\u{1B167}\u{1B170}-\u{1B2FB}\u{1BC00}-\u{1BC6A}\u{1BC70}-\u{1BC7C}\u{1BC80}-\u{1BC88}\u{1BC90}-\u{1BC99}\u{1BC9C}\u{1BC9F}\u{1CCD6}-\u{1CCF9}\u{1CF50}-\u{1CFC3}\u{1D000}-\u{1D0F5}\u{1D100}-\u{1D126}\u{1D129}-\u{1D166}\u{1D16A}-\u{1D172}\u{1D183}\u{1D184}\u{1D18C}-\u{1D1A9}\u{1D1AE}-\u{1D1E8}\u{1D2C0}-\u{1D2D3}\u{1D2E0}-\u{1D2F3}\u{1D360}-\u{1D378}\u{1D400}-\u{1D454}\u{1D456}-\u{1D49C}\u{1D49E}\u{1D49F}\u{1D4A2}\u{1D4A5}\u{1D4A6}\u{1D4A9}-\u{1D4AC}\u{1D4AE}-\u{1D4B9}\u{1D4BB}\u{1D4BD}-\u{1D4C3}\u{1D4C5}-\u{1D505}\u{1D507}-\u{1D50A}\u{1D50D}-\u{1D514}\u{1D516}-\u{1D51C}\u{1D51E}-\u{1D539}\u{1D53B}-\u{1D53E}\u{1D540}-\u{1D544}\u{1D546}\u{1D54A}-\u{1D550}\u{1D552}-\u{1D6A5}\u{1D6A8}-\u{1D6C0}\u{1D6C2}-\u{1D6DA}\u{1D6DC}-\u{1D6FA}\u{1D6FC}-\u{1D714}\u{1D716}-\u{1D734}\u{1D736}-\u{1D74E}\u{1D750}-\u{1D76E}\u{1D770}-\u{1D788}\u{1D78A}-\u{1D7A8}\u{1D7AA}-\u{1D7C2}\u{1D7C4}-\u{1D7CB}\u{1D7CE}-\u{1D9FF}\u{1DA37}-\u{1DA3A}\u{1DA6D}-\u{1DA74}\u{1DA76}-\u{1DA83}\u{1DA85}-\u{1DA8B}\u{1DF00}-\u{1DF1E}\u{1DF25}-\u{1DF2A}\u{1E030}-\u{1E06D}\u{1E100}-\u{1E12C}\u{1E137}-\u{1E13D}\u{1E140}-\u{1E149}\u{1E14E}\u{1E14F}\u{1E290}-\u{1E2AD}\u{1E2C0}-\u{1E2EB}\u{1E2F0}-\u{1E2F9}\u{1E4D0}-\u{1E4EB}\u{1E4F0}-\u{1E4F9}\u{1E5D0}-\u{1E5ED}\u{1E5F0}-\u{1E5FA}\u{1E5FF}\u{1E6C0}-\u{1E6DE}\u{1E6E0}-\u{1E6E2}\u{1E6E4}\u{1E6E5}\u{1E6E7}-\u{1E6ED}\u{1E6F0}-\u{1E6F4}\u{1E6FE}\u{1E6FF}\u{1E7E0}-\u{1E7E6}\u{1E7E8}-\u{1E7EB}\u{1E7ED}\u{1E7EE}\u{1E7F0}-\u{1E7FE}\u{1F100}-\u{1F10A}\u{1F110}-\u{1F12E}\u{1F130}-\u{1F169}\u{1F170}-\u{1F1AC}\u{1F1E6}-\u{1F202}\u{1F210}-\u{1F23B}\u{1F240}-\u{1F248}\u{1F250}\u{1F251}\u{1FBF0}-\u{1FBF9}\u{20000}-\u{2A6DF}\u{2A700}-\u{2B81D}\u{2B820}-\u{2CEAD}\u{2CEB0}-\u{2EBE0}\u{2EBF0}-\u{2EE5D}\u{2F800}-\u{2FA1D}\u{30000}-\u{3134A}\u{31350}-\u{33479}\u{F0000}-\u{FFFFD}\u{100000}-\u{10FFFD}][\u0300-\u036F\u0483-\u0489\u0591-\u05BD\u05BF\u05C1\u05C2\u05C4\u05C5\u05C7\u0610-\u061A\u064B-\u065F\u0670\u06D6-\u06DC\u06DF-\u06E4\u06E7\u06E8\u06EA-\u06ED\u0711\u0730-\u074A\u07A6-\u07B0\u07EB-\u07F3\u07FD\u0816-\u0819\u081B-\u0823\u0825-\u0827\u0829-\u082D\u0859-\u085B\u0897-\u089F\u08CA-\u08E1\u08E3-\u0902\u093A\u093C\u0941-\u0948\u094D\u0951-\u0957\u0962\u0963\u0981\u09BC\u09C1-\u09C4\u09CD\u09E2\u09E3\u09FE\u0A01\u0A02\u0A3C\u0A41\u0A42\u0A47\u0A48\u0A4B-\u0A4D\u0A51\u0A70\u0A71\u0A75\u0A81\u0A82\u0ABC\u0AC1-\u0AC5\u0AC7\u0AC8\u0ACD\u0AE2\u0AE3\u0AFA-\u0AFF\u0B01\u0B3C\u0B3F\u0B41-\u0B44\u0B4D\u0B55\u0B56\u0B62\u0B63\u0B82\u0BC0\u0BCD\u0C00\u0C04\u0C3C\u0C3E-\u0C40\u0C46-\u0C48\u0C4A-\u0C4D\u0C55\u0C56\u0C62\u0C63\u0C81\u0CBC\u0CCC\u0CCD\u0CE2\u0CE3\u0D00\u0D01\u0D3B\u0D3C\u0D41-\u0D44\u0D4D\u0D62\u0D63\u0D81\u0DCA\u0DD2-\u0DD4\u0DD6\u0E31\u0E34-\u0E3A\u0E47-\u0E4E\u0EB1\u0EB4-\u0EBC\u0EC8-\u0ECE\u0F18\u0F19\u0F35\u0F37\u0F39\u0F71-\u0F7E\u0F80-\u0F84\u0F86\u0F87\u0F8D-\u0F97\u0F99-\u0FBC\u0FC6\u102D-\u1030\u1032-\u1037\u1039\u103A\u103D\u103E\u1058\u1059\u105E-\u1060\u1071-\u1074\u1082\u1085\u1086\u108D\u109D\u135D-\u135F\u1712-\u1714\u1732\u1733\u1752\u1753\u1772\u1773\u17B4\u17B5\u17B7-\u17BD\u17C6\u17C9-\u17D3\u17DD\u180B-\u180D\u180F\u1885\u1886\u18A9\u1920-\u1922\u1927\u1928\u1932\u1939-\u193B\u1A17\u1A18\u1A1B\u1A56\u1A58-\u1A5E\u1A60\u1A62\u1A65-\u1A6C\u1A73-\u1A7C\u1A7F\u1AB0-\u1ADD\u1AE0-\u1AEB\u1B00-\u1B03\u1B34\u1B36-\u1B3A\u1B3C\u1B42\u1B6B-\u1B73\u1B80\u1B81\u1BA2-\u1BA5\u1BA8\u1BA9\u1BAB-\u1BAD\u1BE6\u1BE8\u1BE9\u1BED\u1BEF-\u1BF1\u1C2C-\u1C33\u1C36\u1C37\u1CD0-\u1CD2\u1CD4-\u1CE0\u1CE2-\u1CE8\u1CED\u1CF4\u1CF8\u1CF9\u1DC0-\u1DFF\u20D0-\u20F0\u2CEF-\u2CF1\u2D7F\u2DE0-\u2DFF\u302A-\u302D\u3099\u309A\uA66F-\uA672\uA674-\uA67D\uA69E\uA69F\uA6F0\uA6F1\uA802\uA806\uA80B\uA825\uA826\uA82C\uA8C4\uA8C5\uA8E0-\uA8F1\uA8FF\uA926-\uA92D\uA947-\uA951\uA980-\uA982\uA9B3\uA9B6-\uA9B9\uA9BC\uA9BD\uA9E5\uAA29-\uAA2E\uAA31\uAA32\uAA35\uAA36\uAA43\uAA4C\uAA7C\uAAB0\uAAB2-\uAAB4\uAAB7\uAAB8\uAABE\uAABF\uAAC1\uAAEC\uAAED\uAAF6\uABE5\uABE8\uABED\uFB1E\uFE00-\uFE0F\uFE20-\uFE2F\u{101FD}\u{102E0}\u{10376}-\u{1037A}\u{10A01}-\u{10A03}\u{10A05}\u{10A06}\u{10A0C}-\u{10A0F}\u{10A38}-\u{10A3A}\u{10A3F}\u{10AE5}\u{10AE6}\u{10D24}-\u{10D27}\u{10D69}-\u{10D6D}\u{10EAB}\u{10EAC}\u{10EFA}-\u{10EFF}\u{10F46}-\u{10F50}\u{10F82}-\u{10F85}\u{11001}\u{11038}-\u{11046}\u{11070}\u{11073}\u{11074}\u{1107F}-\u{11081}\u{110B3}-\u{110B6}\u{110B9}\u{110BA}\u{110C2}\u{11100}-\u{11102}\u{11127}-\u{1112B}\u{1112D}-\u{11134}\u{11173}\u{11180}\u{11181}\u{111B6}-\u{111BE}\u{111C9}-\u{111CC}\u{111CF}\u{1122F}-\u{11231}\u{11234}\u{11236}\u{11237}\u{1123E}\u{11241}\u{112DF}\u{112E3}-\u{112EA}\u{11300}\u{11301}\u{1133B}\u{1133C}\u{11340}\u{11366}-\u{1136C}\u{11370}-\u{11374}\u{113BB}-\u{113C0}\u{113CE}\u{113D0}\u{113D2}\u{113E1}\u{113E2}\u{11438}-\u{1143F}\u{11442}-\u{11444}\u{11446}\u{1145E}\u{114B3}-\u{114B8}\u{114BA}\u{114BF}\u{114C0}\u{114C2}\u{114C3}\u{115B2}-\u{115B5}\u{115BC}\u{115BD}\u{115BF}\u{115C0}\u{115DC}\u{115DD}\u{11633}-\u{1163A}\u{1163D}\u{1163F}\u{11640}\u{116AB}\u{116AD}\u{116B0}-\u{116B5}\u{116B7}\u{1171D}\u{1171F}\u{11722}-\u{11725}\u{11727}-\u{1172B}\u{1182F}-\u{11837}\u{11839}\u{1183A}\u{1193B}\u{1193C}\u{1193E}\u{11943}\u{119D4}-\u{119D7}\u{119DA}\u{119DB}\u{119E0}\u{11A01}-\u{11A06}\u{11A09}\u{11A0A}\u{11A33}-\u{11A38}\u{11A3B}-\u{11A3E}\u{11A47}\u{11A51}-\u{11A56}\u{11A59}-\u{11A5B}\u{11A8A}-\u{11A96}\u{11A98}\u{11A99}\u{11B60}\u{11B62}-\u{11B64}\u{11B66}\u{11C30}-\u{11C36}\u{11C38}-\u{11C3D}\u{11C92}-\u{11CA7}\u{11CAA}-\u{11CB0}\u{11CB2}\u{11CB3}\u{11CB5}\u{11CB6}\u{11D31}-\u{11D36}\u{11D3A}\u{11D3C}\u{11D3D}\u{11D3F}-\u{11D45}\u{11D47}\u{11D90}\u{11D91}\u{11D95}\u{11D97}\u{11EF3}\u{11EF4}\u{11F00}\u{11F01}\u{11F36}-\u{11F3A}\u{11F40}\u{11F42}\u{11F5A}\u{13440}\u{13447}-\u{13455}\u{1611E}-\u{16129}\u{1612D}-\u{1612F}\u{16AF0}-\u{16AF4}\u{16B30}-\u{16B36}\u{16F4F}\u{16F8F}-\u{16F92}\u{16FE4}\u{1BC9D}\u{1BC9E}\u{1CF00}-\u{1CF2D}\u{1CF30}-\u{1CF46}\u{1D167}-\u{1D169}\u{1D17B}-\u{1D182}\u{1D185}-\u{1D18B}\u{1D1AA}-\u{1D1AD}\u{1D242}-\u{1D244}\u{1DA00}-\u{1DA36}\u{1DA3B}-\u{1DA6C}\u{1DA75}\u{1DA84}\u{1DA9B}-\u{1DA9F}\u{1DAA1}-\u{1DAAF}\u{1E000}-\u{1E006}\u{1E008}-\u{1E018}\u{1E01B}-\u{1E021}\u{1E023}\u{1E024}\u{1E026}-\u{1E02A}\u{1E08F}\u{1E130}-\u{1E136}\u{1E2AE}\u{1E2EC}-\u{1E2EF}\u{1E4EC}-\u{1E4EF}\u{1E5EE}\u{1E5EF}\u{1E6E3}\u{1E6E6}\u{1E6EE}\u{1E6EF}\u{1E6F5}\u{1E8D0}-\u{1E8D6}\u{1E944}-\u{1E94A}\u{E0100}-\u{E01EF}]*$/u);

module.exports = _qObject({
    combiningMarks,
  combiningClassVirama,
  validZWNJ,
  bidiDomain,
  bidiS1LTR,
  bidiS1RTL,
  bidiS2,
  bidiS3,
  bidiS4EN,
  bidiS4AN,
  bidiS5,
  bidiS6
  });

if(exports.implementation)setProto(exports.implementation.prototype,null);

};
factories["tr46/lib/mappingTable.json"]=function(require,module,exports){
const {Object,Array,String,Number,Boolean,Math,Reflect,RegExp,Set,Map,WeakMap,WeakSet,Symbol,Uint8Array,ArrayBuffer,SharedArrayBuffer,DataView,TypeError,RangeError,Error,TextEncoder,TextDecoder,Promise,parseInt,isNaN}=globals;
module.exports = _qArray([_qArray([_qArray([0,44]),2]),_qArray([_qArray([45,46]),2]),_qArray([47,2]),_qArray([_qArray([48,57]),2]),_qArray([_qArray([58,64]),2]),_qArray([65,1,"a"]),_qArray([66,1,"b"]),_qArray([67,1,"c"]),_qArray([68,1,"d"]),_qArray([69,1,"e"]),_qArray([70,1,"f"]),_qArray([71,1,"g"]),_qArray([72,1,"h"]),_qArray([73,1,"i"]),_qArray([74,1,"j"]),_qArray([75,1,"k"]),_qArray([76,1,"l"]),_qArray([77,1,"m"]),_qArray([78,1,"n"]),_qArray([79,1,"o"]),_qArray([80,1,"p"]),_qArray([81,1,"q"]),_qArray([82,1,"r"]),_qArray([83,1,"s"]),_qArray([84,1,"t"]),_qArray([85,1,"u"]),_qArray([86,1,"v"]),_qArray([87,1,"w"]),_qArray([88,1,"x"]),_qArray([89,1,"y"]),_qArray([90,1,"z"]),_qArray([_qArray([91,96]),2]),_qArray([_qArray([97,122]),2]),_qArray([_qArray([123,127]),2]),_qArray([_qArray([128,159]),3]),_qArray([160,1," "]),_qArray([_qArray([161,167]),2]),_qArray([168,1," ̈"]),_qArray([169,2]),_qArray([170,1,"a"]),_qArray([_qArray([171,172]),2]),_qArray([173,7]),_qArray([174,2]),_qArray([175,1," ̄"]),_qArray([_qArray([176,177]),2]),_qArray([178,1,"2"]),_qArray([179,1,"3"]),_qArray([180,1," ́"]),_qArray([181,1,"μ"]),_qArray([182,2]),_qArray([183,2]),_qArray([184,1," ̧"]),_qArray([185,1,"1"]),_qArray([186,1,"o"]),_qArray([187,2]),_qArray([188,1,"1⁄4"]),_qArray([189,1,"1⁄2"]),_qArray([190,1,"3⁄4"]),_qArray([191,2]),_qArray([192,1,"à"]),_qArray([193,1,"á"]),_qArray([194,1,"â"]),_qArray([195,1,"ã"]),_qArray([196,1,"ä"]),_qArray([197,1,"å"]),_qArray([198,1,"æ"]),_qArray([199,1,"ç"]),_qArray([200,1,"è"]),_qArray([201,1,"é"]),_qArray([202,1,"ê"]),_qArray([203,1,"ë"]),_qArray([204,1,"ì"]),_qArray([205,1,"í"]),_qArray([206,1,"î"]),_qArray([207,1,"ï"]),_qArray([208,1,"ð"]),_qArray([209,1,"ñ"]),_qArray([210,1,"ò"]),_qArray([211,1,"ó"]),_qArray([212,1,"ô"]),_qArray([213,1,"õ"]),_qArray([214,1,"ö"]),_qArray([215,2]),_qArray([216,1,"ø"]),_qArray([217,1,"ù"]),_qArray([218,1,"ú"]),_qArray([219,1,"û"]),_qArray([220,1,"ü"]),_qArray([221,1,"ý"]),_qArray([222,1,"þ"]),_qArray([223,6,"ss"]),_qArray([_qArray([224,246]),2]),_qArray([247,2]),_qArray([_qArray([248,255]),2]),_qArray([256,1,"ā"]),_qArray([257,2]),_qArray([258,1,"ă"]),_qArray([259,2]),_qArray([260,1,"ą"]),_qArray([261,2]),_qArray([262,1,"ć"]),_qArray([263,2]),_qArray([264,1,"ĉ"]),_qArray([265,2]),_qArray([266,1,"ċ"]),_qArray([267,2]),_qArray([268,1,"č"]),_qArray([269,2]),_qArray([270,1,"ď"]),_qArray([271,2]),_qArray([272,1,"đ"]),_qArray([273,2]),_qArray([274,1,"ē"]),_qArray([275,2]),_qArray([276,1,"ĕ"]),_qArray([277,2]),_qArray([278,1,"ė"]),_qArray([279,2]),_qArray([280,1,"ę"]),_qArray([281,2]),_qArray([282,1,"ě"]),_qArray([283,2]),_qArray([284,1,"ĝ"]),_qArray([285,2]),_qArray([286,1,"ğ"]),_qArray([287,2]),_qArray([288,1,"ġ"]),_qArray([289,2]),_qArray([290,1,"ģ"]),_qArray([291,2]),_qArray([292,1,"ĥ"]),_qArray([293,2]),_qArray([294,1,"ħ"]),_qArray([295,2]),_qArray([296,1,"ĩ"]),_qArray([297,2]),_qArray([298,1,"ī"]),_qArray([299,2]),_qArray([300,1,"ĭ"]),_qArray([301,2]),_qArray([302,1,"į"]),_qArray([303,2]),_qArray([304,1,"i̇"]),_qArray([305,2]),_qArray([_qArray([306,307]),1,"ij"]),_qArray([308,1,"ĵ"]),_qArray([309,2]),_qArray([310,1,"ķ"]),_qArray([_qArray([311,312]),2]),_qArray([313,1,"ĺ"]),_qArray([314,2]),_qArray([315,1,"ļ"]),_qArray([316,2]),_qArray([317,1,"ľ"]),_qArray([318,2]),_qArray([_qArray([319,320]),1,"l·"]),_qArray([321,1,"ł"]),_qArray([322,2]),_qArray([323,1,"ń"]),_qArray([324,2]),_qArray([325,1,"ņ"]),_qArray([326,2]),_qArray([327,1,"ň"]),_qArray([328,2]),_qArray([329,1,"ʼn"]),_qArray([330,1,"ŋ"]),_qArray([331,2]),_qArray([332,1,"ō"]),_qArray([333,2]),_qArray([334,1,"ŏ"]),_qArray([335,2]),_qArray([336,1,"ő"]),_qArray([337,2]),_qArray([338,1,"œ"]),_qArray([339,2]),_qArray([340,1,"ŕ"]),_qArray([341,2]),_qArray([342,1,"ŗ"]),_qArray([343,2]),_qArray([344,1,"ř"]),_qArray([345,2]),_qArray([346,1,"ś"]),_qArray([347,2]),_qArray([348,1,"ŝ"]),_qArray([349,2]),_qArray([350,1,"ş"]),_qArray([351,2]),_qArray([352,1,"š"]),_qArray([353,2]),_qArray([354,1,"ţ"]),_qArray([355,2]),_qArray([356,1,"ť"]),_qArray([357,2]),_qArray([358,1,"ŧ"]),_qArray([359,2]),_qArray([360,1,"ũ"]),_qArray([361,2]),_qArray([362,1,"ū"]),_qArray([363,2]),_qArray([364,1,"ŭ"]),_qArray([365,2]),_qArray([366,1,"ů"]),_qArray([367,2]),_qArray([368,1,"ű"]),_qArray([369,2]),_qArray([370,1,"ų"]),_qArray([371,2]),_qArray([372,1,"ŵ"]),_qArray([373,2]),_qArray([374,1,"ŷ"]),_qArray([375,2]),_qArray([376,1,"ÿ"]),_qArray([377,1,"ź"]),_qArray([378,2]),_qArray([379,1,"ż"]),_qArray([380,2]),_qArray([381,1,"ž"]),_qArray([382,2]),_qArray([383,1,"s"]),_qArray([384,2]),_qArray([385,1,"ɓ"]),_qArray([386,1,"ƃ"]),_qArray([387,2]),_qArray([388,1,"ƅ"]),_qArray([389,2]),_qArray([390,1,"ɔ"]),_qArray([391,1,"ƈ"]),_qArray([392,2]),_qArray([393,1,"ɖ"]),_qArray([394,1,"ɗ"]),_qArray([395,1,"ƌ"]),_qArray([_qArray([396,397]),2]),_qArray([398,1,"ǝ"]),_qArray([399,1,"ə"]),_qArray([400,1,"ɛ"]),_qArray([401,1,"ƒ"]),_qArray([402,2]),_qArray([403,1,"ɠ"]),_qArray([404,1,"ɣ"]),_qArray([405,2]),_qArray([406,1,"ɩ"]),_qArray([407,1,"ɨ"]),_qArray([408,1,"ƙ"]),_qArray([_qArray([409,411]),2]),_qArray([412,1,"ɯ"]),_qArray([413,1,"ɲ"]),_qArray([414,2]),_qArray([415,1,"ɵ"]),_qArray([416,1,"ơ"]),_qArray([417,2]),_qArray([418,1,"ƣ"]),_qArray([419,2]),_qArray([420,1,"ƥ"]),_qArray([421,2]),_qArray([422,1,"ʀ"]),_qArray([423,1,"ƨ"]),_qArray([424,2]),_qArray([425,1,"ʃ"]),_qArray([_qArray([426,427]),2]),_qArray([428,1,"ƭ"]),_qArray([429,2]),_qArray([430,1,"ʈ"]),_qArray([431,1,"ư"]),_qArray([432,2]),_qArray([433,1,"ʊ"]),_qArray([434,1,"ʋ"]),_qArray([435,1,"ƴ"]),_qArray([436,2]),_qArray([437,1,"ƶ"]),_qArray([438,2]),_qArray([439,1,"ʒ"]),_qArray([440,1,"ƹ"]),_qArray([_qArray([441,443]),2]),_qArray([444,1,"ƽ"]),_qArray([_qArray([445,451]),2]),_qArray([_qArray([452,454]),1,"dž"]),_qArray([_qArray([455,457]),1,"lj"]),_qArray([_qArray([458,460]),1,"nj"]),_qArray([461,1,"ǎ"]),_qArray([462,2]),_qArray([463,1,"ǐ"]),_qArray([464,2]),_qArray([465,1,"ǒ"]),_qArray([466,2]),_qArray([467,1,"ǔ"]),_qArray([468,2]),_qArray([469,1,"ǖ"]),_qArray([470,2]),_qArray([471,1,"ǘ"]),_qArray([472,2]),_qArray([473,1,"ǚ"]),_qArray([474,2]),_qArray([475,1,"ǜ"]),_qArray([_qArray([476,477]),2]),_qArray([478,1,"ǟ"]),_qArray([479,2]),_qArray([480,1,"ǡ"]),_qArray([481,2]),_qArray([482,1,"ǣ"]),_qArray([483,2]),_qArray([484,1,"ǥ"]),_qArray([485,2]),_qArray([486,1,"ǧ"]),_qArray([487,2]),_qArray([488,1,"ǩ"]),_qArray([489,2]),_qArray([490,1,"ǫ"]),_qArray([491,2]),_qArray([492,1,"ǭ"]),_qArray([493,2]),_qArray([494,1,"ǯ"]),_qArray([_qArray([495,496]),2]),_qArray([_qArray([497,499]),1,"dz"]),_qArray([500,1,"ǵ"]),_qArray([501,2]),_qArray([502,1,"ƕ"]),_qArray([503,1,"ƿ"]),_qArray([504,1,"ǹ"]),_qArray([505,2]),_qArray([506,1,"ǻ"]),_qArray([507,2]),_qArray([508,1,"ǽ"]),_qArray([509,2]),_qArray([510,1,"ǿ"]),_qArray([511,2]),_qArray([512,1,"ȁ"]),_qArray([513,2]),_qArray([514,1,"ȃ"]),_qArray([515,2]),_qArray([516,1,"ȅ"]),_qArray([517,2]),_qArray([518,1,"ȇ"]),_qArray([519,2]),_qArray([520,1,"ȉ"]),_qArray([521,2]),_qArray([522,1,"ȋ"]),_qArray([523,2]),_qArray([524,1,"ȍ"]),_qArray([525,2]),_qArray([526,1,"ȏ"]),_qArray([527,2]),_qArray([528,1,"ȑ"]),_qArray([529,2]),_qArray([530,1,"ȓ"]),_qArray([531,2]),_qArray([532,1,"ȕ"]),_qArray([533,2]),_qArray([534,1,"ȗ"]),_qArray([535,2]),_qArray([536,1,"ș"]),_qArray([537,2]),_qArray([538,1,"ț"]),_qArray([539,2]),_qArray([540,1,"ȝ"]),_qArray([541,2]),_qArray([542,1,"ȟ"]),_qArray([543,2]),_qArray([544,1,"ƞ"]),_qArray([545,2]),_qArray([546,1,"ȣ"]),_qArray([547,2]),_qArray([548,1,"ȥ"]),_qArray([549,2]),_qArray([550,1,"ȧ"]),_qArray([551,2]),_qArray([552,1,"ȩ"]),_qArray([553,2]),_qArray([554,1,"ȫ"]),_qArray([555,2]),_qArray([556,1,"ȭ"]),_qArray([557,2]),_qArray([558,1,"ȯ"]),_qArray([559,2]),_qArray([560,1,"ȱ"]),_qArray([561,2]),_qArray([562,1,"ȳ"]),_qArray([563,2]),_qArray([_qArray([564,566]),2]),_qArray([_qArray([567,569]),2]),_qArray([570,1,"ⱥ"]),_qArray([571,1,"ȼ"]),_qArray([572,2]),_qArray([573,1,"ƚ"]),_qArray([574,1,"ⱦ"]),_qArray([_qArray([575,576]),2]),_qArray([577,1,"ɂ"]),_qArray([578,2]),_qArray([579,1,"ƀ"]),_qArray([580,1,"ʉ"]),_qArray([581,1,"ʌ"]),_qArray([582,1,"ɇ"]),_qArray([583,2]),_qArray([584,1,"ɉ"]),_qArray([585,2]),_qArray([586,1,"ɋ"]),_qArray([587,2]),_qArray([588,1,"ɍ"]),_qArray([589,2]),_qArray([590,1,"ɏ"]),_qArray([591,2]),_qArray([_qArray([592,680]),2]),_qArray([_qArray([681,685]),2]),_qArray([_qArray([686,687]),2]),_qArray([688,1,"h"]),_qArray([689,1,"ɦ"]),_qArray([690,1,"j"]),_qArray([691,1,"r"]),_qArray([692,1,"ɹ"]),_qArray([693,1,"ɻ"]),_qArray([694,1,"ʁ"]),_qArray([695,1,"w"]),_qArray([696,1,"y"]),_qArray([_qArray([697,705]),2]),_qArray([_qArray([706,709]),2]),_qArray([_qArray([710,721]),2]),_qArray([_qArray([722,727]),2]),_qArray([728,1," ̆"]),_qArray([729,1," ̇"]),_qArray([730,1," ̊"]),_qArray([731,1," ̨"]),_qArray([732,1," ̃"]),_qArray([733,1," ̋"]),_qArray([734,2]),_qArray([735,2]),_qArray([736,1,"ɣ"]),_qArray([737,1,"l"]),_qArray([738,1,"s"]),_qArray([739,1,"x"]),_qArray([740,1,"ʕ"]),_qArray([_qArray([741,745]),2]),_qArray([_qArray([746,747]),2]),_qArray([748,2]),_qArray([749,2]),_qArray([750,2]),_qArray([_qArray([751,767]),2]),_qArray([_qArray([768,831]),2]),_qArray([832,1,"̀"]),_qArray([833,1,"́"]),_qArray([834,2]),_qArray([835,1,"̓"]),_qArray([836,1,"̈́"]),_qArray([837,1,"ι"]),_qArray([_qArray([838,846]),2]),_qArray([847,7]),_qArray([_qArray([848,855]),2]),_qArray([_qArray([856,860]),2]),_qArray([_qArray([861,863]),2]),_qArray([_qArray([864,865]),2]),_qArray([866,2]),_qArray([_qArray([867,879]),2]),_qArray([880,1,"ͱ"]),_qArray([881,2]),_qArray([882,1,"ͳ"]),_qArray([883,2]),_qArray([884,1,"ʹ"]),_qArray([885,2]),_qArray([886,1,"ͷ"]),_qArray([887,2]),_qArray([_qArray([888,889]),3]),_qArray([890,1," ι"]),_qArray([_qArray([891,893]),2]),_qArray([894,1,";"]),_qArray([895,1,"ϳ"]),_qArray([_qArray([896,899]),3]),_qArray([900,1," ́"]),_qArray([901,1," ̈́"]),_qArray([902,1,"ά"]),_qArray([903,1,"·"]),_qArray([904,1,"έ"]),_qArray([905,1,"ή"]),_qArray([906,1,"ί"]),_qArray([907,3]),_qArray([908,1,"ό"]),_qArray([909,3]),_qArray([910,1,"ύ"]),_qArray([911,1,"ώ"]),_qArray([912,2]),_qArray([913,1,"α"]),_qArray([914,1,"β"]),_qArray([915,1,"γ"]),_qArray([916,1,"δ"]),_qArray([917,1,"ε"]),_qArray([918,1,"ζ"]),_qArray([919,1,"η"]),_qArray([920,1,"θ"]),_qArray([921,1,"ι"]),_qArray([922,1,"κ"]),_qArray([923,1,"λ"]),_qArray([924,1,"μ"]),_qArray([925,1,"ν"]),_qArray([926,1,"ξ"]),_qArray([927,1,"ο"]),_qArray([928,1,"π"]),_qArray([929,1,"ρ"]),_qArray([930,3]),_qArray([931,1,"σ"]),_qArray([932,1,"τ"]),_qArray([933,1,"υ"]),_qArray([934,1,"φ"]),_qArray([935,1,"χ"]),_qArray([936,1,"ψ"]),_qArray([937,1,"ω"]),_qArray([938,1,"ϊ"]),_qArray([939,1,"ϋ"]),_qArray([_qArray([940,961]),2]),_qArray([962,6,"σ"]),_qArray([_qArray([963,974]),2]),_qArray([975,1,"ϗ"]),_qArray([976,1,"β"]),_qArray([977,1,"θ"]),_qArray([978,1,"υ"]),_qArray([979,1,"ύ"]),_qArray([980,1,"ϋ"]),_qArray([981,1,"φ"]),_qArray([982,1,"π"]),_qArray([983,2]),_qArray([984,1,"ϙ"]),_qArray([985,2]),_qArray([986,1,"ϛ"]),_qArray([987,2]),_qArray([988,1,"ϝ"]),_qArray([989,2]),_qArray([990,1,"ϟ"]),_qArray([991,2]),_qArray([992,1,"ϡ"]),_qArray([993,2]),_qArray([994,1,"ϣ"]),_qArray([995,2]),_qArray([996,1,"ϥ"]),_qArray([997,2]),_qArray([998,1,"ϧ"]),_qArray([999,2]),_qArray([1000,1,"ϩ"]),_qArray([1001,2]),_qArray([1002,1,"ϫ"]),_qArray([1003,2]),_qArray([1004,1,"ϭ"]),_qArray([1005,2]),_qArray([1006,1,"ϯ"]),_qArray([1007,2]),_qArray([1008,1,"κ"]),_qArray([1009,1,"ρ"]),_qArray([1010,1,"σ"]),_qArray([1011,2]),_qArray([1012,1,"θ"]),_qArray([1013,1,"ε"]),_qArray([1014,2]),_qArray([1015,1,"ϸ"]),_qArray([1016,2]),_qArray([1017,1,"σ"]),_qArray([1018,1,"ϻ"]),_qArray([1019,2]),_qArray([1020,2]),_qArray([1021,1,"ͻ"]),_qArray([1022,1,"ͼ"]),_qArray([1023,1,"ͽ"]),_qArray([1024,1,"ѐ"]),_qArray([1025,1,"ё"]),_qArray([1026,1,"ђ"]),_qArray([1027,1,"ѓ"]),_qArray([1028,1,"є"]),_qArray([1029,1,"ѕ"]),_qArray([1030,1,"і"]),_qArray([1031,1,"ї"]),_qArray([1032,1,"ј"]),_qArray([1033,1,"љ"]),_qArray([1034,1,"њ"]),_qArray([1035,1,"ћ"]),_qArray([1036,1,"ќ"]),_qArray([1037,1,"ѝ"]),_qArray([1038,1,"ў"]),_qArray([1039,1,"џ"]),_qArray([1040,1,"а"]),_qArray([1041,1,"б"]),_qArray([1042,1,"в"]),_qArray([1043,1,"г"]),_qArray([1044,1,"д"]),_qArray([1045,1,"е"]),_qArray([1046,1,"ж"]),_qArray([1047,1,"з"]),_qArray([1048,1,"и"]),_qArray([1049,1,"й"]),_qArray([1050,1,"к"]),_qArray([1051,1,"л"]),_qArray([1052,1,"м"]),_qArray([1053,1,"н"]),_qArray([1054,1,"о"]),_qArray([1055,1,"п"]),_qArray([1056,1,"р"]),_qArray([1057,1,"с"]),_qArray([1058,1,"т"]),_qArray([1059,1,"у"]),_qArray([1060,1,"ф"]),_qArray([1061,1,"х"]),_qArray([1062,1,"ц"]),_qArray([1063,1,"ч"]),_qArray([1064,1,"ш"]),_qArray([1065,1,"щ"]),_qArray([1066,1,"ъ"]),_qArray([1067,1,"ы"]),_qArray([1068,1,"ь"]),_qArray([1069,1,"э"]),_qArray([1070,1,"ю"]),_qArray([1071,1,"я"]),_qArray([_qArray([1072,1103]),2]),_qArray([1104,2]),_qArray([_qArray([1105,1116]),2]),_qArray([1117,2]),_qArray([_qArray([1118,1119]),2]),_qArray([1120,1,"ѡ"]),_qArray([1121,2]),_qArray([1122,1,"ѣ"]),_qArray([1123,2]),_qArray([1124,1,"ѥ"]),_qArray([1125,2]),_qArray([1126,1,"ѧ"]),_qArray([1127,2]),_qArray([1128,1,"ѩ"]),_qArray([1129,2]),_qArray([1130,1,"ѫ"]),_qArray([1131,2]),_qArray([1132,1,"ѭ"]),_qArray([1133,2]),_qArray([1134,1,"ѯ"]),_qArray([1135,2]),_qArray([1136,1,"ѱ"]),_qArray([1137,2]),_qArray([1138,1,"ѳ"]),_qArray([1139,2]),_qArray([1140,1,"ѵ"]),_qArray([1141,2]),_qArray([1142,1,"ѷ"]),_qArray([1143,2]),_qArray([1144,1,"ѹ"]),_qArray([1145,2]),_qArray([1146,1,"ѻ"]),_qArray([1147,2]),_qArray([1148,1,"ѽ"]),_qArray([1149,2]),_qArray([1150,1,"ѿ"]),_qArray([1151,2]),_qArray([1152,1,"ҁ"]),_qArray([1153,2]),_qArray([1154,2]),_qArray([_qArray([1155,1158]),2]),_qArray([1159,2]),_qArray([_qArray([1160,1161]),2]),_qArray([1162,1,"ҋ"]),_qArray([1163,2]),_qArray([1164,1,"ҍ"]),_qArray([1165,2]),_qArray([1166,1,"ҏ"]),_qArray([1167,2]),_qArray([1168,1,"ґ"]),_qArray([1169,2]),_qArray([1170,1,"ғ"]),_qArray([1171,2]),_qArray([1172,1,"ҕ"]),_qArray([1173,2]),_qArray([1174,1,"җ"]),_qArray([1175,2]),_qArray([1176,1,"ҙ"]),_qArray([1177,2]),_qArray([1178,1,"қ"]),_qArray([1179,2]),_qArray([1180,1,"ҝ"]),_qArray([1181,2]),_qArray([1182,1,"ҟ"]),_qArray([1183,2]),_qArray([1184,1,"ҡ"]),_qArray([1185,2]),_qArray([1186,1,"ң"]),_qArray([1187,2]),_qArray([1188,1,"ҥ"]),_qArray([1189,2]),_qArray([1190,1,"ҧ"]),_qArray([1191,2]),_qArray([1192,1,"ҩ"]),_qArray([1193,2]),_qArray([1194,1,"ҫ"]),_qArray([1195,2]),_qArray([1196,1,"ҭ"]),_qArray([1197,2]),_qArray([1198,1,"ү"]),_qArray([1199,2]),_qArray([1200,1,"ұ"]),_qArray([1201,2]),_qArray([1202,1,"ҳ"]),_qArray([1203,2]),_qArray([1204,1,"ҵ"]),_qArray([1205,2]),_qArray([1206,1,"ҷ"]),_qArray([1207,2]),_qArray([1208,1,"ҹ"]),_qArray([1209,2]),_qArray([1210,1,"һ"]),_qArray([1211,2]),_qArray([1212,1,"ҽ"]),_qArray([1213,2]),_qArray([1214,1,"ҿ"]),_qArray([1215,2]),_qArray([1216,1,"ӏ"]),_qArray([1217,1,"ӂ"]),_qArray([1218,2]),_qArray([1219,1,"ӄ"]),_qArray([1220,2]),_qArray([1221,1,"ӆ"]),_qArray([1222,2]),_qArray([1223,1,"ӈ"]),_qArray([1224,2]),_qArray([1225,1,"ӊ"]),_qArray([1226,2]),_qArray([1227,1,"ӌ"]),_qArray([1228,2]),_qArray([1229,1,"ӎ"]),_qArray([1230,2]),_qArray([1231,2]),_qArray([1232,1,"ӑ"]),_qArray([1233,2]),_qArray([1234,1,"ӓ"]),_qArray([1235,2]),_qArray([1236,1,"ӕ"]),_qArray([1237,2]),_qArray([1238,1,"ӗ"]),_qArray([1239,2]),_qArray([1240,1,"ә"]),_qArray([1241,2]),_qArray([1242,1,"ӛ"]),_qArray([1243,2]),_qArray([1244,1,"ӝ"]),_qArray([1245,2]),_qArray([1246,1,"ӟ"]),_qArray([1247,2]),_qArray([1248,1,"ӡ"]),_qArray([1249,2]),_qArray([1250,1,"ӣ"]),_qArray([1251,2]),_qArray([1252,1,"ӥ"]),_qArray([1253,2]),_qArray([1254,1,"ӧ"]),_qArray([1255,2]),_qArray([1256,1,"ө"]),_qArray([1257,2]),_qArray([1258,1,"ӫ"]),_qArray([1259,2]),_qArray([1260,1,"ӭ"]),_qArray([1261,2]),_qArray([1262,1,"ӯ"]),_qArray([1263,2]),_qArray([1264,1,"ӱ"]),_qArray([1265,2]),_qArray([1266,1,"ӳ"]),_qArray([1267,2]),_qArray([1268,1,"ӵ"]),_qArray([1269,2]),_qArray([1270,1,"ӷ"]),_qArray([1271,2]),_qArray([1272,1,"ӹ"]),_qArray([1273,2]),_qArray([1274,1,"ӻ"]),_qArray([1275,2]),_qArray([1276,1,"ӽ"]),_qArray([1277,2]),_qArray([1278,1,"ӿ"]),_qArray([1279,2]),_qArray([1280,1,"ԁ"]),_qArray([1281,2]),_qArray([1282,1,"ԃ"]),_qArray([1283,2]),_qArray([1284,1,"ԅ"]),_qArray([1285,2]),_qArray([1286,1,"ԇ"]),_qArray([1287,2]),_qArray([1288,1,"ԉ"]),_qArray([1289,2]),_qArray([1290,1,"ԋ"]),_qArray([1291,2]),_qArray([1292,1,"ԍ"]),_qArray([1293,2]),_qArray([1294,1,"ԏ"]),_qArray([1295,2]),_qArray([1296,1,"ԑ"]),_qArray([1297,2]),_qArray([1298,1,"ԓ"]),_qArray([1299,2]),_qArray([1300,1,"ԕ"]),_qArray([1301,2]),_qArray([1302,1,"ԗ"]),_qArray([1303,2]),_qArray([1304,1,"ԙ"]),_qArray([1305,2]),_qArray([1306,1,"ԛ"]),_qArray([1307,2]),_qArray([1308,1,"ԝ"]),_qArray([1309,2]),_qArray([1310,1,"ԟ"]),_qArray([1311,2]),_qArray([1312,1,"ԡ"]),_qArray([1313,2]),_qArray([1314,1,"ԣ"]),_qArray([1315,2]),_qArray([1316,1,"ԥ"]),_qArray([1317,2]),_qArray([1318,1,"ԧ"]),_qArray([1319,2]),_qArray([1320,1,"ԩ"]),_qArray([1321,2]),_qArray([1322,1,"ԫ"]),_qArray([1323,2]),_qArray([1324,1,"ԭ"]),_qArray([1325,2]),_qArray([1326,1,"ԯ"]),_qArray([1327,2]),_qArray([1328,3]),_qArray([1329,1,"ա"]),_qArray([1330,1,"բ"]),_qArray([1331,1,"գ"]),_qArray([1332,1,"դ"]),_qArray([1333,1,"ե"]),_qArray([1334,1,"զ"]),_qArray([1335,1,"է"]),_qArray([1336,1,"ը"]),_qArray([1337,1,"թ"]),_qArray([1338,1,"ժ"]),_qArray([1339,1,"ի"]),_qArray([1340,1,"լ"]),_qArray([1341,1,"խ"]),_qArray([1342,1,"ծ"]),_qArray([1343,1,"կ"]),_qArray([1344,1,"հ"]),_qArray([1345,1,"ձ"]),_qArray([1346,1,"ղ"]),_qArray([1347,1,"ճ"]),_qArray([1348,1,"մ"]),_qArray([1349,1,"յ"]),_qArray([1350,1,"ն"]),_qArray([1351,1,"շ"]),_qArray([1352,1,"ո"]),_qArray([1353,1,"չ"]),_qArray([1354,1,"պ"]),_qArray([1355,1,"ջ"]),_qArray([1356,1,"ռ"]),_qArray([1357,1,"ս"]),_qArray([1358,1,"վ"]),_qArray([1359,1,"տ"]),_qArray([1360,1,"ր"]),_qArray([1361,1,"ց"]),_qArray([1362,1,"ւ"]),_qArray([1363,1,"փ"]),_qArray([1364,1,"ք"]),_qArray([1365,1,"օ"]),_qArray([1366,1,"ֆ"]),_qArray([_qArray([1367,1368]),3]),_qArray([1369,2]),_qArray([_qArray([1370,1375]),2]),_qArray([1376,2]),_qArray([_qArray([1377,1414]),2]),_qArray([1415,1,"եւ"]),_qArray([1416,2]),_qArray([1417,2]),_qArray([1418,2]),_qArray([_qArray([1419,1420]),3]),_qArray([_qArray([1421,1422]),2]),_qArray([1423,2]),_qArray([1424,3]),_qArray([_qArray([1425,1441]),2]),_qArray([1442,2]),_qArray([_qArray([1443,1455]),2]),_qArray([_qArray([1456,1465]),2]),_qArray([1466,2]),_qArray([_qArray([1467,1469]),2]),_qArray([1470,2]),_qArray([1471,2]),_qArray([1472,2]),_qArray([_qArray([1473,1474]),2]),_qArray([1475,2]),_qArray([1476,2]),_qArray([1477,2]),_qArray([1478,2]),_qArray([1479,2]),_qArray([_qArray([1480,1487]),3]),_qArray([_qArray([1488,1514]),2]),_qArray([_qArray([1515,1518]),3]),_qArray([1519,2]),_qArray([_qArray([1520,1524]),2]),_qArray([_qArray([1525,1535]),3]),_qArray([_qArray([1536,1539]),3]),_qArray([1540,3]),_qArray([1541,3]),_qArray([_qArray([1542,1546]),2]),_qArray([1547,2]),_qArray([1548,2]),_qArray([_qArray([1549,1551]),2]),_qArray([_qArray([1552,1557]),2]),_qArray([_qArray([1558,1562]),2]),_qArray([1563,2]),_qArray([1564,3]),_qArray([1565,2]),_qArray([1566,2]),_qArray([1567,2]),_qArray([1568,2]),_qArray([_qArray([1569,1594]),2]),_qArray([_qArray([1595,1599]),2]),_qArray([1600,2]),_qArray([_qArray([1601,1618]),2]),_qArray([_qArray([1619,1621]),2]),_qArray([_qArray([1622,1624]),2]),_qArray([_qArray([1625,1630]),2]),_qArray([1631,2]),_qArray([_qArray([1632,1641]),2]),_qArray([_qArray([1642,1645]),2]),_qArray([_qArray([1646,1647]),2]),_qArray([_qArray([1648,1652]),2]),_qArray([1653,1,"اٴ"]),_qArray([1654,1,"وٴ"]),_qArray([1655,1,"ۇٴ"]),_qArray([1656,1,"يٴ"]),_qArray([_qArray([1657,1719]),2]),_qArray([_qArray([1720,1721]),2]),_qArray([_qArray([1722,1726]),2]),_qArray([1727,2]),_qArray([_qArray([1728,1742]),2]),_qArray([1743,2]),_qArray([_qArray([1744,1747]),2]),_qArray([1748,2]),_qArray([_qArray([1749,1756]),2]),_qArray([1757,3]),_qArray([1758,2]),_qArray([_qArray([1759,1768]),2]),_qArray([1769,2]),_qArray([_qArray([1770,1773]),2]),_qArray([_qArray([1774,1775]),2]),_qArray([_qArray([1776,1785]),2]),_qArray([_qArray([1786,1790]),2]),_qArray([1791,2]),_qArray([_qArray([1792,1805]),2]),_qArray([1806,3]),_qArray([1807,3]),_qArray([_qArray([1808,1836]),2]),_qArray([_qArray([1837,1839]),2]),_qArray([_qArray([1840,1866]),2]),_qArray([_qArray([1867,1868]),3]),_qArray([_qArray([1869,1871]),2]),_qArray([_qArray([1872,1901]),2]),_qArray([_qArray([1902,1919]),2]),_qArray([_qArray([1920,1968]),2]),_qArray([1969,2]),_qArray([_qArray([1970,1983]),3]),_qArray([_qArray([1984,2037]),2]),_qArray([_qArray([2038,2042]),2]),_qArray([_qArray([2043,2044]),3]),_qArray([2045,2]),_qArray([_qArray([2046,2047]),2]),_qArray([_qArray([2048,2093]),2]),_qArray([_qArray([2094,2095]),3]),_qArray([_qArray([2096,2110]),2]),_qArray([2111,3]),_qArray([_qArray([2112,2139]),2]),_qArray([_qArray([2140,2141]),3]),_qArray([2142,2]),_qArray([2143,3]),_qArray([_qArray([2144,2154]),2]),_qArray([_qArray([2155,2159]),3]),_qArray([_qArray([2160,2183]),2]),_qArray([2184,2]),_qArray([_qArray([2185,2190]),2]),_qArray([2191,2]),_qArray([_qArray([2192,2193]),3]),_qArray([_qArray([2194,2198]),3]),_qArray([2199,2]),_qArray([_qArray([2200,2207]),2]),_qArray([2208,2]),_qArray([2209,2]),_qArray([_qArray([2210,2220]),2]),_qArray([_qArray([2221,2226]),2]),_qArray([_qArray([2227,2228]),2]),_qArray([2229,2]),_qArray([_qArray([2230,2237]),2]),_qArray([_qArray([2238,2247]),2]),_qArray([_qArray([2248,2258]),2]),_qArray([2259,2]),_qArray([_qArray([2260,2273]),2]),_qArray([2274,3]),_qArray([2275,2]),_qArray([_qArray([2276,2302]),2]),_qArray([2303,2]),_qArray([2304,2]),_qArray([_qArray([2305,2307]),2]),_qArray([2308,2]),_qArray([_qArray([2309,2361]),2]),_qArray([_qArray([2362,2363]),2]),_qArray([_qArray([2364,2381]),2]),_qArray([2382,2]),_qArray([2383,2]),_qArray([_qArray([2384,2388]),2]),_qArray([2389,2]),_qArray([_qArray([2390,2391]),2]),_qArray([2392,1,"क़"]),_qArray([2393,1,"ख़"]),_qArray([2394,1,"ग़"]),_qArray([2395,1,"ज़"]),_qArray([2396,1,"ड़"]),_qArray([2397,1,"ढ़"]),_qArray([2398,1,"फ़"]),_qArray([2399,1,"य़"]),_qArray([_qArray([2400,2403]),2]),_qArray([_qArray([2404,2405]),2]),_qArray([_qArray([2406,2415]),2]),_qArray([2416,2]),_qArray([_qArray([2417,2418]),2]),_qArray([_qArray([2419,2423]),2]),_qArray([2424,2]),_qArray([_qArray([2425,2426]),2]),_qArray([_qArray([2427,2428]),2]),_qArray([2429,2]),_qArray([_qArray([2430,2431]),2]),_qArray([2432,2]),_qArray([_qArray([2433,2435]),2]),_qArray([2436,3]),_qArray([_qArray([2437,2444]),2]),_qArray([_qArray([2445,2446]),3]),_qArray([_qArray([2447,2448]),2]),_qArray([_qArray([2449,2450]),3]),_qArray([_qArray([2451,2472]),2]),_qArray([2473,3]),_qArray([_qArray([2474,2480]),2]),_qArray([2481,3]),_qArray([2482,2]),_qArray([_qArray([2483,2485]),3]),_qArray([_qArray([2486,2489]),2]),_qArray([_qArray([2490,2491]),3]),_qArray([2492,2]),_qArray([2493,2]),_qArray([_qArray([2494,2500]),2]),_qArray([_qArray([2501,2502]),3]),_qArray([_qArray([2503,2504]),2]),_qArray([_qArray([2505,2506]),3]),_qArray([_qArray([2507,2509]),2]),_qArray([2510,2]),_qArray([_qArray([2511,2518]),3]),_qArray([2519,2]),_qArray([_qArray([2520,2523]),3]),_qArray([2524,1,"ড়"]),_qArray([2525,1,"ঢ়"]),_qArray([2526,3]),_qArray([2527,1,"য়"]),_qArray([_qArray([2528,2531]),2]),_qArray([_qArray([2532,2533]),3]),_qArray([_qArray([2534,2545]),2]),_qArray([_qArray([2546,2554]),2]),_qArray([2555,2]),_qArray([2556,2]),_qArray([2557,2]),_qArray([2558,2]),_qArray([_qArray([2559,2560]),3]),_qArray([2561,2]),_qArray([2562,2]),_qArray([2563,2]),_qArray([2564,3]),_qArray([_qArray([2565,2570]),2]),_qArray([_qArray([2571,2574]),3]),_qArray([_qArray([2575,2576]),2]),_qArray([_qArray([2577,2578]),3]),_qArray([_qArray([2579,2600]),2]),_qArray([2601,3]),_qArray([_qArray([2602,2608]),2]),_qArray([2609,3]),_qArray([2610,2]),_qArray([2611,1,"ਲ਼"]),_qArray([2612,3]),_qArray([2613,2]),_qArray([2614,1,"ਸ਼"]),_qArray([2615,3]),_qArray([_qArray([2616,2617]),2]),_qArray([_qArray([2618,2619]),3]),_qArray([2620,2]),_qArray([2621,3]),_qArray([_qArray([2622,2626]),2]),_qArray([_qArray([2627,2630]),3]),_qArray([_qArray([2631,2632]),2]),_qArray([_qArray([2633,2634]),3]),_qArray([_qArray([2635,2637]),2]),_qArray([_qArray([2638,2640]),3]),_qArray([2641,2]),_qArray([_qArray([2642,2648]),3]),_qArray([2649,1,"ਖ਼"]),_qArray([2650,1,"ਗ਼"]),_qArray([2651,1,"ਜ਼"]),_qArray([2652,2]),_qArray([2653,3]),_qArray([2654,1,"ਫ਼"]),_qArray([_qArray([2655,2661]),3]),_qArray([_qArray([2662,2676]),2]),_qArray([2677,2]),_qArray([2678,2]),_qArray([_qArray([2679,2688]),3]),_qArray([_qArray([2689,2691]),2]),_qArray([2692,3]),_qArray([_qArray([2693,2699]),2]),_qArray([2700,2]),_qArray([2701,2]),_qArray([2702,3]),_qArray([_qArray([2703,2705]),2]),_qArray([2706,3]),_qArray([_qArray([2707,2728]),2]),_qArray([2729,3]),_qArray([_qArray([2730,2736]),2]),_qArray([2737,3]),_qArray([_qArray([2738,2739]),2]),_qArray([2740,3]),_qArray([_qArray([2741,2745]),2]),_qArray([_qArray([2746,2747]),3]),_qArray([_qArray([2748,2757]),2]),_qArray([2758,3]),_qArray([_qArray([2759,2761]),2]),_qArray([2762,3]),_qArray([_qArray([2763,2765]),2]),_qArray([_qArray([2766,2767]),3]),_qArray([2768,2]),_qArray([_qArray([2769,2783]),3]),_qArray([2784,2]),_qArray([_qArray([2785,2787]),2]),_qArray([_qArray([2788,2789]),3]),_qArray([_qArray([2790,2799]),2]),_qArray([2800,2]),_qArray([2801,2]),_qArray([_qArray([2802,2808]),3]),_qArray([2809,2]),_qArray([_qArray([2810,2815]),2]),_qArray([2816,3]),_qArray([_qArray([2817,2819]),2]),_qArray([2820,3]),_qArray([_qArray([2821,2828]),2]),_qArray([_qArray([2829,2830]),3]),_qArray([_qArray([2831,2832]),2]),_qArray([_qArray([2833,2834]),3]),_qArray([_qArray([2835,2856]),2]),_qArray([2857,3]),_qArray([_qArray([2858,2864]),2]),_qArray([2865,3]),_qArray([_qArray([2866,2867]),2]),_qArray([2868,3]),_qArray([2869,2]),_qArray([_qArray([2870,2873]),2]),_qArray([_qArray([2874,2875]),3]),_qArray([_qArray([2876,2883]),2]),_qArray([2884,2]),_qArray([_qArray([2885,2886]),3]),_qArray([_qArray([2887,2888]),2]),_qArray([_qArray([2889,2890]),3]),_qArray([_qArray([2891,2893]),2]),_qArray([_qArray([2894,2900]),3]),_qArray([2901,2]),_qArray([_qArray([2902,2903]),2]),_qArray([_qArray([2904,2907]),3]),_qArray([2908,1,"ଡ଼"]),_qArray([2909,1,"ଢ଼"]),_qArray([2910,3]),_qArray([_qArray([2911,2913]),2]),_qArray([_qArray([2914,2915]),2]),_qArray([_qArray([2916,2917]),3]),_qArray([_qArray([2918,2927]),2]),_qArray([2928,2]),_qArray([2929,2]),_qArray([_qArray([2930,2935]),2]),_qArray([_qArray([2936,2945]),3]),_qArray([_qArray([2946,2947]),2]),_qArray([2948,3]),_qArray([_qArray([2949,2954]),2]),_qArray([_qArray([2955,2957]),3]),_qArray([_qArray([2958,2960]),2]),_qArray([2961,3]),_qArray([_qArray([2962,2965]),2]),_qArray([_qArray([2966,2968]),3]),_qArray([_qArray([2969,2970]),2]),_qArray([2971,3]),_qArray([2972,2]),_qArray([2973,3]),_qArray([_qArray([2974,2975]),2]),_qArray([_qArray([2976,2978]),3]),_qArray([_qArray([2979,2980]),2]),_qArray([_qArray([2981,2983]),3]),_qArray([_qArray([2984,2986]),2]),_qArray([_qArray([2987,2989]),3]),_qArray([_qArray([2990,2997]),2]),_qArray([2998,2]),_qArray([_qArray([2999,3001]),2]),_qArray([_qArray([3002,3005]),3]),_qArray([_qArray([3006,3010]),2]),_qArray([_qArray([3011,3013]),3]),_qArray([_qArray([3014,3016]),2]),_qArray([3017,3]),_qArray([_qArray([3018,3021]),2]),_qArray([_qArray([3022,3023]),3]),_qArray([3024,2]),_qArray([_qArray([3025,3030]),3]),_qArray([3031,2]),_qArray([_qArray([3032,3045]),3]),_qArray([3046,2]),_qArray([_qArray([3047,3055]),2]),_qArray([_qArray([3056,3058]),2]),_qArray([_qArray([3059,3066]),2]),_qArray([_qArray([3067,3071]),3]),_qArray([3072,2]),_qArray([_qArray([3073,3075]),2]),_qArray([3076,2]),_qArray([_qArray([3077,3084]),2]),_qArray([3085,3]),_qArray([_qArray([3086,3088]),2]),_qArray([3089,3]),_qArray([_qArray([3090,3112]),2]),_qArray([3113,3]),_qArray([_qArray([3114,3123]),2]),_qArray([3124,2]),_qArray([_qArray([3125,3129]),2]),_qArray([_qArray([3130,3131]),3]),_qArray([3132,2]),_qArray([3133,2]),_qArray([_qArray([3134,3140]),2]),_qArray([3141,3]),_qArray([_qArray([3142,3144]),2]),_qArray([3145,3]),_qArray([_qArray([3146,3149]),2]),_qArray([_qArray([3150,3156]),3]),_qArray([_qArray([3157,3158]),2]),_qArray([3159,3]),_qArray([_qArray([3160,3161]),2]),_qArray([3162,2]),_qArray([3163,3]),_qArray([3164,2]),_qArray([3165,2]),_qArray([_qArray([3166,3167]),3]),_qArray([_qArray([3168,3169]),2]),_qArray([_qArray([3170,3171]),2]),_qArray([_qArray([3172,3173]),3]),_qArray([_qArray([3174,3183]),2]),_qArray([_qArray([3184,3190]),3]),_qArray([3191,2]),_qArray([_qArray([3192,3199]),2]),_qArray([3200,2]),_qArray([3201,2]),_qArray([_qArray([3202,3203]),2]),_qArray([3204,2]),_qArray([_qArray([3205,3212]),2]),_qArray([3213,3]),_qArray([_qArray([3214,3216]),2]),_qArray([3217,3]),_qArray([_qArray([3218,3240]),2]),_qArray([3241,3]),_qArray([_qArray([3242,3251]),2]),_qArray([3252,3]),_qArray([_qArray([3253,3257]),2]),_qArray([_qArray([3258,3259]),3]),_qArray([_qArray([3260,3261]),2]),_qArray([_qArray([3262,3268]),2]),_qArray([3269,3]),_qArray([_qArray([3270,3272]),2]),_qArray([3273,3]),_qArray([_qArray([3274,3277]),2]),_qArray([_qArray([3278,3284]),3]),_qArray([_qArray([3285,3286]),2]),_qArray([_qArray([3287,3291]),3]),_qArray([3292,2]),_qArray([3293,2]),_qArray([3294,2]),_qArray([3295,3]),_qArray([_qArray([3296,3297]),2]),_qArray([_qArray([3298,3299]),2]),_qArray([_qArray([3300,3301]),3]),_qArray([_qArray([3302,3311]),2]),_qArray([3312,3]),_qArray([_qArray([3313,3314]),2]),_qArray([3315,2]),_qArray([_qArray([3316,3327]),3]),_qArray([3328,2]),_qArray([3329,2]),_qArray([_qArray([3330,3331]),2]),_qArray([3332,2]),_qArray([_qArray([3333,3340]),2]),_qArray([3341,3]),_qArray([_qArray([3342,3344]),2]),_qArray([3345,3]),_qArray([_qArray([3346,3368]),2]),_qArray([3369,2]),_qArray([_qArray([3370,3385]),2]),_qArray([3386,2]),_qArray([_qArray([3387,3388]),2]),_qArray([3389,2]),_qArray([_qArray([3390,3395]),2]),_qArray([3396,2]),_qArray([3397,3]),_qArray([_qArray([3398,3400]),2]),_qArray([3401,3]),_qArray([_qArray([3402,3405]),2]),_qArray([3406,2]),_qArray([3407,2]),_qArray([_qArray([3408,3411]),3]),_qArray([_qArray([3412,3414]),2]),_qArray([3415,2]),_qArray([_qArray([3416,3422]),2]),_qArray([3423,2]),_qArray([_qArray([3424,3425]),2]),_qArray([_qArray([3426,3427]),2]),_qArray([_qArray([3428,3429]),3]),_qArray([_qArray([3430,3439]),2]),_qArray([_qArray([3440,3445]),2]),_qArray([_qArray([3446,3448]),2]),_qArray([3449,2]),_qArray([_qArray([3450,3455]),2]),_qArray([3456,3]),_qArray([3457,2]),_qArray([_qArray([3458,3459]),2]),_qArray([3460,3]),_qArray([_qArray([3461,3478]),2]),_qArray([_qArray([3479,3481]),3]),_qArray([_qArray([3482,3505]),2]),_qArray([3506,3]),_qArray([_qArray([3507,3515]),2]),_qArray([3516,3]),_qArray([3517,2]),_qArray([_qArray([3518,3519]),3]),_qArray([_qArray([3520,3526]),2]),_qArray([_qArray([3527,3529]),3]),_qArray([3530,2]),_qArray([_qArray([3531,3534]),3]),_qArray([_qArray([3535,3540]),2]),_qArray([3541,3]),_qArray([3542,2]),_qArray([3543,3]),_qArray([_qArray([3544,3551]),2]),_qArray([_qArray([3552,3557]),3]),_qArray([_qArray([3558,3567]),2]),_qArray([_qArray([3568,3569]),3]),_qArray([_qArray([3570,3571]),2]),_qArray([3572,2]),_qArray([_qArray([3573,3584]),3]),_qArray([_qArray([3585,3634]),2]),_qArray([3635,1,"ํา"]),_qArray([_qArray([3636,3642]),2]),_qArray([_qArray([3643,3646]),3]),_qArray([3647,2]),_qArray([_qArray([3648,3662]),2]),_qArray([3663,2]),_qArray([_qArray([3664,3673]),2]),_qArray([_qArray([3674,3675]),2]),_qArray([_qArray([3676,3712]),3]),_qArray([_qArray([3713,3714]),2]),_qArray([3715,3]),_qArray([3716,2]),_qArray([3717,3]),_qArray([3718,2]),_qArray([_qArray([3719,3720]),2]),_qArray([3721,2]),_qArray([3722,2]),_qArray([3723,3]),_qArray([3724,2]),_qArray([3725,2]),_qArray([_qArray([3726,3731]),2]),_qArray([_qArray([3732,3735]),2]),_qArray([3736,2]),_qArray([_qArray([3737,3743]),2]),_qArray([3744,2]),_qArray([_qArray([3745,3747]),2]),_qArray([3748,3]),_qArray([3749,2]),_qArray([3750,3]),_qArray([3751,2]),_qArray([_qArray([3752,3753]),2]),_qArray([_qArray([3754,3755]),2]),_qArray([3756,2]),_qArray([_qArray([3757,3762]),2]),_qArray([3763,1,"ໍາ"]),_qArray([_qArray([3764,3769]),2]),_qArray([3770,2]),_qArray([_qArray([3771,3773]),2]),_qArray([_qArray([3774,3775]),3]),_qArray([_qArray([3776,3780]),2]),_qArray([3781,3]),_qArray([3782,2]),_qArray([3783,3]),_qArray([_qArray([3784,3789]),2]),_qArray([3790,2]),_qArray([3791,3]),_qArray([_qArray([3792,3801]),2]),_qArray([_qArray([3802,3803]),3]),_qArray([3804,1,"ຫນ"]),_qArray([3805,1,"ຫມ"]),_qArray([_qArray([3806,3807]),2]),_qArray([_qArray([3808,3839]),3]),_qArray([3840,2]),_qArray([_qArray([3841,3850]),2]),_qArray([3851,2]),_qArray([3852,1,"་"]),_qArray([_qArray([3853,3863]),2]),_qArray([_qArray([3864,3865]),2]),_qArray([_qArray([3866,3871]),2]),_qArray([_qArray([3872,3881]),2]),_qArray([_qArray([3882,3892]),2]),_qArray([3893,2]),_qArray([3894,2]),_qArray([3895,2]),_qArray([3896,2]),_qArray([3897,2]),_qArray([_qArray([3898,3901]),2]),_qArray([_qArray([3902,3906]),2]),_qArray([3907,1,"གྷ"]),_qArray([_qArray([3908,3911]),2]),_qArray([3912,3]),_qArray([_qArray([3913,3916]),2]),_qArray([3917,1,"ཌྷ"]),_qArray([_qArray([3918,3921]),2]),_qArray([3922,1,"དྷ"]),_qArray([_qArray([3923,3926]),2]),_qArray([3927,1,"བྷ"]),_qArray([_qArray([3928,3931]),2]),_qArray([3932,1,"ཛྷ"]),_qArray([_qArray([3933,3944]),2]),_qArray([3945,1,"ཀྵ"]),_qArray([3946,2]),_qArray([_qArray([3947,3948]),2]),_qArray([_qArray([3949,3952]),3]),_qArray([_qArray([3953,3954]),2]),_qArray([3955,1,"ཱི"]),_qArray([3956,2]),_qArray([3957,1,"ཱུ"]),_qArray([3958,1,"ྲྀ"]),_qArray([3959,1,"ྲཱྀ"]),_qArray([3960,1,"ླྀ"]),_qArray([3961,1,"ླཱྀ"]),_qArray([_qArray([3962,3968]),2]),_qArray([3969,1,"ཱྀ"]),_qArray([_qArray([3970,3972]),2]),_qArray([3973,2]),_qArray([_qArray([3974,3979]),2]),_qArray([_qArray([3980,3983]),2]),_qArray([_qArray([3984,3986]),2]),_qArray([3987,1,"ྒྷ"]),_qArray([_qArray([3988,3989]),2]),_qArray([3990,2]),_qArray([3991,2]),_qArray([3992,3]),_qArray([_qArray([3993,3996]),2]),_qArray([3997,1,"ྜྷ"]),_qArray([_qArray([3998,4001]),2]),_qArray([4002,1,"ྡྷ"]),_qArray([_qArray([4003,4006]),2]),_qArray([4007,1,"ྦྷ"]),_qArray([_qArray([4008,4011]),2]),_qArray([4012,1,"ྫྷ"]),_qArray([4013,2]),_qArray([_qArray([4014,4016]),2]),_qArray([_qArray([4017,4023]),2]),_qArray([4024,2]),_qArray([4025,1,"ྐྵ"]),_qArray([_qArray([4026,4028]),2]),_qArray([4029,3]),_qArray([_qArray([4030,4037]),2]),_qArray([4038,2]),_qArray([_qArray([4039,4044]),2]),_qArray([4045,3]),_qArray([4046,2]),_qArray([4047,2]),_qArray([_qArray([4048,4049]),2]),_qArray([_qArray([4050,4052]),2]),_qArray([_qArray([4053,4056]),2]),_qArray([_qArray([4057,4058]),2]),_qArray([_qArray([4059,4095]),3]),_qArray([_qArray([4096,4129]),2]),_qArray([4130,2]),_qArray([_qArray([4131,4135]),2]),_qArray([4136,2]),_qArray([_qArray([4137,4138]),2]),_qArray([4139,2]),_qArray([_qArray([4140,4146]),2]),_qArray([_qArray([4147,4149]),2]),_qArray([_qArray([4150,4153]),2]),_qArray([_qArray([4154,4159]),2]),_qArray([_qArray([4160,4169]),2]),_qArray([_qArray([4170,4175]),2]),_qArray([_qArray([4176,4185]),2]),_qArray([_qArray([4186,4249]),2]),_qArray([_qArray([4250,4253]),2]),_qArray([_qArray([4254,4255]),2]),_qArray([4256,1,"ⴀ"]),_qArray([4257,1,"ⴁ"]),_qArray([4258,1,"ⴂ"]),_qArray([4259,1,"ⴃ"]),_qArray([4260,1,"ⴄ"]),_qArray([4261,1,"ⴅ"]),_qArray([4262,1,"ⴆ"]),_qArray([4263,1,"ⴇ"]),_qArray([4264,1,"ⴈ"]),_qArray([4265,1,"ⴉ"]),_qArray([4266,1,"ⴊ"]),_qArray([4267,1,"ⴋ"]),_qArray([4268,1,"ⴌ"]),_qArray([4269,1,"ⴍ"]),_qArray([4270,1,"ⴎ"]),_qArray([4271,1,"ⴏ"]),_qArray([4272,1,"ⴐ"]),_qArray([4273,1,"ⴑ"]),_qArray([4274,1,"ⴒ"]),_qArray([4275,1,"ⴓ"]),_qArray([4276,1,"ⴔ"]),_qArray([4277,1,"ⴕ"]),_qArray([4278,1,"ⴖ"]),_qArray([4279,1,"ⴗ"]),_qArray([4280,1,"ⴘ"]),_qArray([4281,1,"ⴙ"]),_qArray([4282,1,"ⴚ"]),_qArray([4283,1,"ⴛ"]),_qArray([4284,1,"ⴜ"]),_qArray([4285,1,"ⴝ"]),_qArray([4286,1,"ⴞ"]),_qArray([4287,1,"ⴟ"]),_qArray([4288,1,"ⴠ"]),_qArray([4289,1,"ⴡ"]),_qArray([4290,1,"ⴢ"]),_qArray([4291,1,"ⴣ"]),_qArray([4292,1,"ⴤ"]),_qArray([4293,1,"ⴥ"]),_qArray([4294,3]),_qArray([4295,1,"ⴧ"]),_qArray([_qArray([4296,4300]),3]),_qArray([4301,1,"ⴭ"]),_qArray([_qArray([4302,4303]),3]),_qArray([_qArray([4304,4342]),2]),_qArray([_qArray([4343,4344]),2]),_qArray([_qArray([4345,4346]),2]),_qArray([4347,2]),_qArray([4348,1,"ნ"]),_qArray([_qArray([4349,4351]),2]),_qArray([_qArray([4352,4441]),2]),_qArray([_qArray([4442,4446]),2]),_qArray([_qArray([4447,4448]),7]),_qArray([_qArray([4449,4514]),2]),_qArray([_qArray([4515,4519]),2]),_qArray([_qArray([4520,4601]),2]),_qArray([_qArray([4602,4607]),2]),_qArray([_qArray([4608,4614]),2]),_qArray([4615,2]),_qArray([_qArray([4616,4678]),2]),_qArray([4679,2]),_qArray([4680,2]),_qArray([4681,3]),_qArray([_qArray([4682,4685]),2]),_qArray([_qArray([4686,4687]),3]),_qArray([_qArray([4688,4694]),2]),_qArray([4695,3]),_qArray([4696,2]),_qArray([4697,3]),_qArray([_qArray([4698,4701]),2]),_qArray([_qArray([4702,4703]),3]),_qArray([_qArray([4704,4742]),2]),_qArray([4743,2]),_qArray([4744,2]),_qArray([4745,3]),_qArray([_qArray([4746,4749]),2]),_qArray([_qArray([4750,4751]),3]),_qArray([_qArray([4752,4782]),2]),_qArray([4783,2]),_qArray([4784,2]),_qArray([4785,3]),_qArray([_qArray([4786,4789]),2]),_qArray([_qArray([4790,4791]),3]),_qArray([_qArray([4792,4798]),2]),_qArray([4799,3]),_qArray([4800,2]),_qArray([4801,3]),_qArray([_qArray([4802,4805]),2]),_qArray([_qArray([4806,4807]),3]),_qArray([_qArray([4808,4814]),2]),_qArray([4815,2]),_qArray([_qArray([4816,4822]),2]),_qArray([4823,3]),_qArray([_qArray([4824,4846]),2]),_qArray([4847,2]),_qArray([_qArray([4848,4878]),2]),_qArray([4879,2]),_qArray([4880,2]),_qArray([4881,3]),_qArray([_qArray([4882,4885]),2]),_qArray([_qArray([4886,4887]),3]),_qArray([_qArray([4888,4894]),2]),_qArray([4895,2]),_qArray([_qArray([4896,4934]),2]),_qArray([4935,2]),_qArray([_qArray([4936,4954]),2]),_qArray([_qArray([4955,4956]),3]),_qArray([_qArray([4957,4958]),2]),_qArray([4959,2]),_qArray([4960,2]),_qArray([_qArray([4961,4988]),2]),_qArray([_qArray([4989,4991]),3]),_qArray([_qArray([4992,5007]),2]),_qArray([_qArray([5008,5017]),2]),_qArray([_qArray([5018,5023]),3]),_qArray([_qArray([5024,5108]),2]),_qArray([5109,2]),_qArray([_qArray([5110,5111]),3]),_qArray([5112,1,"Ᏸ"]),_qArray([5113,1,"Ᏹ"]),_qArray([5114,1,"Ᏺ"]),_qArray([5115,1,"Ᏻ"]),_qArray([5116,1,"Ᏼ"]),_qArray([5117,1,"Ᏽ"]),_qArray([_qArray([5118,5119]),3]),_qArray([5120,2]),_qArray([_qArray([5121,5740]),2]),_qArray([_qArray([5741,5742]),2]),_qArray([_qArray([5743,5750]),2]),_qArray([_qArray([5751,5759]),2]),_qArray([5760,3]),_qArray([_qArray([5761,5786]),2]),_qArray([_qArray([5787,5788]),2]),_qArray([_qArray([5789,5791]),3]),_qArray([_qArray([5792,5866]),2]),_qArray([_qArray([5867,5872]),2]),_qArray([_qArray([5873,5880]),2]),_qArray([_qArray([5881,5887]),3]),_qArray([_qArray([5888,5900]),2]),_qArray([5901,2]),_qArray([_qArray([5902,5908]),2]),_qArray([5909,2]),_qArray([_qArray([5910,5918]),3]),_qArray([5919,2]),_qArray([_qArray([5920,5940]),2]),_qArray([_qArray([5941,5942]),2]),_qArray([_qArray([5943,5951]),3]),_qArray([_qArray([5952,5971]),2]),_qArray([_qArray([5972,5983]),3]),_qArray([_qArray([5984,5996]),2]),_qArray([5997,3]),_qArray([_qArray([5998,6000]),2]),_qArray([6001,3]),_qArray([_qArray([6002,6003]),2]),_qArray([_qArray([6004,6015]),3]),_qArray([_qArray([6016,6067]),2]),_qArray([_qArray([6068,6069]),7]),_qArray([_qArray([6070,6099]),2]),_qArray([_qArray([6100,6102]),2]),_qArray([6103,2]),_qArray([_qArray([6104,6107]),2]),_qArray([6108,2]),_qArray([6109,2]),_qArray([_qArray([6110,6111]),3]),_qArray([_qArray([6112,6121]),2]),_qArray([_qArray([6122,6127]),3]),_qArray([_qArray([6128,6137]),2]),_qArray([_qArray([6138,6143]),3]),_qArray([_qArray([6144,6154]),2]),_qArray([_qArray([6155,6158]),7]),_qArray([6159,7]),_qArray([_qArray([6160,6169]),2]),_qArray([_qArray([6170,6175]),3]),_qArray([_qArray([6176,6263]),2]),_qArray([6264,2]),_qArray([_qArray([6265,6271]),3]),_qArray([_qArray([6272,6313]),2]),_qArray([6314,2]),_qArray([_qArray([6315,6319]),3]),_qArray([_qArray([6320,6389]),2]),_qArray([_qArray([6390,6399]),3]),_qArray([_qArray([6400,6428]),2]),_qArray([_qArray([6429,6430]),2]),_qArray([6431,3]),_qArray([_qArray([6432,6443]),2]),_qArray([_qArray([6444,6447]),3]),_qArray([_qArray([6448,6459]),2]),_qArray([_qArray([6460,6463]),3]),_qArray([6464,2]),_qArray([_qArray([6465,6467]),3]),_qArray([_qArray([6468,6469]),2]),_qArray([_qArray([6470,6509]),2]),_qArray([_qArray([6510,6511]),3]),_qArray([_qArray([6512,6516]),2]),_qArray([_qArray([6517,6527]),3]),_qArray([_qArray([6528,6569]),2]),_qArray([_qArray([6570,6571]),2]),_qArray([_qArray([6572,6575]),3]),_qArray([_qArray([6576,6601]),2]),_qArray([_qArray([6602,6607]),3]),_qArray([_qArray([6608,6617]),2]),_qArray([6618,2]),_qArray([_qArray([6619,6621]),3]),_qArray([_qArray([6622,6623]),2]),_qArray([_qArray([6624,6655]),2]),_qArray([_qArray([6656,6683]),2]),_qArray([_qArray([6684,6685]),3]),_qArray([_qArray([6686,6687]),2]),_qArray([_qArray([6688,6750]),2]),_qArray([6751,3]),_qArray([_qArray([6752,6780]),2]),_qArray([_qArray([6781,6782]),3]),_qArray([_qArray([6783,6793]),2]),_qArray([_qArray([6794,6799]),3]),_qArray([_qArray([6800,6809]),2]),_qArray([_qArray([6810,6815]),3]),_qArray([_qArray([6816,6822]),2]),_qArray([6823,2]),_qArray([_qArray([6824,6829]),2]),_qArray([_qArray([6830,6831]),3]),_qArray([_qArray([6832,6845]),2]),_qArray([6846,2]),_qArray([_qArray([6847,6848]),2]),_qArray([_qArray([6849,6862]),2]),_qArray([_qArray([6863,6877]),2]),_qArray([_qArray([6878,6879]),3]),_qArray([_qArray([6880,6891]),2]),_qArray([_qArray([6892,6911]),3]),_qArray([_qArray([6912,6987]),2]),_qArray([6988,2]),_qArray([6989,3]),_qArray([_qArray([6990,6991]),2]),_qArray([_qArray([6992,7001]),2]),_qArray([_qArray([7002,7018]),2]),_qArray([_qArray([7019,7027]),2]),_qArray([_qArray([7028,7036]),2]),_qArray([_qArray([7037,7038]),2]),_qArray([7039,2]),_qArray([_qArray([7040,7082]),2]),_qArray([_qArray([7083,7085]),2]),_qArray([_qArray([7086,7097]),2]),_qArray([_qArray([7098,7103]),2]),_qArray([_qArray([7104,7155]),2]),_qArray([_qArray([7156,7163]),3]),_qArray([_qArray([7164,7167]),2]),_qArray([_qArray([7168,7223]),2]),_qArray([_qArray([7224,7226]),3]),_qArray([_qArray([7227,7231]),2]),_qArray([_qArray([7232,7241]),2]),_qArray([_qArray([7242,7244]),3]),_qArray([_qArray([7245,7293]),2]),_qArray([_qArray([7294,7295]),2]),_qArray([7296,1,"в"]),_qArray([7297,1,"д"]),_qArray([7298,1,"о"]),_qArray([7299,1,"с"]),_qArray([_qArray([7300,7301]),1,"т"]),_qArray([7302,1,"ъ"]),_qArray([7303,1,"ѣ"]),_qArray([7304,1,"ꙋ"]),_qArray([7305,1,"ᲊ"]),_qArray([7306,2]),_qArray([_qArray([7307,7311]),3]),_qArray([7312,1,"ა"]),_qArray([7313,1,"ბ"]),_qArray([7314,1,"გ"]),_qArray([7315,1,"დ"]),_qArray([7316,1,"ე"]),_qArray([7317,1,"ვ"]),_qArray([7318,1,"ზ"]),_qArray([7319,1,"თ"]),_qArray([7320,1,"ი"]),_qArray([7321,1,"კ"]),_qArray([7322,1,"ლ"]),_qArray([7323,1,"მ"]),_qArray([7324,1,"ნ"]),_qArray([7325,1,"ო"]),_qArray([7326,1,"პ"]),_qArray([7327,1,"ჟ"]),_qArray([7328,1,"რ"]),_qArray([7329,1,"ს"]),_qArray([7330,1,"ტ"]),_qArray([7331,1,"უ"]),_qArray([7332,1,"ფ"]),_qArray([7333,1,"ქ"]),_qArray([7334,1,"ღ"]),_qArray([7335,1,"ყ"]),_qArray([7336,1,"შ"]),_qArray([7337,1,"ჩ"]),_qArray([7338,1,"ც"]),_qArray([7339,1,"ძ"]),_qArray([7340,1,"წ"]),_qArray([7341,1,"ჭ"]),_qArray([7342,1,"ხ"]),_qArray([7343,1,"ჯ"]),_qArray([7344,1,"ჰ"]),_qArray([7345,1,"ჱ"]),_qArray([7346,1,"ჲ"]),_qArray([7347,1,"ჳ"]),_qArray([7348,1,"ჴ"]),_qArray([7349,1,"ჵ"]),_qArray([7350,1,"ჶ"]),_qArray([7351,1,"ჷ"]),_qArray([7352,1,"ჸ"]),_qArray([7353,1,"ჹ"]),_qArray([7354,1,"ჺ"]),_qArray([_qArray([7355,7356]),3]),_qArray([7357,1,"ჽ"]),_qArray([7358,1,"ჾ"]),_qArray([7359,1,"ჿ"]),_qArray([_qArray([7360,7367]),2]),_qArray([_qArray([7368,7375]),3]),_qArray([_qArray([7376,7378]),2]),_qArray([7379,2]),_qArray([_qArray([7380,7410]),2]),_qArray([_qArray([7411,7414]),2]),_qArray([7415,2]),_qArray([_qArray([7416,7417]),2]),_qArray([7418,2]),_qArray([_qArray([7419,7423]),3]),_qArray([_qArray([7424,7467]),2]),_qArray([7468,1,"a"]),_qArray([7469,1,"æ"]),_qArray([7470,1,"b"]),_qArray([7471,2]),_qArray([7472,1,"d"]),_qArray([7473,1,"e"]),_qArray([7474,1,"ǝ"]),_qArray([7475,1,"g"]),_qArray([7476,1,"h"]),_qArray([7477,1,"i"]),_qArray([7478,1,"j"]),_qArray([7479,1,"k"]),_qArray([7480,1,"l"]),_qArray([7481,1,"m"]),_qArray([7482,1,"n"]),_qArray([7483,2]),_qArray([7484,1,"o"]),_qArray([7485,1,"ȣ"]),_qArray([7486,1,"p"]),_qArray([7487,1,"r"]),_qArray([7488,1,"t"]),_qArray([7489,1,"u"]),_qArray([7490,1,"w"]),_qArray([7491,1,"a"]),_qArray([7492,1,"ɐ"]),_qArray([7493,1,"ɑ"]),_qArray([7494,1,"ᴂ"]),_qArray([7495,1,"b"]),_qArray([7496,1,"d"]),_qArray([7497,1,"e"]),_qArray([7498,1,"ə"]),_qArray([7499,1,"ɛ"]),_qArray([7500,1,"ɜ"]),_qArray([7501,1,"g"]),_qArray([7502,2]),_qArray([7503,1,"k"]),_qArray([7504,1,"m"]),_qArray([7505,1,"ŋ"]),_qArray([7506,1,"o"]),_qArray([7507,1,"ɔ"]),_qArray([7508,1,"ᴖ"]),_qArray([7509,1,"ᴗ"]),_qArray([7510,1,"p"]),_qArray([7511,1,"t"]),_qArray([7512,1,"u"]),_qArray([7513,1,"ᴝ"]),_qArray([7514,1,"ɯ"]),_qArray([7515,1,"v"]),_qArray([7516,1,"ᴥ"]),_qArray([7517,1,"β"]),_qArray([7518,1,"γ"]),_qArray([7519,1,"δ"]),_qArray([7520,1,"φ"]),_qArray([7521,1,"χ"]),_qArray([7522,1,"i"]),_qArray([7523,1,"r"]),_qArray([7524,1,"u"]),_qArray([7525,1,"v"]),_qArray([7526,1,"β"]),_qArray([7527,1,"γ"]),_qArray([7528,1,"ρ"]),_qArray([7529,1,"φ"]),_qArray([7530,1,"χ"]),_qArray([7531,2]),_qArray([_qArray([7532,7543]),2]),_qArray([7544,1,"н"]),_qArray([_qArray([7545,7578]),2]),_qArray([7579,1,"ɒ"]),_qArray([7580,1,"c"]),_qArray([7581,1,"ɕ"]),_qArray([7582,1,"ð"]),_qArray([7583,1,"ɜ"]),_qArray([7584,1,"f"]),_qArray([7585,1,"ɟ"]),_qArray([7586,1,"ɡ"]),_qArray([7587,1,"ɥ"]),_qArray([7588,1,"ɨ"]),_qArray([7589,1,"ɩ"]),_qArray([7590,1,"ɪ"]),_qArray([7591,1,"ᵻ"]),_qArray([7592,1,"ʝ"]),_qArray([7593,1,"ɭ"]),_qArray([7594,1,"ᶅ"]),_qArray([7595,1,"ʟ"]),_qArray([7596,1,"ɱ"]),_qArray([7597,1,"ɰ"]),_qArray([7598,1,"ɲ"]),_qArray([7599,1,"ɳ"]),_qArray([7600,1,"ɴ"]),_qArray([7601,1,"ɵ"]),_qArray([7602,1,"ɸ"]),_qArray([7603,1,"ʂ"]),_qArray([7604,1,"ʃ"]),_qArray([7605,1,"ƫ"]),_qArray([7606,1,"ʉ"]),_qArray([7607,1,"ʊ"]),_qArray([7608,1,"ᴜ"]),_qArray([7609,1,"ʋ"]),_qArray([7610,1,"ʌ"]),_qArray([7611,1,"z"]),_qArray([7612,1,"ʐ"]),_qArray([7613,1,"ʑ"]),_qArray([7614,1,"ʒ"]),_qArray([7615,1,"θ"]),_qArray([_qArray([7616,7619]),2]),_qArray([_qArray([7620,7626]),2]),_qArray([_qArray([7627,7654]),2]),_qArray([_qArray([7655,7669]),2]),_qArray([_qArray([7670,7673]),2]),_qArray([7674,2]),_qArray([7675,2]),_qArray([7676,2]),_qArray([7677,2]),_qArray([_qArray([7678,7679]),2]),_qArray([7680,1,"ḁ"]),_qArray([7681,2]),_qArray([7682,1,"ḃ"]),_qArray([7683,2]),_qArray([7684,1,"ḅ"]),_qArray([7685,2]),_qArray([7686,1,"ḇ"]),_qArray([7687,2]),_qArray([7688,1,"ḉ"]),_qArray([7689,2]),_qArray([7690,1,"ḋ"]),_qArray([7691,2]),_qArray([7692,1,"ḍ"]),_qArray([7693,2]),_qArray([7694,1,"ḏ"]),_qArray([7695,2]),_qArray([7696,1,"ḑ"]),_qArray([7697,2]),_qArray([7698,1,"ḓ"]),_qArray([7699,2]),_qArray([7700,1,"ḕ"]),_qArray([7701,2]),_qArray([7702,1,"ḗ"]),_qArray([7703,2]),_qArray([7704,1,"ḙ"]),_qArray([7705,2]),_qArray([7706,1,"ḛ"]),_qArray([7707,2]),_qArray([7708,1,"ḝ"]),_qArray([7709,2]),_qArray([7710,1,"ḟ"]),_qArray([7711,2]),_qArray([7712,1,"ḡ"]),_qArray([7713,2]),_qArray([7714,1,"ḣ"]),_qArray([7715,2]),_qArray([7716,1,"ḥ"]),_qArray([7717,2]),_qArray([7718,1,"ḧ"]),_qArray([7719,2]),_qArray([7720,1,"ḩ"]),_qArray([7721,2]),_qArray([7722,1,"ḫ"]),_qArray([7723,2]),_qArray([7724,1,"ḭ"]),_qArray([7725,2]),_qArray([7726,1,"ḯ"]),_qArray([7727,2]),_qArray([7728,1,"ḱ"]),_qArray([7729,2]),_qArray([7730,1,"ḳ"]),_qArray([7731,2]),_qArray([7732,1,"ḵ"]),_qArray([7733,2]),_qArray([7734,1,"ḷ"]),_qArray([7735,2]),_qArray([7736,1,"ḹ"]),_qArray([7737,2]),_qArray([7738,1,"ḻ"]),_qArray([7739,2]),_qArray([7740,1,"ḽ"]),_qArray([7741,2]),_qArray([7742,1,"ḿ"]),_qArray([7743,2]),_qArray([7744,1,"ṁ"]),_qArray([7745,2]),_qArray([7746,1,"ṃ"]),_qArray([7747,2]),_qArray([7748,1,"ṅ"]),_qArray([7749,2]),_qArray([7750,1,"ṇ"]),_qArray([7751,2]),_qArray([7752,1,"ṉ"]),_qArray([7753,2]),_qArray([7754,1,"ṋ"]),_qArray([7755,2]),_qArray([7756,1,"ṍ"]),_qArray([7757,2]),_qArray([7758,1,"ṏ"]),_qArray([7759,2]),_qArray([7760,1,"ṑ"]),_qArray([7761,2]),_qArray([7762,1,"ṓ"]),_qArray([7763,2]),_qArray([7764,1,"ṕ"]),_qArray([7765,2]),_qArray([7766,1,"ṗ"]),_qArray([7767,2]),_qArray([7768,1,"ṙ"]),_qArray([7769,2]),_qArray([7770,1,"ṛ"]),_qArray([7771,2]),_qArray([7772,1,"ṝ"]),_qArray([7773,2]),_qArray([7774,1,"ṟ"]),_qArray([7775,2]),_qArray([7776,1,"ṡ"]),_qArray([7777,2]),_qArray([7778,1,"ṣ"]),_qArray([7779,2]),_qArray([7780,1,"ṥ"]),_qArray([7781,2]),_qArray([7782,1,"ṧ"]),_qArray([7783,2]),_qArray([7784,1,"ṩ"]),_qArray([7785,2]),_qArray([7786,1,"ṫ"]),_qArray([7787,2]),_qArray([7788,1,"ṭ"]),_qArray([7789,2]),_qArray([7790,1,"ṯ"]),_qArray([7791,2]),_qArray([7792,1,"ṱ"]),_qArray([7793,2]),_qArray([7794,1,"ṳ"]),_qArray([7795,2]),_qArray([7796,1,"ṵ"]),_qArray([7797,2]),_qArray([7798,1,"ṷ"]),_qArray([7799,2]),_qArray([7800,1,"ṹ"]),_qArray([7801,2]),_qArray([7802,1,"ṻ"]),_qArray([7803,2]),_qArray([7804,1,"ṽ"]),_qArray([7805,2]),_qArray([7806,1,"ṿ"]),_qArray([7807,2]),_qArray([7808,1,"ẁ"]),_qArray([7809,2]),_qArray([7810,1,"ẃ"]),_qArray([7811,2]),_qArray([7812,1,"ẅ"]),_qArray([7813,2]),_qArray([7814,1,"ẇ"]),_qArray([7815,2]),_qArray([7816,1,"ẉ"]),_qArray([7817,2]),_qArray([7818,1,"ẋ"]),_qArray([7819,2]),_qArray([7820,1,"ẍ"]),_qArray([7821,2]),_qArray([7822,1,"ẏ"]),_qArray([7823,2]),_qArray([7824,1,"ẑ"]),_qArray([7825,2]),_qArray([7826,1,"ẓ"]),_qArray([7827,2]),_qArray([7828,1,"ẕ"]),_qArray([_qArray([7829,7833]),2]),_qArray([7834,1,"aʾ"]),_qArray([7835,1,"ṡ"]),_qArray([_qArray([7836,7837]),2]),_qArray([7838,1,"ß"]),_qArray([7839,2]),_qArray([7840,1,"ạ"]),_qArray([7841,2]),_qArray([7842,1,"ả"]),_qArray([7843,2]),_qArray([7844,1,"ấ"]),_qArray([7845,2]),_qArray([7846,1,"ầ"]),_qArray([7847,2]),_qArray([7848,1,"ẩ"]),_qArray([7849,2]),_qArray([7850,1,"ẫ"]),_qArray([7851,2]),_qArray([7852,1,"ậ"]),_qArray([7853,2]),_qArray([7854,1,"ắ"]),_qArray([7855,2]),_qArray([7856,1,"ằ"]),_qArray([7857,2]),_qArray([7858,1,"ẳ"]),_qArray([7859,2]),_qArray([7860,1,"ẵ"]),_qArray([7861,2]),_qArray([7862,1,"ặ"]),_qArray([7863,2]),_qArray([7864,1,"ẹ"]),_qArray([7865,2]),_qArray([7866,1,"ẻ"]),_qArray([7867,2]),_qArray([7868,1,"ẽ"]),_qArray([7869,2]),_qArray([7870,1,"ế"]),_qArray([7871,2]),_qArray([7872,1,"ề"]),_qArray([7873,2]),_qArray([7874,1,"ể"]),_qArray([7875,2]),_qArray([7876,1,"ễ"]),_qArray([7877,2]),_qArray([7878,1,"ệ"]),_qArray([7879,2]),_qArray([7880,1,"ỉ"]),_qArray([7881,2]),_qArray([7882,1,"ị"]),_qArray([7883,2]),_qArray([7884,1,"ọ"]),_qArray([7885,2]),_qArray([7886,1,"ỏ"]),_qArray([7887,2]),_qArray([7888,1,"ố"]),_qArray([7889,2]),_qArray([7890,1,"ồ"]),_qArray([7891,2]),_qArray([7892,1,"ổ"]),_qArray([7893,2]),_qArray([7894,1,"ỗ"]),_qArray([7895,2]),_qArray([7896,1,"ộ"]),_qArray([7897,2]),_qArray([7898,1,"ớ"]),_qArray([7899,2]),_qArray([7900,1,"ờ"]),_qArray([7901,2]),_qArray([7902,1,"ở"]),_qArray([7903,2]),_qArray([7904,1,"ỡ"]),_qArray([7905,2]),_qArray([7906,1,"ợ"]),_qArray([7907,2]),_qArray([7908,1,"ụ"]),_qArray([7909,2]),_qArray([7910,1,"ủ"]),_qArray([7911,2]),_qArray([7912,1,"ứ"]),_qArray([7913,2]),_qArray([7914,1,"ừ"]),_qArray([7915,2]),_qArray([7916,1,"ử"]),_qArray([7917,2]),_qArray([7918,1,"ữ"]),_qArray([7919,2]),_qArray([7920,1,"ự"]),_qArray([7921,2]),_qArray([7922,1,"ỳ"]),_qArray([7923,2]),_qArray([7924,1,"ỵ"]),_qArray([7925,2]),_qArray([7926,1,"ỷ"]),_qArray([7927,2]),_qArray([7928,1,"ỹ"]),_qArray([7929,2]),_qArray([7930,1,"ỻ"]),_qArray([7931,2]),_qArray([7932,1,"ỽ"]),_qArray([7933,2]),_qArray([7934,1,"ỿ"]),_qArray([7935,2]),_qArray([_qArray([7936,7943]),2]),_qArray([7944,1,"ἀ"]),_qArray([7945,1,"ἁ"]),_qArray([7946,1,"ἂ"]),_qArray([7947,1,"ἃ"]),_qArray([7948,1,"ἄ"]),_qArray([7949,1,"ἅ"]),_qArray([7950,1,"ἆ"]),_qArray([7951,1,"ἇ"]),_qArray([_qArray([7952,7957]),2]),_qArray([_qArray([7958,7959]),3]),_qArray([7960,1,"ἐ"]),_qArray([7961,1,"ἑ"]),_qArray([7962,1,"ἒ"]),_qArray([7963,1,"ἓ"]),_qArray([7964,1,"ἔ"]),_qArray([7965,1,"ἕ"]),_qArray([_qArray([7966,7967]),3]),_qArray([_qArray([7968,7975]),2]),_qArray([7976,1,"ἠ"]),_qArray([7977,1,"ἡ"]),_qArray([7978,1,"ἢ"]),_qArray([7979,1,"ἣ"]),_qArray([7980,1,"ἤ"]),_qArray([7981,1,"ἥ"]),_qArray([7982,1,"ἦ"]),_qArray([7983,1,"ἧ"]),_qArray([_qArray([7984,7991]),2]),_qArray([7992,1,"ἰ"]),_qArray([7993,1,"ἱ"]),_qArray([7994,1,"ἲ"]),_qArray([7995,1,"ἳ"]),_qArray([7996,1,"ἴ"]),_qArray([7997,1,"ἵ"]),_qArray([7998,1,"ἶ"]),_qArray([7999,1,"ἷ"]),_qArray([_qArray([8000,8005]),2]),_qArray([_qArray([8006,8007]),3]),_qArray([8008,1,"ὀ"]),_qArray([8009,1,"ὁ"]),_qArray([8010,1,"ὂ"]),_qArray([8011,1,"ὃ"]),_qArray([8012,1,"ὄ"]),_qArray([8013,1,"ὅ"]),_qArray([_qArray([8014,8015]),3]),_qArray([_qArray([8016,8023]),2]),_qArray([8024,3]),_qArray([8025,1,"ὑ"]),_qArray([8026,3]),_qArray([8027,1,"ὓ"]),_qArray([8028,3]),_qArray([8029,1,"ὕ"]),_qArray([8030,3]),_qArray([8031,1,"ὗ"]),_qArray([_qArray([8032,8039]),2]),_qArray([8040,1,"ὠ"]),_qArray([8041,1,"ὡ"]),_qArray([8042,1,"ὢ"]),_qArray([8043,1,"ὣ"]),_qArray([8044,1,"ὤ"]),_qArray([8045,1,"ὥ"]),_qArray([8046,1,"ὦ"]),_qArray([8047,1,"ὧ"]),_qArray([8048,2]),_qArray([8049,1,"ά"]),_qArray([8050,2]),_qArray([8051,1,"έ"]),_qArray([8052,2]),_qArray([8053,1,"ή"]),_qArray([8054,2]),_qArray([8055,1,"ί"]),_qArray([8056,2]),_qArray([8057,1,"ό"]),_qArray([8058,2]),_qArray([8059,1,"ύ"]),_qArray([8060,2]),_qArray([8061,1,"ώ"]),_qArray([_qArray([8062,8063]),3]),_qArray([8064,1,"ἀι"]),_qArray([8065,1,"ἁι"]),_qArray([8066,1,"ἂι"]),_qArray([8067,1,"ἃι"]),_qArray([8068,1,"ἄι"]),_qArray([8069,1,"ἅι"]),_qArray([8070,1,"ἆι"]),_qArray([8071,1,"ἇι"]),_qArray([8072,1,"ἀι"]),_qArray([8073,1,"ἁι"]),_qArray([8074,1,"ἂι"]),_qArray([8075,1,"ἃι"]),_qArray([8076,1,"ἄι"]),_qArray([8077,1,"ἅι"]),_qArray([8078,1,"ἆι"]),_qArray([8079,1,"ἇι"]),_qArray([8080,1,"ἠι"]),_qArray([8081,1,"ἡι"]),_qArray([8082,1,"ἢι"]),_qArray([8083,1,"ἣι"]),_qArray([8084,1,"ἤι"]),_qArray([8085,1,"ἥι"]),_qArray([8086,1,"ἦι"]),_qArray([8087,1,"ἧι"]),_qArray([8088,1,"ἠι"]),_qArray([8089,1,"ἡι"]),_qArray([8090,1,"ἢι"]),_qArray([8091,1,"ἣι"]),_qArray([8092,1,"ἤι"]),_qArray([8093,1,"ἥι"]),_qArray([8094,1,"ἦι"]),_qArray([8095,1,"ἧι"]),_qArray([8096,1,"ὠι"]),_qArray([8097,1,"ὡι"]),_qArray([8098,1,"ὢι"]),_qArray([8099,1,"ὣι"]),_qArray([8100,1,"ὤι"]),_qArray([8101,1,"ὥι"]),_qArray([8102,1,"ὦι"]),_qArray([8103,1,"ὧι"]),_qArray([8104,1,"ὠι"]),_qArray([8105,1,"ὡι"]),_qArray([8106,1,"ὢι"]),_qArray([8107,1,"ὣι"]),_qArray([8108,1,"ὤι"]),_qArray([8109,1,"ὥι"]),_qArray([8110,1,"ὦι"]),_qArray([8111,1,"ὧι"]),_qArray([_qArray([8112,8113]),2]),_qArray([8114,1,"ὰι"]),_qArray([8115,1,"αι"]),_qArray([8116,1,"άι"]),_qArray([8117,3]),_qArray([8118,2]),_qArray([8119,1,"ᾶι"]),_qArray([8120,1,"ᾰ"]),_qArray([8121,1,"ᾱ"]),_qArray([8122,1,"ὰ"]),_qArray([8123,1,"ά"]),_qArray([8124,1,"αι"]),_qArray([8125,1," ̓"]),_qArray([8126,1,"ι"]),_qArray([8127,1," ̓"]),_qArray([8128,1," ͂"]),_qArray([8129,1," ̈͂"]),_qArray([8130,1,"ὴι"]),_qArray([8131,1,"ηι"]),_qArray([8132,1,"ήι"]),_qArray([8133,3]),_qArray([8134,2]),_qArray([8135,1,"ῆι"]),_qArray([8136,1,"ὲ"]),_qArray([8137,1,"έ"]),_qArray([8138,1,"ὴ"]),_qArray([8139,1,"ή"]),_qArray([8140,1,"ηι"]),_qArray([8141,1," ̓̀"]),_qArray([8142,1," ̓́"]),_qArray([8143,1," ̓͂"]),_qArray([_qArray([8144,8146]),2]),_qArray([8147,1,"ΐ"]),_qArray([_qArray([8148,8149]),3]),_qArray([_qArray([8150,8151]),2]),_qArray([8152,1,"ῐ"]),_qArray([8153,1,"ῑ"]),_qArray([8154,1,"ὶ"]),_qArray([8155,1,"ί"]),_qArray([8156,3]),_qArray([8157,1," ̔̀"]),_qArray([8158,1," ̔́"]),_qArray([8159,1," ̔͂"]),_qArray([_qArray([8160,8162]),2]),_qArray([8163,1,"ΰ"]),_qArray([_qArray([8164,8167]),2]),_qArray([8168,1,"ῠ"]),_qArray([8169,1,"ῡ"]),_qArray([8170,1,"ὺ"]),_qArray([8171,1,"ύ"]),_qArray([8172,1,"ῥ"]),_qArray([8173,1," ̈̀"]),_qArray([8174,1," ̈́"]),_qArray([8175,1,"`"]),_qArray([_qArray([8176,8177]),3]),_qArray([8178,1,"ὼι"]),_qArray([8179,1,"ωι"]),_qArray([8180,1,"ώι"]),_qArray([8181,3]),_qArray([8182,2]),_qArray([8183,1,"ῶι"]),_qArray([8184,1,"ὸ"]),_qArray([8185,1,"ό"]),_qArray([8186,1,"ὼ"]),_qArray([8187,1,"ώ"]),_qArray([8188,1,"ωι"]),_qArray([8189,1," ́"]),_qArray([8190,1," ̔"]),_qArray([8191,3]),_qArray([_qArray([8192,8202]),1," "]),_qArray([8203,7]),_qArray([_qArray([8204,8205]),6,""]),_qArray([_qArray([8206,8207]),3]),_qArray([8208,2]),_qArray([8209,1,"‐"]),_qArray([_qArray([8210,8214]),2]),_qArray([8215,1," ̳"]),_qArray([_qArray([8216,8227]),2]),_qArray([_qArray([8228,8230]),3]),_qArray([8231,2]),_qArray([_qArray([8232,8238]),3]),_qArray([8239,1," "]),_qArray([_qArray([8240,8242]),2]),_qArray([8243,1,"′′"]),_qArray([8244,1,"′′′"]),_qArray([8245,2]),_qArray([8246,1,"‵‵"]),_qArray([8247,1,"‵‵‵"]),_qArray([_qArray([8248,8251]),2]),_qArray([8252,1,"!!"]),_qArray([8253,2]),_qArray([8254,1," ̅"]),_qArray([_qArray([8255,8262]),2]),_qArray([8263,1,"??"]),_qArray([8264,1,"?!"]),_qArray([8265,1,"!?"]),_qArray([_qArray([8266,8269]),2]),_qArray([_qArray([8270,8274]),2]),_qArray([_qArray([8275,8276]),2]),_qArray([_qArray([8277,8278]),2]),_qArray([8279,1,"′′′′"]),_qArray([_qArray([8280,8286]),2]),_qArray([8287,1," "]),_qArray([_qArray([8288,8291]),7]),_qArray([8292,7]),_qArray([8293,3]),_qArray([_qArray([8294,8297]),3]),_qArray([_qArray([8298,8303]),7]),_qArray([8304,1,"0"]),_qArray([8305,1,"i"]),_qArray([_qArray([8306,8307]),3]),_qArray([8308,1,"4"]),_qArray([8309,1,"5"]),_qArray([8310,1,"6"]),_qArray([8311,1,"7"]),_qArray([8312,1,"8"]),_qArray([8313,1,"9"]),_qArray([8314,1,"+"]),_qArray([8315,1,"−"]),_qArray([8316,1,"="]),_qArray([8317,1,"("]),_qArray([8318,1,")"]),_qArray([8319,1,"n"]),_qArray([8320,1,"0"]),_qArray([8321,1,"1"]),_qArray([8322,1,"2"]),_qArray([8323,1,"3"]),_qArray([8324,1,"4"]),_qArray([8325,1,"5"]),_qArray([8326,1,"6"]),_qArray([8327,1,"7"]),_qArray([8328,1,"8"]),_qArray([8329,1,"9"]),_qArray([8330,1,"+"]),_qArray([8331,1,"−"]),_qArray([8332,1,"="]),_qArray([8333,1,"("]),_qArray([8334,1,")"]),_qArray([8335,3]),_qArray([8336,1,"a"]),_qArray([8337,1,"e"]),_qArray([8338,1,"o"]),_qArray([8339,1,"x"]),_qArray([8340,1,"ə"]),_qArray([8341,1,"h"]),_qArray([8342,1,"k"]),_qArray([8343,1,"l"]),_qArray([8344,1,"m"]),_qArray([8345,1,"n"]),_qArray([8346,1,"p"]),_qArray([8347,1,"s"]),_qArray([8348,1,"t"]),_qArray([_qArray([8349,8351]),3]),_qArray([_qArray([8352,8359]),2]),_qArray([8360,1,"rs"]),_qArray([_qArray([8361,8362]),2]),_qArray([8363,2]),_qArray([8364,2]),_qArray([_qArray([8365,8367]),2]),_qArray([_qArray([8368,8369]),2]),_qArray([_qArray([8370,8373]),2]),_qArray([_qArray([8374,8376]),2]),_qArray([8377,2]),_qArray([8378,2]),_qArray([_qArray([8379,8381]),2]),_qArray([8382,2]),_qArray([8383,2]),_qArray([8384,2]),_qArray([8385,2]),_qArray([_qArray([8386,8399]),3]),_qArray([_qArray([8400,8417]),2]),_qArray([_qArray([8418,8419]),2]),_qArray([_qArray([8420,8426]),2]),_qArray([8427,2]),_qArray([_qArray([8428,8431]),2]),_qArray([8432,2]),_qArray([_qArray([8433,8447]),3]),_qArray([8448,1,"a/c"]),_qArray([8449,1,"a/s"]),_qArray([8450,1,"c"]),_qArray([8451,1,"°c"]),_qArray([8452,2]),_qArray([8453,1,"c/o"]),_qArray([8454,1,"c/u"]),_qArray([8455,1,"ɛ"]),_qArray([8456,2]),_qArray([8457,1,"°f"]),_qArray([8458,1,"g"]),_qArray([_qArray([8459,8462]),1,"h"]),_qArray([8463,1,"ħ"]),_qArray([_qArray([8464,8465]),1,"i"]),_qArray([_qArray([8466,8467]),1,"l"]),_qArray([8468,2]),_qArray([8469,1,"n"]),_qArray([8470,1,"no"]),_qArray([_qArray([8471,8472]),2]),_qArray([8473,1,"p"]),_qArray([8474,1,"q"]),_qArray([_qArray([8475,8477]),1,"r"]),_qArray([_qArray([8478,8479]),2]),_qArray([8480,1,"sm"]),_qArray([8481,1,"tel"]),_qArray([8482,1,"tm"]),_qArray([8483,2]),_qArray([8484,1,"z"]),_qArray([8485,2]),_qArray([8486,1,"ω"]),_qArray([8487,2]),_qArray([8488,1,"z"]),_qArray([8489,2]),_qArray([8490,1,"k"]),_qArray([8491,1,"å"]),_qArray([8492,1,"b"]),_qArray([8493,1,"c"]),_qArray([8494,2]),_qArray([_qArray([8495,8496]),1,"e"]),_qArray([8497,1,"f"]),_qArray([8498,1,"ⅎ"]),_qArray([8499,1,"m"]),_qArray([8500,1,"o"]),_qArray([8501,1,"א"]),_qArray([8502,1,"ב"]),_qArray([8503,1,"ג"]),_qArray([8504,1,"ד"]),_qArray([8505,1,"i"]),_qArray([8506,2]),_qArray([8507,1,"fax"]),_qArray([8508,1,"π"]),_qArray([_qArray([8509,8510]),1,"γ"]),_qArray([8511,1,"π"]),_qArray([8512,1,"∑"]),_qArray([_qArray([8513,8516]),2]),_qArray([_qArray([8517,8518]),1,"d"]),_qArray([8519,1,"e"]),_qArray([8520,1,"i"]),_qArray([8521,1,"j"]),_qArray([_qArray([8522,8523]),2]),_qArray([8524,2]),_qArray([8525,2]),_qArray([8526,2]),_qArray([8527,2]),_qArray([8528,1,"1⁄7"]),_qArray([8529,1,"1⁄9"]),_qArray([8530,1,"1⁄10"]),_qArray([8531,1,"1⁄3"]),_qArray([8532,1,"2⁄3"]),_qArray([8533,1,"1⁄5"]),_qArray([8534,1,"2⁄5"]),_qArray([8535,1,"3⁄5"]),_qArray([8536,1,"4⁄5"]),_qArray([8537,1,"1⁄6"]),_qArray([8538,1,"5⁄6"]),_qArray([8539,1,"1⁄8"]),_qArray([8540,1,"3⁄8"]),_qArray([8541,1,"5⁄8"]),_qArray([8542,1,"7⁄8"]),_qArray([8543,1,"1⁄"]),_qArray([8544,1,"i"]),_qArray([8545,1,"ii"]),_qArray([8546,1,"iii"]),_qArray([8547,1,"iv"]),_qArray([8548,1,"v"]),_qArray([8549,1,"vi"]),_qArray([8550,1,"vii"]),_qArray([8551,1,"viii"]),_qArray([8552,1,"ix"]),_qArray([8553,1,"x"]),_qArray([8554,1,"xi"]),_qArray([8555,1,"xii"]),_qArray([8556,1,"l"]),_qArray([8557,1,"c"]),_qArray([8558,1,"d"]),_qArray([8559,1,"m"]),_qArray([8560,1,"i"]),_qArray([8561,1,"ii"]),_qArray([8562,1,"iii"]),_qArray([8563,1,"iv"]),_qArray([8564,1,"v"]),_qArray([8565,1,"vi"]),_qArray([8566,1,"vii"]),_qArray([8567,1,"viii"]),_qArray([8568,1,"ix"]),_qArray([8569,1,"x"]),_qArray([8570,1,"xi"]),_qArray([8571,1,"xii"]),_qArray([8572,1,"l"]),_qArray([8573,1,"c"]),_qArray([8574,1,"d"]),_qArray([8575,1,"m"]),_qArray([_qArray([8576,8578]),2]),_qArray([8579,1,"ↄ"]),_qArray([8580,2]),_qArray([_qArray([8581,8584]),2]),_qArray([8585,1,"0⁄3"]),_qArray([_qArray([8586,8587]),2]),_qArray([_qArray([8588,8591]),3]),_qArray([_qArray([8592,8682]),2]),_qArray([_qArray([8683,8691]),2]),_qArray([_qArray([8692,8703]),2]),_qArray([_qArray([8704,8747]),2]),_qArray([8748,1,"∫∫"]),_qArray([8749,1,"∫∫∫"]),_qArray([8750,2]),_qArray([8751,1,"∮∮"]),_qArray([8752,1,"∮∮∮"]),_qArray([_qArray([8753,8945]),2]),_qArray([_qArray([8946,8959]),2]),_qArray([8960,2]),_qArray([8961,2]),_qArray([_qArray([8962,9000]),2]),_qArray([9001,1,"〈"]),_qArray([9002,1,"〉"]),_qArray([_qArray([9003,9082]),2]),_qArray([9083,2]),_qArray([9084,2]),_qArray([_qArray([9085,9114]),2]),_qArray([_qArray([9115,9166]),2]),_qArray([_qArray([9167,9168]),2]),_qArray([_qArray([9169,9179]),2]),_qArray([_qArray([9180,9191]),2]),_qArray([9192,2]),_qArray([_qArray([9193,9203]),2]),_qArray([_qArray([9204,9210]),2]),_qArray([_qArray([9211,9214]),2]),_qArray([9215,2]),_qArray([_qArray([9216,9252]),2]),_qArray([_qArray([9253,9254]),2]),_qArray([_qArray([9255,9257]),2]),_qArray([_qArray([9258,9279]),3]),_qArray([_qArray([9280,9290]),2]),_qArray([_qArray([9291,9311]),3]),_qArray([9312,1,"1"]),_qArray([9313,1,"2"]),_qArray([9314,1,"3"]),_qArray([9315,1,"4"]),_qArray([9316,1,"5"]),_qArray([9317,1,"6"]),_qArray([9318,1,"7"]),_qArray([9319,1,"8"]),_qArray([9320,1,"9"]),_qArray([9321,1,"10"]),_qArray([9322,1,"11"]),_qArray([9323,1,"12"]),_qArray([9324,1,"13"]),_qArray([9325,1,"14"]),_qArray([9326,1,"15"]),_qArray([9327,1,"16"]),_qArray([9328,1,"17"]),_qArray([9329,1,"18"]),_qArray([9330,1,"19"]),_qArray([9331,1,"20"]),_qArray([9332,1,"(1)"]),_qArray([9333,1,"(2)"]),_qArray([9334,1,"(3)"]),_qArray([9335,1,"(4)"]),_qArray([9336,1,"(5)"]),_qArray([9337,1,"(6)"]),_qArray([9338,1,"(7)"]),_qArray([9339,1,"(8)"]),_qArray([9340,1,"(9)"]),_qArray([9341,1,"(10)"]),_qArray([9342,1,"(11)"]),_qArray([9343,1,"(12)"]),_qArray([9344,1,"(13)"]),_qArray([9345,1,"(14)"]),_qArray([9346,1,"(15)"]),_qArray([9347,1,"(16)"]),_qArray([9348,1,"(17)"]),_qArray([9349,1,"(18)"]),_qArray([9350,1,"(19)"]),_qArray([9351,1,"(20)"]),_qArray([_qArray([9352,9371]),3]),_qArray([9372,1,"(a)"]),_qArray([9373,1,"(b)"]),_qArray([9374,1,"(c)"]),_qArray([9375,1,"(d)"]),_qArray([9376,1,"(e)"]),_qArray([9377,1,"(f)"]),_qArray([9378,1,"(g)"]),_qArray([9379,1,"(h)"]),_qArray([9380,1,"(i)"]),_qArray([9381,1,"(j)"]),_qArray([9382,1,"(k)"]),_qArray([9383,1,"(l)"]),_qArray([9384,1,"(m)"]),_qArray([9385,1,"(n)"]),_qArray([9386,1,"(o)"]),_qArray([9387,1,"(p)"]),_qArray([9388,1,"(q)"]),_qArray([9389,1,"(r)"]),_qArray([9390,1,"(s)"]),_qArray([9391,1,"(t)"]),_qArray([9392,1,"(u)"]),_qArray([9393,1,"(v)"]),_qArray([9394,1,"(w)"]),_qArray([9395,1,"(x)"]),_qArray([9396,1,"(y)"]),_qArray([9397,1,"(z)"]),_qArray([9398,1,"a"]),_qArray([9399,1,"b"]),_qArray([9400,1,"c"]),_qArray([9401,1,"d"]),_qArray([9402,1,"e"]),_qArray([9403,1,"f"]),_qArray([9404,1,"g"]),_qArray([9405,1,"h"]),_qArray([9406,1,"i"]),_qArray([9407,1,"j"]),_qArray([9408,1,"k"]),_qArray([9409,1,"l"]),_qArray([9410,1,"m"]),_qArray([9411,1,"n"]),_qArray([9412,1,"o"]),_qArray([9413,1,"p"]),_qArray([9414,1,"q"]),_qArray([9415,1,"r"]),_qArray([9416,1,"s"]),_qArray([9417,1,"t"]),_qArray([9418,1,"u"]),_qArray([9419,1,"v"]),_qArray([9420,1,"w"]),_qArray([9421,1,"x"]),_qArray([9422,1,"y"]),_qArray([9423,1,"z"]),_qArray([9424,1,"a"]),_qArray([9425,1,"b"]),_qArray([9426,1,"c"]),_qArray([9427,1,"d"]),_qArray([9428,1,"e"]),_qArray([9429,1,"f"]),_qArray([9430,1,"g"]),_qArray([9431,1,"h"]),_qArray([9432,1,"i"]),_qArray([9433,1,"j"]),_qArray([9434,1,"k"]),_qArray([9435,1,"l"]),_qArray([9436,1,"m"]),_qArray([9437,1,"n"]),_qArray([9438,1,"o"]),_qArray([9439,1,"p"]),_qArray([9440,1,"q"]),_qArray([9441,1,"r"]),_qArray([9442,1,"s"]),_qArray([9443,1,"t"]),_qArray([9444,1,"u"]),_qArray([9445,1,"v"]),_qArray([9446,1,"w"]),_qArray([9447,1,"x"]),_qArray([9448,1,"y"]),_qArray([9449,1,"z"]),_qArray([9450,1,"0"]),_qArray([_qArray([9451,9470]),2]),_qArray([9471,2]),_qArray([_qArray([9472,9621]),2]),_qArray([_qArray([9622,9631]),2]),_qArray([_qArray([9632,9711]),2]),_qArray([_qArray([9712,9719]),2]),_qArray([_qArray([9720,9727]),2]),_qArray([_qArray([9728,9747]),2]),_qArray([_qArray([9748,9749]),2]),_qArray([_qArray([9750,9751]),2]),_qArray([9752,2]),_qArray([9753,2]),_qArray([_qArray([9754,9839]),2]),_qArray([_qArray([9840,9841]),2]),_qArray([_qArray([9842,9853]),2]),_qArray([_qArray([9854,9855]),2]),_qArray([_qArray([9856,9865]),2]),_qArray([_qArray([9866,9873]),2]),_qArray([_qArray([9874,9884]),2]),_qArray([9885,2]),_qArray([_qArray([9886,9887]),2]),_qArray([_qArray([9888,9889]),2]),_qArray([_qArray([9890,9905]),2]),_qArray([9906,2]),_qArray([_qArray([9907,9916]),2]),_qArray([_qArray([9917,9919]),2]),_qArray([_qArray([9920,9923]),2]),_qArray([_qArray([9924,9933]),2]),_qArray([9934,2]),_qArray([_qArray([9935,9953]),2]),_qArray([9954,2]),_qArray([9955,2]),_qArray([_qArray([9956,9959]),2]),_qArray([_qArray([9960,9983]),2]),_qArray([9984,2]),_qArray([_qArray([9985,9988]),2]),_qArray([9989,2]),_qArray([_qArray([9990,9993]),2]),_qArray([_qArray([9994,9995]),2]),_qArray([_qArray([9996,10023]),2]),_qArray([10024,2]),_qArray([_qArray([10025,10059]),2]),_qArray([10060,2]),_qArray([10061,2]),_qArray([10062,2]),_qArray([_qArray([10063,10066]),2]),_qArray([_qArray([10067,10069]),2]),_qArray([10070,2]),_qArray([10071,2]),_qArray([_qArray([10072,10078]),2]),_qArray([_qArray([10079,10080]),2]),_qArray([_qArray([10081,10087]),2]),_qArray([_qArray([10088,10101]),2]),_qArray([_qArray([10102,10132]),2]),_qArray([_qArray([10133,10135]),2]),_qArray([_qArray([10136,10159]),2]),_qArray([10160,2]),_qArray([_qArray([10161,10174]),2]),_qArray([10175,2]),_qArray([_qArray([10176,10182]),2]),_qArray([_qArray([10183,10186]),2]),_qArray([10187,2]),_qArray([10188,2]),_qArray([10189,2]),_qArray([_qArray([10190,10191]),2]),_qArray([_qArray([10192,10219]),2]),_qArray([_qArray([10220,10223]),2]),_qArray([_qArray([10224,10239]),2]),_qArray([_qArray([10240,10495]),2]),_qArray([_qArray([10496,10763]),2]),_qArray([10764,1,"∫∫∫∫"]),_qArray([_qArray([10765,10867]),2]),_qArray([10868,1,"::="]),_qArray([10869,1,"=="]),_qArray([10870,1,"==="]),_qArray([_qArray([10871,10971]),2]),_qArray([10972,1,"⫝̸"]),_qArray([_qArray([10973,11007]),2]),_qArray([_qArray([11008,11021]),2]),_qArray([_qArray([11022,11027]),2]),_qArray([_qArray([11028,11034]),2]),_qArray([_qArray([11035,11039]),2]),_qArray([_qArray([11040,11043]),2]),_qArray([_qArray([11044,11084]),2]),_qArray([_qArray([11085,11087]),2]),_qArray([_qArray([11088,11092]),2]),_qArray([_qArray([11093,11097]),2]),_qArray([_qArray([11098,11123]),2]),_qArray([_qArray([11124,11125]),3]),_qArray([_qArray([11126,11157]),2]),_qArray([11158,2]),_qArray([11159,2]),_qArray([_qArray([11160,11193]),2]),_qArray([_qArray([11194,11196]),2]),_qArray([_qArray([11197,11208]),2]),_qArray([11209,2]),_qArray([_qArray([11210,11217]),2]),_qArray([11218,2]),_qArray([_qArray([11219,11243]),2]),_qArray([_qArray([11244,11247]),2]),_qArray([_qArray([11248,11262]),2]),_qArray([11263,2]),_qArray([11264,1,"ⰰ"]),_qArray([11265,1,"ⰱ"]),_qArray([11266,1,"ⰲ"]),_qArray([11267,1,"ⰳ"]),_qArray([11268,1,"ⰴ"]),_qArray([11269,1,"ⰵ"]),_qArray([11270,1,"ⰶ"]),_qArray([11271,1,"ⰷ"]),_qArray([11272,1,"ⰸ"]),_qArray([11273,1,"ⰹ"]),_qArray([11274,1,"ⰺ"]),_qArray([11275,1,"ⰻ"]),_qArray([11276,1,"ⰼ"]),_qArray([11277,1,"ⰽ"]),_qArray([11278,1,"ⰾ"]),_qArray([11279,1,"ⰿ"]),_qArray([11280,1,"ⱀ"]),_qArray([11281,1,"ⱁ"]),_qArray([11282,1,"ⱂ"]),_qArray([11283,1,"ⱃ"]),_qArray([11284,1,"ⱄ"]),_qArray([11285,1,"ⱅ"]),_qArray([11286,1,"ⱆ"]),_qArray([11287,1,"ⱇ"]),_qArray([11288,1,"ⱈ"]),_qArray([11289,1,"ⱉ"]),_qArray([11290,1,"ⱊ"]),_qArray([11291,1,"ⱋ"]),_qArray([11292,1,"ⱌ"]),_qArray([11293,1,"ⱍ"]),_qArray([11294,1,"ⱎ"]),_qArray([11295,1,"ⱏ"]),_qArray([11296,1,"ⱐ"]),_qArray([11297,1,"ⱑ"]),_qArray([11298,1,"ⱒ"]),_qArray([11299,1,"ⱓ"]),_qArray([11300,1,"ⱔ"]),_qArray([11301,1,"ⱕ"]),_qArray([11302,1,"ⱖ"]),_qArray([11303,1,"ⱗ"]),_qArray([11304,1,"ⱘ"]),_qArray([11305,1,"ⱙ"]),_qArray([11306,1,"ⱚ"]),_qArray([11307,1,"ⱛ"]),_qArray([11308,1,"ⱜ"]),_qArray([11309,1,"ⱝ"]),_qArray([11310,1,"ⱞ"]),_qArray([11311,1,"ⱟ"]),_qArray([_qArray([11312,11358]),2]),_qArray([11359,2]),_qArray([11360,1,"ⱡ"]),_qArray([11361,2]),_qArray([11362,1,"ɫ"]),_qArray([11363,1,"ᵽ"]),_qArray([11364,1,"ɽ"]),_qArray([_qArray([11365,11366]),2]),_qArray([11367,1,"ⱨ"]),_qArray([11368,2]),_qArray([11369,1,"ⱪ"]),_qArray([11370,2]),_qArray([11371,1,"ⱬ"]),_qArray([11372,2]),_qArray([11373,1,"ɑ"]),_qArray([11374,1,"ɱ"]),_qArray([11375,1,"ɐ"]),_qArray([11376,1,"ɒ"]),_qArray([11377,2]),_qArray([11378,1,"ⱳ"]),_qArray([11379,2]),_qArray([11380,2]),_qArray([11381,1,"ⱶ"]),_qArray([_qArray([11382,11383]),2]),_qArray([_qArray([11384,11387]),2]),_qArray([11388,1,"j"]),_qArray([11389,1,"v"]),_qArray([11390,1,"ȿ"]),_qArray([11391,1,"ɀ"]),_qArray([11392,1,"ⲁ"]),_qArray([11393,2]),_qArray([11394,1,"ⲃ"]),_qArray([11395,2]),_qArray([11396,1,"ⲅ"]),_qArray([11397,2]),_qArray([11398,1,"ⲇ"]),_qArray([11399,2]),_qArray([11400,1,"ⲉ"]),_qArray([11401,2]),_qArray([11402,1,"ⲋ"]),_qArray([11403,2]),_qArray([11404,1,"ⲍ"]),_qArray([11405,2]),_qArray([11406,1,"ⲏ"]),_qArray([11407,2]),_qArray([11408,1,"ⲑ"]),_qArray([11409,2]),_qArray([11410,1,"ⲓ"]),_qArray([11411,2]),_qArray([11412,1,"ⲕ"]),_qArray([11413,2]),_qArray([11414,1,"ⲗ"]),_qArray([11415,2]),_qArray([11416,1,"ⲙ"]),_qArray([11417,2]),_qArray([11418,1,"ⲛ"]),_qArray([11419,2]),_qArray([11420,1,"ⲝ"]),_qArray([11421,2]),_qArray([11422,1,"ⲟ"]),_qArray([11423,2]),_qArray([11424,1,"ⲡ"]),_qArray([11425,2]),_qArray([11426,1,"ⲣ"]),_qArray([11427,2]),_qArray([11428,1,"ⲥ"]),_qArray([11429,2]),_qArray([11430,1,"ⲧ"]),_qArray([11431,2]),_qArray([11432,1,"ⲩ"]),_qArray([11433,2]),_qArray([11434,1,"ⲫ"]),_qArray([11435,2]),_qArray([11436,1,"ⲭ"]),_qArray([11437,2]),_qArray([11438,1,"ⲯ"]),_qArray([11439,2]),_qArray([11440,1,"ⲱ"]),_qArray([11441,2]),_qArray([11442,1,"ⲳ"]),_qArray([11443,2]),_qArray([11444,1,"ⲵ"]),_qArray([11445,2]),_qArray([11446,1,"ⲷ"]),_qArray([11447,2]),_qArray([11448,1,"ⲹ"]),_qArray([11449,2]),_qArray([11450,1,"ⲻ"]),_qArray([11451,2]),_qArray([11452,1,"ⲽ"]),_qArray([11453,2]),_qArray([11454,1,"ⲿ"]),_qArray([11455,2]),_qArray([11456,1,"ⳁ"]),_qArray([11457,2]),_qArray([11458,1,"ⳃ"]),_qArray([11459,2]),_qArray([11460,1,"ⳅ"]),_qArray([11461,2]),_qArray([11462,1,"ⳇ"]),_qArray([11463,2]),_qArray([11464,1,"ⳉ"]),_qArray([11465,2]),_qArray([11466,1,"ⳋ"]),_qArray([11467,2]),_qArray([11468,1,"ⳍ"]),_qArray([11469,2]),_qArray([11470,1,"ⳏ"]),_qArray([11471,2]),_qArray([11472,1,"ⳑ"]),_qArray([11473,2]),_qArray([11474,1,"ⳓ"]),_qArray([11475,2]),_qArray([11476,1,"ⳕ"]),_qArray([11477,2]),_qArray([11478,1,"ⳗ"]),_qArray([11479,2]),_qArray([11480,1,"ⳙ"]),_qArray([11481,2]),_qArray([11482,1,"ⳛ"]),_qArray([11483,2]),_qArray([11484,1,"ⳝ"]),_qArray([11485,2]),_qArray([11486,1,"ⳟ"]),_qArray([11487,2]),_qArray([11488,1,"ⳡ"]),_qArray([11489,2]),_qArray([11490,1,"ⳣ"]),_qArray([_qArray([11491,11492]),2]),_qArray([_qArray([11493,11498]),2]),_qArray([11499,1,"ⳬ"]),_qArray([11500,2]),_qArray([11501,1,"ⳮ"]),_qArray([_qArray([11502,11505]),2]),_qArray([11506,1,"ⳳ"]),_qArray([11507,2]),_qArray([_qArray([11508,11512]),3]),_qArray([_qArray([11513,11519]),2]),_qArray([_qArray([11520,11557]),2]),_qArray([11558,3]),_qArray([11559,2]),_qArray([_qArray([11560,11564]),3]),_qArray([11565,2]),_qArray([_qArray([11566,11567]),3]),_qArray([_qArray([11568,11621]),2]),_qArray([_qArray([11622,11623]),2]),_qArray([_qArray([11624,11630]),3]),_qArray([11631,1,"ⵡ"]),_qArray([11632,2]),_qArray([_qArray([11633,11646]),3]),_qArray([11647,2]),_qArray([_qArray([11648,11670]),2]),_qArray([_qArray([11671,11679]),3]),_qArray([_qArray([11680,11686]),2]),_qArray([11687,3]),_qArray([_qArray([11688,11694]),2]),_qArray([11695,3]),_qArray([_qArray([11696,11702]),2]),_qArray([11703,3]),_qArray([_qArray([11704,11710]),2]),_qArray([11711,3]),_qArray([_qArray([11712,11718]),2]),_qArray([11719,3]),_qArray([_qArray([11720,11726]),2]),_qArray([11727,3]),_qArray([_qArray([11728,11734]),2]),_qArray([11735,3]),_qArray([_qArray([11736,11742]),2]),_qArray([11743,3]),_qArray([_qArray([11744,11775]),2]),_qArray([_qArray([11776,11799]),2]),_qArray([_qArray([11800,11803]),2]),_qArray([_qArray([11804,11805]),2]),_qArray([_qArray([11806,11822]),2]),_qArray([11823,2]),_qArray([11824,2]),_qArray([11825,2]),_qArray([_qArray([11826,11835]),2]),_qArray([_qArray([11836,11842]),2]),_qArray([_qArray([11843,11844]),2]),_qArray([_qArray([11845,11849]),2]),_qArray([_qArray([11850,11854]),2]),_qArray([11855,2]),_qArray([_qArray([11856,11858]),2]),_qArray([_qArray([11859,11869]),2]),_qArray([_qArray([11870,11903]),3]),_qArray([_qArray([11904,11929]),2]),_qArray([11930,3]),_qArray([_qArray([11931,11934]),2]),_qArray([11935,1,"母"]),_qArray([_qArray([11936,12018]),2]),_qArray([12019,1,"龟"]),_qArray([_qArray([12020,12031]),3]),_qArray([12032,1,"一"]),_qArray([12033,1,"丨"]),_qArray([12034,1,"丶"]),_qArray([12035,1,"丿"]),_qArray([12036,1,"乙"]),_qArray([12037,1,"亅"]),_qArray([12038,1,"二"]),_qArray([12039,1,"亠"]),_qArray([12040,1,"人"]),_qArray([12041,1,"儿"]),_qArray([12042,1,"入"]),_qArray([12043,1,"八"]),_qArray([12044,1,"冂"]),_qArray([12045,1,"冖"]),_qArray([12046,1,"冫"]),_qArray([12047,1,"几"]),_qArray([12048,1,"凵"]),_qArray([12049,1,"刀"]),_qArray([12050,1,"力"]),_qArray([12051,1,"勹"]),_qArray([12052,1,"匕"]),_qArray([12053,1,"匚"]),_qArray([12054,1,"匸"]),_qArray([12055,1,"十"]),_qArray([12056,1,"卜"]),_qArray([12057,1,"卩"]),_qArray([12058,1,"厂"]),_qArray([12059,1,"厶"]),_qArray([12060,1,"又"]),_qArray([12061,1,"口"]),_qArray([12062,1,"囗"]),_qArray([12063,1,"土"]),_qArray([12064,1,"士"]),_qArray([12065,1,"夂"]),_qArray([12066,1,"夊"]),_qArray([12067,1,"夕"]),_qArray([12068,1,"大"]),_qArray([12069,1,"女"]),_qArray([12070,1,"子"]),_qArray([12071,1,"宀"]),_qArray([12072,1,"寸"]),_qArray([12073,1,"小"]),_qArray([12074,1,"尢"]),_qArray([12075,1,"尸"]),_qArray([12076,1,"屮"]),_qArray([12077,1,"山"]),_qArray([12078,1,"巛"]),_qArray([12079,1,"工"]),_qArray([12080,1,"己"]),_qArray([12081,1,"巾"]),_qArray([12082,1,"干"]),_qArray([12083,1,"幺"]),_qArray([12084,1,"广"]),_qArray([12085,1,"廴"]),_qArray([12086,1,"廾"]),_qArray([12087,1,"弋"]),_qArray([12088,1,"弓"]),_qArray([12089,1,"彐"]),_qArray([12090,1,"彡"]),_qArray([12091,1,"彳"]),_qArray([12092,1,"心"]),_qArray([12093,1,"戈"]),_qArray([12094,1,"戶"]),_qArray([12095,1,"手"]),_qArray([12096,1,"支"]),_qArray([12097,1,"攴"]),_qArray([12098,1,"文"]),_qArray([12099,1,"斗"]),_qArray([12100,1,"斤"]),_qArray([12101,1,"方"]),_qArray([12102,1,"无"]),_qArray([12103,1,"日"]),_qArray([12104,1,"曰"]),_qArray([12105,1,"月"]),_qArray([12106,1,"木"]),_qArray([12107,1,"欠"]),_qArray([12108,1,"止"]),_qArray([12109,1,"歹"]),_qArray([12110,1,"殳"]),_qArray([12111,1,"毋"]),_qArray([12112,1,"比"]),_qArray([12113,1,"毛"]),_qArray([12114,1,"氏"]),_qArray([12115,1,"气"]),_qArray([12116,1,"水"]),_qArray([12117,1,"火"]),_qArray([12118,1,"爪"]),_qArray([12119,1,"父"]),_qArray([12120,1,"爻"]),_qArray([12121,1,"爿"]),_qArray([12122,1,"片"]),_qArray([12123,1,"牙"]),_qArray([12124,1,"牛"]),_qArray([12125,1,"犬"]),_qArray([12126,1,"玄"]),_qArray([12127,1,"玉"]),_qArray([12128,1,"瓜"]),_qArray([12129,1,"瓦"]),_qArray([12130,1,"甘"]),_qArray([12131,1,"生"]),_qArray([12132,1,"用"]),_qArray([12133,1,"田"]),_qArray([12134,1,"疋"]),_qArray([12135,1,"疒"]),_qArray([12136,1,"癶"]),_qArray([12137,1,"白"]),_qArray([12138,1,"皮"]),_qArray([12139,1,"皿"]),_qArray([12140,1,"目"]),_qArray([12141,1,"矛"]),_qArray([12142,1,"矢"]),_qArray([12143,1,"石"]),_qArray([12144,1,"示"]),_qArray([12145,1,"禸"]),_qArray([12146,1,"禾"]),_qArray([12147,1,"穴"]),_qArray([12148,1,"立"]),_qArray([12149,1,"竹"]),_qArray([12150,1,"米"]),_qArray([12151,1,"糸"]),_qArray([12152,1,"缶"]),_qArray([12153,1,"网"]),_qArray([12154,1,"羊"]),_qArray([12155,1,"羽"]),_qArray([12156,1,"老"]),_qArray([12157,1,"而"]),_qArray([12158,1,"耒"]),_qArray([12159,1,"耳"]),_qArray([12160,1,"聿"]),_qArray([12161,1,"肉"]),_qArray([12162,1,"臣"]),_qArray([12163,1,"自"]),_qArray([12164,1,"至"]),_qArray([12165,1,"臼"]),_qArray([12166,1,"舌"]),_qArray([12167,1,"舛"]),_qArray([12168,1,"舟"]),_qArray([12169,1,"艮"]),_qArray([12170,1,"色"]),_qArray([12171,1,"艸"]),_qArray([12172,1,"虍"]),_qArray([12173,1,"虫"]),_qArray([12174,1,"血"]),_qArray([12175,1,"行"]),_qArray([12176,1,"衣"]),_qArray([12177,1,"襾"]),_qArray([12178,1,"見"]),_qArray([12179,1,"角"]),_qArray([12180,1,"言"]),_qArray([12181,1,"谷"]),_qArray([12182,1,"豆"]),_qArray([12183,1,"豕"]),_qArray([12184,1,"豸"]),_qArray([12185,1,"貝"]),_qArray([12186,1,"赤"]),_qArray([12187,1,"走"]),_qArray([12188,1,"足"]),_qArray([12189,1,"身"]),_qArray([12190,1,"車"]),_qArray([12191,1,"辛"]),_qArray([12192,1,"辰"]),_qArray([12193,1,"辵"]),_qArray([12194,1,"邑"]),_qArray([12195,1,"酉"]),_qArray([12196,1,"釆"]),_qArray([12197,1,"里"]),_qArray([12198,1,"金"]),_qArray([12199,1,"長"]),_qArray([12200,1,"門"]),_qArray([12201,1,"阜"]),_qArray([12202,1,"隶"]),_qArray([12203,1,"隹"]),_qArray([12204,1,"雨"]),_qArray([12205,1,"靑"]),_qArray([12206,1,"非"]),_qArray([12207,1,"面"]),_qArray([12208,1,"革"]),_qArray([12209,1,"韋"]),_qArray([12210,1,"韭"]),_qArray([12211,1,"音"]),_qArray([12212,1,"頁"]),_qArray([12213,1,"風"]),_qArray([12214,1,"飛"]),_qArray([12215,1,"食"]),_qArray([12216,1,"首"]),_qArray([12217,1,"香"]),_qArray([12218,1,"馬"]),_qArray([12219,1,"骨"]),_qArray([12220,1,"高"]),_qArray([12221,1,"髟"]),_qArray([12222,1,"鬥"]),_qArray([12223,1,"鬯"]),_qArray([12224,1,"鬲"]),_qArray([12225,1,"鬼"]),_qArray([12226,1,"魚"]),_qArray([12227,1,"鳥"]),_qArray([12228,1,"鹵"]),_qArray([12229,1,"鹿"]),_qArray([12230,1,"麥"]),_qArray([12231,1,"麻"]),_qArray([12232,1,"黃"]),_qArray([12233,1,"黍"]),_qArray([12234,1,"黑"]),_qArray([12235,1,"黹"]),_qArray([12236,1,"黽"]),_qArray([12237,1,"鼎"]),_qArray([12238,1,"鼓"]),_qArray([12239,1,"鼠"]),_qArray([12240,1,"鼻"]),_qArray([12241,1,"齊"]),_qArray([12242,1,"齒"]),_qArray([12243,1,"龍"]),_qArray([12244,1,"龜"]),_qArray([12245,1,"龠"]),_qArray([_qArray([12246,12271]),3]),_qArray([_qArray([12272,12283]),3]),_qArray([_qArray([12284,12287]),3]),_qArray([12288,1," "]),_qArray([12289,2]),_qArray([12290,1,"."]),_qArray([_qArray([12291,12292]),2]),_qArray([_qArray([12293,12295]),2]),_qArray([_qArray([12296,12329]),2]),_qArray([_qArray([12330,12333]),2]),_qArray([_qArray([12334,12341]),2]),_qArray([12342,1,"〒"]),_qArray([12343,2]),_qArray([12344,1,"十"]),_qArray([12345,1,"卄"]),_qArray([12346,1,"卅"]),_qArray([12347,2]),_qArray([12348,2]),_qArray([12349,2]),_qArray([12350,2]),_qArray([12351,2]),_qArray([12352,3]),_qArray([_qArray([12353,12436]),2]),_qArray([_qArray([12437,12438]),2]),_qArray([_qArray([12439,12440]),3]),_qArray([_qArray([12441,12442]),2]),_qArray([12443,1," ゙"]),_qArray([12444,1," ゚"]),_qArray([_qArray([12445,12446]),2]),_qArray([12447,1,"より"]),_qArray([12448,2]),_qArray([_qArray([12449,12542]),2]),_qArray([12543,1,"コト"]),_qArray([_qArray([12544,12548]),3]),_qArray([_qArray([12549,12588]),2]),_qArray([12589,2]),_qArray([12590,2]),_qArray([12591,2]),_qArray([12592,3]),_qArray([12593,1,"ᄀ"]),_qArray([12594,1,"ᄁ"]),_qArray([12595,1,"ᆪ"]),_qArray([12596,1,"ᄂ"]),_qArray([12597,1,"ᆬ"]),_qArray([12598,1,"ᆭ"]),_qArray([12599,1,"ᄃ"]),_qArray([12600,1,"ᄄ"]),_qArray([12601,1,"ᄅ"]),_qArray([12602,1,"ᆰ"]),_qArray([12603,1,"ᆱ"]),_qArray([12604,1,"ᆲ"]),_qArray([12605,1,"ᆳ"]),_qArray([12606,1,"ᆴ"]),_qArray([12607,1,"ᆵ"]),_qArray([12608,1,"ᄚ"]),_qArray([12609,1,"ᄆ"]),_qArray([12610,1,"ᄇ"]),_qArray([12611,1,"ᄈ"]),_qArray([12612,1,"ᄡ"]),_qArray([12613,1,"ᄉ"]),_qArray([12614,1,"ᄊ"]),_qArray([12615,1,"ᄋ"]),_qArray([12616,1,"ᄌ"]),_qArray([12617,1,"ᄍ"]),_qArray([12618,1,"ᄎ"]),_qArray([12619,1,"ᄏ"]),_qArray([12620,1,"ᄐ"]),_qArray([12621,1,"ᄑ"]),_qArray([12622,1,"ᄒ"]),_qArray([12623,1,"ᅡ"]),_qArray([12624,1,"ᅢ"]),_qArray([12625,1,"ᅣ"]),_qArray([12626,1,"ᅤ"]),_qArray([12627,1,"ᅥ"]),_qArray([12628,1,"ᅦ"]),_qArray([12629,1,"ᅧ"]),_qArray([12630,1,"ᅨ"]),_qArray([12631,1,"ᅩ"]),_qArray([12632,1,"ᅪ"]),_qArray([12633,1,"ᅫ"]),_qArray([12634,1,"ᅬ"]),_qArray([12635,1,"ᅭ"]),_qArray([12636,1,"ᅮ"]),_qArray([12637,1,"ᅯ"]),_qArray([12638,1,"ᅰ"]),_qArray([12639,1,"ᅱ"]),_qArray([12640,1,"ᅲ"]),_qArray([12641,1,"ᅳ"]),_qArray([12642,1,"ᅴ"]),_qArray([12643,1,"ᅵ"]),_qArray([12644,7]),_qArray([12645,1,"ᄔ"]),_qArray([12646,1,"ᄕ"]),_qArray([12647,1,"ᇇ"]),_qArray([12648,1,"ᇈ"]),_qArray([12649,1,"ᇌ"]),_qArray([12650,1,"ᇎ"]),_qArray([12651,1,"ᇓ"]),_qArray([12652,1,"ᇗ"]),_qArray([12653,1,"ᇙ"]),_qArray([12654,1,"ᄜ"]),_qArray([12655,1,"ᇝ"]),_qArray([12656,1,"ᇟ"]),_qArray([12657,1,"ᄝ"]),_qArray([12658,1,"ᄞ"]),_qArray([12659,1,"ᄠ"]),_qArray([12660,1,"ᄢ"]),_qArray([12661,1,"ᄣ"]),_qArray([12662,1,"ᄧ"]),_qArray([12663,1,"ᄩ"]),_qArray([12664,1,"ᄫ"]),_qArray([12665,1,"ᄬ"]),_qArray([12666,1,"ᄭ"]),_qArray([12667,1,"ᄮ"]),_qArray([12668,1,"ᄯ"]),_qArray([12669,1,"ᄲ"]),_qArray([12670,1,"ᄶ"]),_qArray([12671,1,"ᅀ"]),_qArray([12672,1,"ᅇ"]),_qArray([12673,1,"ᅌ"]),_qArray([12674,1,"ᇱ"]),_qArray([12675,1,"ᇲ"]),_qArray([12676,1,"ᅗ"]),_qArray([12677,1,"ᅘ"]),_qArray([12678,1,"ᅙ"]),_qArray([12679,1,"ᆄ"]),_qArray([12680,1,"ᆅ"]),_qArray([12681,1,"ᆈ"]),_qArray([12682,1,"ᆑ"]),_qArray([12683,1,"ᆒ"]),_qArray([12684,1,"ᆔ"]),_qArray([12685,1,"ᆞ"]),_qArray([12686,1,"ᆡ"]),_qArray([12687,3]),_qArray([_qArray([12688,12689]),2]),_qArray([12690,1,"一"]),_qArray([12691,1,"二"]),_qArray([12692,1,"三"]),_qArray([12693,1,"四"]),_qArray([12694,1,"上"]),_qArray([12695,1,"中"]),_qArray([12696,1,"下"]),_qArray([12697,1,"甲"]),_qArray([12698,1,"乙"]),_qArray([12699,1,"丙"]),_qArray([12700,1,"丁"]),_qArray([12701,1,"天"]),_qArray([12702,1,"地"]),_qArray([12703,1,"人"]),_qArray([_qArray([12704,12727]),2]),_qArray([_qArray([12728,12730]),2]),_qArray([_qArray([12731,12735]),2]),_qArray([_qArray([12736,12751]),2]),_qArray([_qArray([12752,12771]),2]),_qArray([_qArray([12772,12773]),2]),_qArray([_qArray([12774,12782]),3]),_qArray([12783,3]),_qArray([_qArray([12784,12799]),2]),_qArray([12800,1,"(ᄀ)"]),_qArray([12801,1,"(ᄂ)"]),_qArray([12802,1,"(ᄃ)"]),_qArray([12803,1,"(ᄅ)"]),_qArray([12804,1,"(ᄆ)"]),_qArray([12805,1,"(ᄇ)"]),_qArray([12806,1,"(ᄉ)"]),_qArray([12807,1,"(ᄋ)"]),_qArray([12808,1,"(ᄌ)"]),_qArray([12809,1,"(ᄎ)"]),_qArray([12810,1,"(ᄏ)"]),_qArray([12811,1,"(ᄐ)"]),_qArray([12812,1,"(ᄑ)"]),_qArray([12813,1,"(ᄒ)"]),_qArray([12814,1,"(가)"]),_qArray([12815,1,"(나)"]),_qArray([12816,1,"(다)"]),_qArray([12817,1,"(라)"]),_qArray([12818,1,"(마)"]),_qArray([12819,1,"(바)"]),_qArray([12820,1,"(사)"]),_qArray([12821,1,"(아)"]),_qArray([12822,1,"(자)"]),_qArray([12823,1,"(차)"]),_qArray([12824,1,"(카)"]),_qArray([12825,1,"(타)"]),_qArray([12826,1,"(파)"]),_qArray([12827,1,"(하)"]),_qArray([12828,1,"(주)"]),_qArray([12829,1,"(오전)"]),_qArray([12830,1,"(오후)"]),_qArray([12831,3]),_qArray([12832,1,"(一)"]),_qArray([12833,1,"(二)"]),_qArray([12834,1,"(三)"]),_qArray([12835,1,"(四)"]),_qArray([12836,1,"(五)"]),_qArray([12837,1,"(六)"]),_qArray([12838,1,"(七)"]),_qArray([12839,1,"(八)"]),_qArray([12840,1,"(九)"]),_qArray([12841,1,"(十)"]),_qArray([12842,1,"(月)"]),_qArray([12843,1,"(火)"]),_qArray([12844,1,"(水)"]),_qArray([12845,1,"(木)"]),_qArray([12846,1,"(金)"]),_qArray([12847,1,"(土)"]),_qArray([12848,1,"(日)"]),_qArray([12849,1,"(株)"]),_qArray([12850,1,"(有)"]),_qArray([12851,1,"(社)"]),_qArray([12852,1,"(名)"]),_qArray([12853,1,"(特)"]),_qArray([12854,1,"(財)"]),_qArray([12855,1,"(祝)"]),_qArray([12856,1,"(労)"]),_qArray([12857,1,"(代)"]),_qArray([12858,1,"(呼)"]),_qArray([12859,1,"(学)"]),_qArray([12860,1,"(監)"]),_qArray([12861,1,"(企)"]),_qArray([12862,1,"(資)"]),_qArray([12863,1,"(協)"]),_qArray([12864,1,"(祭)"]),_qArray([12865,1,"(休)"]),_qArray([12866,1,"(自)"]),_qArray([12867,1,"(至)"]),_qArray([12868,1,"問"]),_qArray([12869,1,"幼"]),_qArray([12870,1,"文"]),_qArray([12871,1,"箏"]),_qArray([_qArray([12872,12879]),2]),_qArray([12880,1,"pte"]),_qArray([12881,1,"21"]),_qArray([12882,1,"22"]),_qArray([12883,1,"23"]),_qArray([12884,1,"24"]),_qArray([12885,1,"25"]),_qArray([12886,1,"26"]),_qArray([12887,1,"27"]),_qArray([12888,1,"28"]),_qArray([12889,1,"29"]),_qArray([12890,1,"30"]),_qArray([12891,1,"31"]),_qArray([12892,1,"32"]),_qArray([12893,1,"33"]),_qArray([12894,1,"34"]),_qArray([12895,1,"35"]),_qArray([12896,1,"ᄀ"]),_qArray([12897,1,"ᄂ"]),_qArray([12898,1,"ᄃ"]),_qArray([12899,1,"ᄅ"]),_qArray([12900,1,"ᄆ"]),_qArray([12901,1,"ᄇ"]),_qArray([12902,1,"ᄉ"]),_qArray([12903,1,"ᄋ"]),_qArray([12904,1,"ᄌ"]),_qArray([12905,1,"ᄎ"]),_qArray([12906,1,"ᄏ"]),_qArray([12907,1,"ᄐ"]),_qArray([12908,1,"ᄑ"]),_qArray([12909,1,"ᄒ"]),_qArray([12910,1,"가"]),_qArray([12911,1,"나"]),_qArray([12912,1,"다"]),_qArray([12913,1,"라"]),_qArray([12914,1,"마"]),_qArray([12915,1,"바"]),_qArray([12916,1,"사"]),_qArray([12917,1,"아"]),_qArray([12918,1,"자"]),_qArray([12919,1,"차"]),_qArray([12920,1,"카"]),_qArray([12921,1,"타"]),_qArray([12922,1,"파"]),_qArray([12923,1,"하"]),_qArray([12924,1,"참고"]),_qArray([12925,1,"주의"]),_qArray([12926,1,"우"]),_qArray([12927,2]),_qArray([12928,1,"一"]),_qArray([12929,1,"二"]),_qArray([12930,1,"三"]),_qArray([12931,1,"四"]),_qArray([12932,1,"五"]),_qArray([12933,1,"六"]),_qArray([12934,1,"七"]),_qArray([12935,1,"八"]),_qArray([12936,1,"九"]),_qArray([12937,1,"十"]),_qArray([12938,1,"月"]),_qArray([12939,1,"火"]),_qArray([12940,1,"水"]),_qArray([12941,1,"木"]),_qArray([12942,1,"金"]),_qArray([12943,1,"土"]),_qArray([12944,1,"日"]),_qArray([12945,1,"株"]),_qArray([12946,1,"有"]),_qArray([12947,1,"社"]),_qArray([12948,1,"名"]),_qArray([12949,1,"特"]),_qArray([12950,1,"財"]),_qArray([12951,1,"祝"]),_qArray([12952,1,"労"]),_qArray([12953,1,"秘"]),_qArray([12954,1,"男"]),_qArray([12955,1,"女"]),_qArray([12956,1,"適"]),_qArray([12957,1,"優"]),_qArray([12958,1,"印"]),_qArray([12959,1,"注"]),_qArray([12960,1,"項"]),_qArray([12961,1,"休"]),_qArray([12962,1,"写"]),_qArray([12963,1,"正"]),_qArray([12964,1,"上"]),_qArray([12965,1,"中"]),_qArray([12966,1,"下"]),_qArray([12967,1,"左"]),_qArray([12968,1,"右"]),_qArray([12969,1,"医"]),_qArray([12970,1,"宗"]),_qArray([12971,1,"学"]),_qArray([12972,1,"監"]),_qArray([12973,1,"企"]),_qArray([12974,1,"資"]),_qArray([12975,1,"協"]),_qArray([12976,1,"夜"]),_qArray([12977,1,"36"]),_qArray([12978,1,"37"]),_qArray([12979,1,"38"]),_qArray([12980,1,"39"]),_qArray([12981,1,"40"]),_qArray([12982,1,"41"]),_qArray([12983,1,"42"]),_qArray([12984,1,"43"]),_qArray([12985,1,"44"]),_qArray([12986,1,"45"]),_qArray([12987,1,"46"]),_qArray([12988,1,"47"]),_qArray([12989,1,"48"]),_qArray([12990,1,"49"]),_qArray([12991,1,"50"]),_qArray([12992,1,"1月"]),_qArray([12993,1,"2月"]),_qArray([12994,1,"3月"]),_qArray([12995,1,"4月"]),_qArray([12996,1,"5月"]),_qArray([12997,1,"6月"]),_qArray([12998,1,"7月"]),_qArray([12999,1,"8月"]),_qArray([13000,1,"9月"]),_qArray([13001,1,"10月"]),_qArray([13002,1,"11月"]),_qArray([13003,1,"12月"]),_qArray([13004,1,"hg"]),_qArray([13005,1,"erg"]),_qArray([13006,1,"ev"]),_qArray([13007,1,"ltd"]),_qArray([13008,1,"ア"]),_qArray([13009,1,"イ"]),_qArray([13010,1,"ウ"]),_qArray([13011,1,"エ"]),_qArray([13012,1,"オ"]),_qArray([13013,1,"カ"]),_qArray([13014,1,"キ"]),_qArray([13015,1,"ク"]),_qArray([13016,1,"ケ"]),_qArray([13017,1,"コ"]),_qArray([13018,1,"サ"]),_qArray([13019,1,"シ"]),_qArray([13020,1,"ス"]),_qArray([13021,1,"セ"]),_qArray([13022,1,"ソ"]),_qArray([13023,1,"タ"]),_qArray([13024,1,"チ"]),_qArray([13025,1,"ツ"]),_qArray([13026,1,"テ"]),_qArray([13027,1,"ト"]),_qArray([13028,1,"ナ"]),_qArray([13029,1,"ニ"]),_qArray([13030,1,"ヌ"]),_qArray([13031,1,"ネ"]),_qArray([13032,1,"ノ"]),_qArray([13033,1,"ハ"]),_qArray([13034,1,"ヒ"]),_qArray([13035,1,"フ"]),_qArray([13036,1,"ヘ"]),_qArray([13037,1,"ホ"]),_qArray([13038,1,"マ"]),_qArray([13039,1,"ミ"]),_qArray([13040,1,"ム"]),_qArray([13041,1,"メ"]),_qArray([13042,1,"モ"]),_qArray([13043,1,"ヤ"]),_qArray([13044,1,"ユ"]),_qArray([13045,1,"ヨ"]),_qArray([13046,1,"ラ"]),_qArray([13047,1,"リ"]),_qArray([13048,1,"ル"]),_qArray([13049,1,"レ"]),_qArray([13050,1,"ロ"]),_qArray([13051,1,"ワ"]),_qArray([13052,1,"ヰ"]),_qArray([13053,1,"ヱ"]),_qArray([13054,1,"ヲ"]),_qArray([13055,1,"令和"]),_qArray([13056,1,"アパート"]),_qArray([13057,1,"アルファ"]),_qArray([13058,1,"アンペア"]),_qArray([13059,1,"アール"]),_qArray([13060,1,"イニング"]),_qArray([13061,1,"インチ"]),_qArray([13062,1,"ウォン"]),_qArray([13063,1,"エスクード"]),_qArray([13064,1,"エーカー"]),_qArray([13065,1,"オンス"]),_qArray([13066,1,"オーム"]),_qArray([13067,1,"カイリ"]),_qArray([13068,1,"カラット"]),_qArray([13069,1,"カロリー"]),_qArray([13070,1,"ガロン"]),_qArray([13071,1,"ガンマ"]),_qArray([13072,1,"ギガ"]),_qArray([13073,1,"ギニー"]),_qArray([13074,1,"キュリー"]),_qArray([13075,1,"ギルダー"]),_qArray([13076,1,"キロ"]),_qArray([13077,1,"キログラム"]),_qArray([13078,1,"キロメートル"]),_qArray([13079,1,"キロワット"]),_qArray([13080,1,"グラム"]),_qArray([13081,1,"グラムトン"]),_qArray([13082,1,"クルゼイロ"]),_qArray([13083,1,"クローネ"]),_qArray([13084,1,"ケース"]),_qArray([13085,1,"コルナ"]),_qArray([13086,1,"コーポ"]),_qArray([13087,1,"サイクル"]),_qArray([13088,1,"サンチーム"]),_qArray([13089,1,"シリング"]),_qArray([13090,1,"センチ"]),_qArray([13091,1,"セント"]),_qArray([13092,1,"ダース"]),_qArray([13093,1,"デシ"]),_qArray([13094,1,"ドル"]),_qArray([13095,1,"トン"]),_qArray([13096,1,"ナノ"]),_qArray([13097,1,"ノット"]),_qArray([13098,1,"ハイツ"]),_qArray([13099,1,"パーセント"]),_qArray([13100,1,"パーツ"]),_qArray([13101,1,"バーレル"]),_qArray([13102,1,"ピアストル"]),_qArray([13103,1,"ピクル"]),_qArray([13104,1,"ピコ"]),_qArray([13105,1,"ビル"]),_qArray([13106,1,"ファラッド"]),_qArray([13107,1,"フィート"]),_qArray([13108,1,"ブッシェル"]),_qArray([13109,1,"フラン"]),_qArray([13110,1,"ヘクタール"]),_qArray([13111,1,"ペソ"]),_qArray([13112,1,"ペニヒ"]),_qArray([13113,1,"ヘルツ"]),_qArray([13114,1,"ペンス"]),_qArray([13115,1,"ページ"]),_qArray([13116,1,"ベータ"]),_qArray([13117,1,"ポイント"]),_qArray([13118,1,"ボルト"]),_qArray([13119,1,"ホン"]),_qArray([13120,1,"ポンド"]),_qArray([13121,1,"ホール"]),_qArray([13122,1,"ホーン"]),_qArray([13123,1,"マイクロ"]),_qArray([13124,1,"マイル"]),_qArray([13125,1,"マッハ"]),_qArray([13126,1,"マルク"]),_qArray([13127,1,"マンション"]),_qArray([13128,1,"ミクロン"]),_qArray([13129,1,"ミリ"]),_qArray([13130,1,"ミリバール"]),_qArray([13131,1,"メガ"]),_qArray([13132,1,"メガトン"]),_qArray([13133,1,"メートル"]),_qArray([13134,1,"ヤード"]),_qArray([13135,1,"ヤール"]),_qArray([13136,1,"ユアン"]),_qArray([13137,1,"リットル"]),_qArray([13138,1,"リラ"]),_qArray([13139,1,"ルピー"]),_qArray([13140,1,"ルーブル"]),_qArray([13141,1,"レム"]),_qArray([13142,1,"レントゲン"]),_qArray([13143,1,"ワット"]),_qArray([13144,1,"0点"]),_qArray([13145,1,"1点"]),_qArray([13146,1,"2点"]),_qArray([13147,1,"3点"]),_qArray([13148,1,"4点"]),_qArray([13149,1,"5点"]),_qArray([13150,1,"6点"]),_qArray([13151,1,"7点"]),_qArray([13152,1,"8点"]),_qArray([13153,1,"9点"]),_qArray([13154,1,"10点"]),_qArray([13155,1,"11点"]),_qArray([13156,1,"12点"]),_qArray([13157,1,"13点"]),_qArray([13158,1,"14点"]),_qArray([13159,1,"15点"]),_qArray([13160,1,"16点"]),_qArray([13161,1,"17点"]),_qArray([13162,1,"18点"]),_qArray([13163,1,"19点"]),_qArray([13164,1,"20点"]),_qArray([13165,1,"21点"]),_qArray([13166,1,"22点"]),_qArray([13167,1,"23点"]),_qArray([13168,1,"24点"]),_qArray([13169,1,"hpa"]),_qArray([13170,1,"da"]),_qArray([13171,1,"au"]),_qArray([13172,1,"bar"]),_qArray([13173,1,"ov"]),_qArray([13174,1,"pc"]),_qArray([13175,1,"dm"]),_qArray([13176,1,"dm2"]),_qArray([13177,1,"dm3"]),_qArray([13178,1,"iu"]),_qArray([13179,1,"平成"]),_qArray([13180,1,"昭和"]),_qArray([13181,1,"大正"]),_qArray([13182,1,"明治"]),_qArray([13183,1,"株式会社"]),_qArray([13184,1,"pa"]),_qArray([13185,1,"na"]),_qArray([13186,1,"μa"]),_qArray([13187,1,"ma"]),_qArray([13188,1,"ka"]),_qArray([13189,1,"kb"]),_qArray([13190,1,"mb"]),_qArray([13191,1,"gb"]),_qArray([13192,1,"cal"]),_qArray([13193,1,"kcal"]),_qArray([13194,1,"pf"]),_qArray([13195,1,"nf"]),_qArray([13196,1,"μf"]),_qArray([13197,1,"μg"]),_qArray([13198,1,"mg"]),_qArray([13199,1,"kg"]),_qArray([13200,1,"hz"]),_qArray([13201,1,"khz"]),_qArray([13202,1,"mhz"]),_qArray([13203,1,"ghz"]),_qArray([13204,1,"thz"]),_qArray([13205,1,"μl"]),_qArray([13206,1,"ml"]),_qArray([13207,1,"dl"]),_qArray([13208,1,"kl"]),_qArray([13209,1,"fm"]),_qArray([13210,1,"nm"]),_qArray([13211,1,"μm"]),_qArray([13212,1,"mm"]),_qArray([13213,1,"cm"]),_qArray([13214,1,"km"]),_qArray([13215,1,"mm2"]),_qArray([13216,1,"cm2"]),_qArray([13217,1,"m2"]),_qArray([13218,1,"km2"]),_qArray([13219,1,"mm3"]),_qArray([13220,1,"cm3"]),_qArray([13221,1,"m3"]),_qArray([13222,1,"km3"]),_qArray([13223,1,"m∕s"]),_qArray([13224,1,"m∕s2"]),_qArray([13225,1,"pa"]),_qArray([13226,1,"kpa"]),_qArray([13227,1,"mpa"]),_qArray([13228,1,"gpa"]),_qArray([13229,1,"rad"]),_qArray([13230,1,"rad∕s"]),_qArray([13231,1,"rad∕s2"]),_qArray([13232,1,"ps"]),_qArray([13233,1,"ns"]),_qArray([13234,1,"μs"]),_qArray([13235,1,"ms"]),_qArray([13236,1,"pv"]),_qArray([13237,1,"nv"]),_qArray([13238,1,"μv"]),_qArray([13239,1,"mv"]),_qArray([13240,1,"kv"]),_qArray([13241,1,"mv"]),_qArray([13242,1,"pw"]),_qArray([13243,1,"nw"]),_qArray([13244,1,"μw"]),_qArray([13245,1,"mw"]),_qArray([13246,1,"kw"]),_qArray([13247,1,"mw"]),_qArray([13248,1,"kω"]),_qArray([13249,1,"mω"]),_qArray([13250,3]),_qArray([13251,1,"bq"]),_qArray([13252,1,"cc"]),_qArray([13253,1,"cd"]),_qArray([13254,1,"c∕kg"]),_qArray([13255,3]),_qArray([13256,1,"db"]),_qArray([13257,1,"gy"]),_qArray([13258,1,"ha"]),_qArray([13259,1,"hp"]),_qArray([13260,1,"in"]),_qArray([13261,1,"kk"]),_qArray([13262,1,"km"]),_qArray([13263,1,"kt"]),_qArray([13264,1,"lm"]),_qArray([13265,1,"ln"]),_qArray([13266,1,"log"]),_qArray([13267,1,"lx"]),_qArray([13268,1,"mb"]),_qArray([13269,1,"mil"]),_qArray([13270,1,"mol"]),_qArray([13271,1,"ph"]),_qArray([13272,3]),_qArray([13273,1,"ppm"]),_qArray([13274,1,"pr"]),_qArray([13275,1,"sr"]),_qArray([13276,1,"sv"]),_qArray([13277,1,"wb"]),_qArray([13278,1,"v∕m"]),_qArray([13279,1,"a∕m"]),_qArray([13280,1,"1日"]),_qArray([13281,1,"2日"]),_qArray([13282,1,"3日"]),_qArray([13283,1,"4日"]),_qArray([13284,1,"5日"]),_qArray([13285,1,"6日"]),_qArray([13286,1,"7日"]),_qArray([13287,1,"8日"]),_qArray([13288,1,"9日"]),_qArray([13289,1,"10日"]),_qArray([13290,1,"11日"]),_qArray([13291,1,"12日"]),_qArray([13292,1,"13日"]),_qArray([13293,1,"14日"]),_qArray([13294,1,"15日"]),_qArray([13295,1,"16日"]),_qArray([13296,1,"17日"]),_qArray([13297,1,"18日"]),_qArray([13298,1,"19日"]),_qArray([13299,1,"20日"]),_qArray([13300,1,"21日"]),_qArray([13301,1,"22日"]),_qArray([13302,1,"23日"]),_qArray([13303,1,"24日"]),_qArray([13304,1,"25日"]),_qArray([13305,1,"26日"]),_qArray([13306,1,"27日"]),_qArray([13307,1,"28日"]),_qArray([13308,1,"29日"]),_qArray([13309,1,"30日"]),_qArray([13310,1,"31日"]),_qArray([13311,1,"gal"]),_qArray([_qArray([13312,19893]),2]),_qArray([_qArray([19894,19903]),2]),_qArray([_qArray([19904,19967]),2]),_qArray([_qArray([19968,40869]),2]),_qArray([_qArray([40870,40891]),2]),_qArray([_qArray([40892,40899]),2]),_qArray([_qArray([40900,40907]),2]),_qArray([40908,2]),_qArray([_qArray([40909,40917]),2]),_qArray([_qArray([40918,40938]),2]),_qArray([_qArray([40939,40943]),2]),_qArray([_qArray([40944,40956]),2]),_qArray([_qArray([40957,40959]),2]),_qArray([_qArray([40960,42124]),2]),_qArray([_qArray([42125,42127]),3]),_qArray([_qArray([42128,42145]),2]),_qArray([_qArray([42146,42147]),2]),_qArray([_qArray([42148,42163]),2]),_qArray([42164,2]),_qArray([_qArray([42165,42176]),2]),_qArray([42177,2]),_qArray([_qArray([42178,42180]),2]),_qArray([42181,2]),_qArray([42182,2]),_qArray([_qArray([42183,42191]),3]),_qArray([_qArray([42192,42237]),2]),_qArray([_qArray([42238,42239]),2]),_qArray([_qArray([42240,42508]),2]),_qArray([_qArray([42509,42511]),2]),_qArray([_qArray([42512,42539]),2]),_qArray([_qArray([42540,42559]),3]),_qArray([42560,1,"ꙁ"]),_qArray([42561,2]),_qArray([42562,1,"ꙃ"]),_qArray([42563,2]),_qArray([42564,1,"ꙅ"]),_qArray([42565,2]),_qArray([42566,1,"ꙇ"]),_qArray([42567,2]),_qArray([42568,1,"ꙉ"]),_qArray([42569,2]),_qArray([42570,1,"ꙋ"]),_qArray([42571,2]),_qArray([42572,1,"ꙍ"]),_qArray([42573,2]),_qArray([42574,1,"ꙏ"]),_qArray([42575,2]),_qArray([42576,1,"ꙑ"]),_qArray([42577,2]),_qArray([42578,1,"ꙓ"]),_qArray([42579,2]),_qArray([42580,1,"ꙕ"]),_qArray([42581,2]),_qArray([42582,1,"ꙗ"]),_qArray([42583,2]),_qArray([42584,1,"ꙙ"]),_qArray([42585,2]),_qArray([42586,1,"ꙛ"]),_qArray([42587,2]),_qArray([42588,1,"ꙝ"]),_qArray([42589,2]),_qArray([42590,1,"ꙟ"]),_qArray([42591,2]),_qArray([42592,1,"ꙡ"]),_qArray([42593,2]),_qArray([42594,1,"ꙣ"]),_qArray([42595,2]),_qArray([42596,1,"ꙥ"]),_qArray([42597,2]),_qArray([42598,1,"ꙧ"]),_qArray([42599,2]),_qArray([42600,1,"ꙩ"]),_qArray([42601,2]),_qArray([42602,1,"ꙫ"]),_qArray([42603,2]),_qArray([42604,1,"ꙭ"]),_qArray([_qArray([42605,42607]),2]),_qArray([_qArray([42608,42611]),2]),_qArray([_qArray([42612,42619]),2]),_qArray([_qArray([42620,42621]),2]),_qArray([42622,2]),_qArray([42623,2]),_qArray([42624,1,"ꚁ"]),_qArray([42625,2]),_qArray([42626,1,"ꚃ"]),_qArray([42627,2]),_qArray([42628,1,"ꚅ"]),_qArray([42629,2]),_qArray([42630,1,"ꚇ"]),_qArray([42631,2]),_qArray([42632,1,"ꚉ"]),_qArray([42633,2]),_qArray([42634,1,"ꚋ"]),_qArray([42635,2]),_qArray([42636,1,"ꚍ"]),_qArray([42637,2]),_qArray([42638,1,"ꚏ"]),_qArray([42639,2]),_qArray([42640,1,"ꚑ"]),_qArray([42641,2]),_qArray([42642,1,"ꚓ"]),_qArray([42643,2]),_qArray([42644,1,"ꚕ"]),_qArray([42645,2]),_qArray([42646,1,"ꚗ"]),_qArray([42647,2]),_qArray([42648,1,"ꚙ"]),_qArray([42649,2]),_qArray([42650,1,"ꚛ"]),_qArray([42651,2]),_qArray([42652,1,"ъ"]),_qArray([42653,1,"ь"]),_qArray([42654,2]),_qArray([42655,2]),_qArray([_qArray([42656,42725]),2]),_qArray([_qArray([42726,42735]),2]),_qArray([_qArray([42736,42737]),2]),_qArray([_qArray([42738,42743]),2]),_qArray([_qArray([42744,42751]),3]),_qArray([_qArray([42752,42774]),2]),_qArray([_qArray([42775,42778]),2]),_qArray([_qArray([42779,42783]),2]),_qArray([_qArray([42784,42785]),2]),_qArray([42786,1,"ꜣ"]),_qArray([42787,2]),_qArray([42788,1,"ꜥ"]),_qArray([42789,2]),_qArray([42790,1,"ꜧ"]),_qArray([42791,2]),_qArray([42792,1,"ꜩ"]),_qArray([42793,2]),_qArray([42794,1,"ꜫ"]),_qArray([42795,2]),_qArray([42796,1,"ꜭ"]),_qArray([42797,2]),_qArray([42798,1,"ꜯ"]),_qArray([_qArray([42799,42801]),2]),_qArray([42802,1,"ꜳ"]),_qArray([42803,2]),_qArray([42804,1,"ꜵ"]),_qArray([42805,2]),_qArray([42806,1,"ꜷ"]),_qArray([42807,2]),_qArray([42808,1,"ꜹ"]),_qArray([42809,2]),_qArray([42810,1,"ꜻ"]),_qArray([42811,2]),_qArray([42812,1,"ꜽ"]),_qArray([42813,2]),_qArray([42814,1,"ꜿ"]),_qArray([42815,2]),_qArray([42816,1,"ꝁ"]),_qArray([42817,2]),_qArray([42818,1,"ꝃ"]),_qArray([42819,2]),_qArray([42820,1,"ꝅ"]),_qArray([42821,2]),_qArray([42822,1,"ꝇ"]),_qArray([42823,2]),_qArray([42824,1,"ꝉ"]),_qArray([42825,2]),_qArray([42826,1,"ꝋ"]),_qArray([42827,2]),_qArray([42828,1,"ꝍ"]),_qArray([42829,2]),_qArray([42830,1,"ꝏ"]),_qArray([42831,2]),_qArray([42832,1,"ꝑ"]),_qArray([42833,2]),_qArray([42834,1,"ꝓ"]),_qArray([42835,2]),_qArray([42836,1,"ꝕ"]),_qArray([42837,2]),_qArray([42838,1,"ꝗ"]),_qArray([42839,2]),_qArray([42840,1,"ꝙ"]),_qArray([42841,2]),_qArray([42842,1,"ꝛ"]),_qArray([42843,2]),_qArray([42844,1,"ꝝ"]),_qArray([42845,2]),_qArray([42846,1,"ꝟ"]),_qArray([42847,2]),_qArray([42848,1,"ꝡ"]),_qArray([42849,2]),_qArray([42850,1,"ꝣ"]),_qArray([42851,2]),_qArray([42852,1,"ꝥ"]),_qArray([42853,2]),_qArray([42854,1,"ꝧ"]),_qArray([42855,2]),_qArray([42856,1,"ꝩ"]),_qArray([42857,2]),_qArray([42858,1,"ꝫ"]),_qArray([42859,2]),_qArray([42860,1,"ꝭ"]),_qArray([42861,2]),_qArray([42862,1,"ꝯ"]),_qArray([42863,2]),_qArray([42864,1,"ꝯ"]),_qArray([_qArray([42865,42872]),2]),_qArray([42873,1,"ꝺ"]),_qArray([42874,2]),_qArray([42875,1,"ꝼ"]),_qArray([42876,2]),_qArray([42877,1,"ᵹ"]),_qArray([42878,1,"ꝿ"]),_qArray([42879,2]),_qArray([42880,1,"ꞁ"]),_qArray([42881,2]),_qArray([42882,1,"ꞃ"]),_qArray([42883,2]),_qArray([42884,1,"ꞅ"]),_qArray([42885,2]),_qArray([42886,1,"ꞇ"]),_qArray([_qArray([42887,42888]),2]),_qArray([_qArray([42889,42890]),2]),_qArray([42891,1,"ꞌ"]),_qArray([42892,2]),_qArray([42893,1,"ɥ"]),_qArray([42894,2]),_qArray([42895,2]),_qArray([42896,1,"ꞑ"]),_qArray([42897,2]),_qArray([42898,1,"ꞓ"]),_qArray([42899,2]),_qArray([_qArray([42900,42901]),2]),_qArray([42902,1,"ꞗ"]),_qArray([42903,2]),_qArray([42904,1,"ꞙ"]),_qArray([42905,2]),_qArray([42906,1,"ꞛ"]),_qArray([42907,2]),_qArray([42908,1,"ꞝ"]),_qArray([42909,2]),_qArray([42910,1,"ꞟ"]),_qArray([42911,2]),_qArray([42912,1,"ꞡ"]),_qArray([42913,2]),_qArray([42914,1,"ꞣ"]),_qArray([42915,2]),_qArray([42916,1,"ꞥ"]),_qArray([42917,2]),_qArray([42918,1,"ꞧ"]),_qArray([42919,2]),_qArray([42920,1,"ꞩ"]),_qArray([42921,2]),_qArray([42922,1,"ɦ"]),_qArray([42923,1,"ɜ"]),_qArray([42924,1,"ɡ"]),_qArray([42925,1,"ɬ"]),_qArray([42926,1,"ɪ"]),_qArray([42927,2]),_qArray([42928,1,"ʞ"]),_qArray([42929,1,"ʇ"]),_qArray([42930,1,"ʝ"]),_qArray([42931,1,"ꭓ"]),_qArray([42932,1,"ꞵ"]),_qArray([42933,2]),_qArray([42934,1,"ꞷ"]),_qArray([42935,2]),_qArray([42936,1,"ꞹ"]),_qArray([42937,2]),_qArray([42938,1,"ꞻ"]),_qArray([42939,2]),_qArray([42940,1,"ꞽ"]),_qArray([42941,2]),_qArray([42942,1,"ꞿ"]),_qArray([42943,2]),_qArray([42944,1,"ꟁ"]),_qArray([42945,2]),_qArray([42946,1,"ꟃ"]),_qArray([42947,2]),_qArray([42948,1,"ꞔ"]),_qArray([42949,1,"ʂ"]),_qArray([42950,1,"ᶎ"]),_qArray([42951,1,"ꟈ"]),_qArray([42952,2]),_qArray([42953,1,"ꟊ"]),_qArray([42954,2]),_qArray([42955,1,"ɤ"]),_qArray([42956,1,"ꟍ"]),_qArray([42957,2]),_qArray([42958,1,"꟏"]),_qArray([42959,2]),_qArray([42960,1,"ꟑ"]),_qArray([42961,2]),_qArray([42962,1,"ꟓ"]),_qArray([42963,2]),_qArray([42964,1,"ꟕ"]),_qArray([42965,2]),_qArray([42966,1,"ꟗ"]),_qArray([42967,2]),_qArray([42968,1,"ꟙ"]),_qArray([42969,2]),_qArray([42970,1,"ꟛ"]),_qArray([42971,2]),_qArray([42972,1,"ƛ"]),_qArray([_qArray([42973,42992]),3]),_qArray([42993,1,"s"]),_qArray([42994,1,"c"]),_qArray([42995,1,"f"]),_qArray([42996,1,"q"]),_qArray([42997,1,"ꟶ"]),_qArray([42998,2]),_qArray([42999,2]),_qArray([43000,1,"ħ"]),_qArray([43001,1,"œ"]),_qArray([43002,2]),_qArray([_qArray([43003,43007]),2]),_qArray([_qArray([43008,43047]),2]),_qArray([_qArray([43048,43051]),2]),_qArray([43052,2]),_qArray([_qArray([43053,43055]),3]),_qArray([_qArray([43056,43065]),2]),_qArray([_qArray([43066,43071]),3]),_qArray([_qArray([43072,43123]),2]),_qArray([_qArray([43124,43127]),2]),_qArray([_qArray([43128,43135]),3]),_qArray([_qArray([43136,43204]),2]),_qArray([43205,2]),_qArray([_qArray([43206,43213]),3]),_qArray([_qArray([43214,43215]),2]),_qArray([_qArray([43216,43225]),2]),_qArray([_qArray([43226,43231]),3]),_qArray([_qArray([43232,43255]),2]),_qArray([_qArray([43256,43258]),2]),_qArray([43259,2]),_qArray([43260,2]),_qArray([43261,2]),_qArray([_qArray([43262,43263]),2]),_qArray([_qArray([43264,43309]),2]),_qArray([_qArray([43310,43311]),2]),_qArray([_qArray([43312,43347]),2]),_qArray([_qArray([43348,43358]),3]),_qArray([43359,2]),_qArray([_qArray([43360,43388]),2]),_qArray([_qArray([43389,43391]),3]),_qArray([_qArray([43392,43456]),2]),_qArray([_qArray([43457,43469]),2]),_qArray([43470,3]),_qArray([_qArray([43471,43481]),2]),_qArray([_qArray([43482,43485]),3]),_qArray([_qArray([43486,43487]),2]),_qArray([_qArray([43488,43518]),2]),_qArray([43519,3]),_qArray([_qArray([43520,43574]),2]),_qArray([_qArray([43575,43583]),3]),_qArray([_qArray([43584,43597]),2]),_qArray([_qArray([43598,43599]),3]),_qArray([_qArray([43600,43609]),2]),_qArray([_qArray([43610,43611]),3]),_qArray([_qArray([43612,43615]),2]),_qArray([_qArray([43616,43638]),2]),_qArray([_qArray([43639,43641]),2]),_qArray([_qArray([43642,43643]),2]),_qArray([_qArray([43644,43647]),2]),_qArray([_qArray([43648,43714]),2]),_qArray([_qArray([43715,43738]),3]),_qArray([_qArray([43739,43741]),2]),_qArray([_qArray([43742,43743]),2]),_qArray([_qArray([43744,43759]),2]),_qArray([_qArray([43760,43761]),2]),_qArray([_qArray([43762,43766]),2]),_qArray([_qArray([43767,43776]),3]),_qArray([_qArray([43777,43782]),2]),_qArray([_qArray([43783,43784]),3]),_qArray([_qArray([43785,43790]),2]),_qArray([_qArray([43791,43792]),3]),_qArray([_qArray([43793,43798]),2]),_qArray([_qArray([43799,43807]),3]),_qArray([_qArray([43808,43814]),2]),_qArray([43815,3]),_qArray([_qArray([43816,43822]),2]),_qArray([43823,3]),_qArray([_qArray([43824,43866]),2]),_qArray([43867,2]),_qArray([43868,1,"ꜧ"]),_qArray([43869,1,"ꬷ"]),_qArray([43870,1,"ɫ"]),_qArray([43871,1,"ꭒ"]),_qArray([_qArray([43872,43875]),2]),_qArray([_qArray([43876,43877]),2]),_qArray([_qArray([43878,43879]),2]),_qArray([43880,2]),_qArray([43881,1,"ʍ"]),_qArray([_qArray([43882,43883]),2]),_qArray([_qArray([43884,43887]),3]),_qArray([43888,1,"Ꭰ"]),_qArray([43889,1,"Ꭱ"]),_qArray([43890,1,"Ꭲ"]),_qArray([43891,1,"Ꭳ"]),_qArray([43892,1,"Ꭴ"]),_qArray([43893,1,"Ꭵ"]),_qArray([43894,1,"Ꭶ"]),_qArray([43895,1,"Ꭷ"]),_qArray([43896,1,"Ꭸ"]),_qArray([43897,1,"Ꭹ"]),_qArray([43898,1,"Ꭺ"]),_qArray([43899,1,"Ꭻ"]),_qArray([43900,1,"Ꭼ"]),_qArray([43901,1,"Ꭽ"]),_qArray([43902,1,"Ꭾ"]),_qArray([43903,1,"Ꭿ"]),_qArray([43904,1,"Ꮀ"]),_qArray([43905,1,"Ꮁ"]),_qArray([43906,1,"Ꮂ"]),_qArray([43907,1,"Ꮃ"]),_qArray([43908,1,"Ꮄ"]),_qArray([43909,1,"Ꮅ"]),_qArray([43910,1,"Ꮆ"]),_qArray([43911,1,"Ꮇ"]),_qArray([43912,1,"Ꮈ"]),_qArray([43913,1,"Ꮉ"]),_qArray([43914,1,"Ꮊ"]),_qArray([43915,1,"Ꮋ"]),_qArray([43916,1,"Ꮌ"]),_qArray([43917,1,"Ꮍ"]),_qArray([43918,1,"Ꮎ"]),_qArray([43919,1,"Ꮏ"]),_qArray([43920,1,"Ꮐ"]),_qArray([43921,1,"Ꮑ"]),_qArray([43922,1,"Ꮒ"]),_qArray([43923,1,"Ꮓ"]),_qArray([43924,1,"Ꮔ"]),_qArray([43925,1,"Ꮕ"]),_qArray([43926,1,"Ꮖ"]),_qArray([43927,1,"Ꮗ"]),_qArray([43928,1,"Ꮘ"]),_qArray([43929,1,"Ꮙ"]),_qArray([43930,1,"Ꮚ"]),_qArray([43931,1,"Ꮛ"]),_qArray([43932,1,"Ꮜ"]),_qArray([43933,1,"Ꮝ"]),_qArray([43934,1,"Ꮞ"]),_qArray([43935,1,"Ꮟ"]),_qArray([43936,1,"Ꮠ"]),_qArray([43937,1,"Ꮡ"]),_qArray([43938,1,"Ꮢ"]),_qArray([43939,1,"Ꮣ"]),_qArray([43940,1,"Ꮤ"]),_qArray([43941,1,"Ꮥ"]),_qArray([43942,1,"Ꮦ"]),_qArray([43943,1,"Ꮧ"]),_qArray([43944,1,"Ꮨ"]),_qArray([43945,1,"Ꮩ"]),_qArray([43946,1,"Ꮪ"]),_qArray([43947,1,"Ꮫ"]),_qArray([43948,1,"Ꮬ"]),_qArray([43949,1,"Ꮭ"]),_qArray([43950,1,"Ꮮ"]),_qArray([43951,1,"Ꮯ"]),_qArray([43952,1,"Ꮰ"]),_qArray([43953,1,"Ꮱ"]),_qArray([43954,1,"Ꮲ"]),_qArray([43955,1,"Ꮳ"]),_qArray([43956,1,"Ꮴ"]),_qArray([43957,1,"Ꮵ"]),_qArray([43958,1,"Ꮶ"]),_qArray([43959,1,"Ꮷ"]),_qArray([43960,1,"Ꮸ"]),_qArray([43961,1,"Ꮹ"]),_qArray([43962,1,"Ꮺ"]),_qArray([43963,1,"Ꮻ"]),_qArray([43964,1,"Ꮼ"]),_qArray([43965,1,"Ꮽ"]),_qArray([43966,1,"Ꮾ"]),_qArray([43967,1,"Ꮿ"]),_qArray([_qArray([43968,44010]),2]),_qArray([44011,2]),_qArray([_qArray([44012,44013]),2]),_qArray([_qArray([44014,44015]),3]),_qArray([_qArray([44016,44025]),2]),_qArray([_qArray([44026,44031]),3]),_qArray([_qArray([44032,55203]),2]),_qArray([_qArray([55204,55215]),3]),_qArray([_qArray([55216,55238]),2]),_qArray([_qArray([55239,55242]),3]),_qArray([_qArray([55243,55291]),2]),_qArray([_qArray([55292,55295]),3]),_qArray([_qArray([55296,57343]),3]),_qArray([_qArray([57344,63743]),3]),_qArray([63744,1,"豈"]),_qArray([63745,1,"更"]),_qArray([63746,1,"車"]),_qArray([63747,1,"賈"]),_qArray([63748,1,"滑"]),_qArray([63749,1,"串"]),_qArray([63750,1,"句"]),_qArray([_qArray([63751,63752]),1,"龜"]),_qArray([63753,1,"契"]),_qArray([63754,1,"金"]),_qArray([63755,1,"喇"]),_qArray([63756,1,"奈"]),_qArray([63757,1,"懶"]),_qArray([63758,1,"癩"]),_qArray([63759,1,"羅"]),_qArray([63760,1,"蘿"]),_qArray([63761,1,"螺"]),_qArray([63762,1,"裸"]),_qArray([63763,1,"邏"]),_qArray([63764,1,"樂"]),_qArray([63765,1,"洛"]),_qArray([63766,1,"烙"]),_qArray([63767,1,"珞"]),_qArray([63768,1,"落"]),_qArray([63769,1,"酪"]),_qArray([63770,1,"駱"]),_qArray([63771,1,"亂"]),_qArray([63772,1,"卵"]),_qArray([63773,1,"欄"]),_qArray([63774,1,"爛"]),_qArray([63775,1,"蘭"]),_qArray([63776,1,"鸞"]),_qArray([63777,1,"嵐"]),_qArray([63778,1,"濫"]),_qArray([63779,1,"藍"]),_qArray([63780,1,"襤"]),_qArray([63781,1,"拉"]),_qArray([63782,1,"臘"]),_qArray([63783,1,"蠟"]),_qArray([63784,1,"廊"]),_qArray([63785,1,"朗"]),_qArray([63786,1,"浪"]),_qArray([63787,1,"狼"]),_qArray([63788,1,"郎"]),_qArray([63789,1,"來"]),_qArray([63790,1,"冷"]),_qArray([63791,1,"勞"]),_qArray([63792,1,"擄"]),_qArray([63793,1,"櫓"]),_qArray([63794,1,"爐"]),_qArray([63795,1,"盧"]),_qArray([63796,1,"老"]),_qArray([63797,1,"蘆"]),_qArray([63798,1,"虜"]),_qArray([63799,1,"路"]),_qArray([63800,1,"露"]),_qArray([63801,1,"魯"]),_qArray([63802,1,"鷺"]),_qArray([63803,1,"碌"]),_qArray([63804,1,"祿"]),_qArray([63805,1,"綠"]),_qArray([63806,1,"菉"]),_qArray([63807,1,"錄"]),_qArray([63808,1,"鹿"]),_qArray([63809,1,"論"]),_qArray([63810,1,"壟"]),_qArray([63811,1,"弄"]),_qArray([63812,1,"籠"]),_qArray([63813,1,"聾"]),_qArray([63814,1,"牢"]),_qArray([63815,1,"磊"]),_qArray([63816,1,"賂"]),_qArray([63817,1,"雷"]),_qArray([63818,1,"壘"]),_qArray([63819,1,"屢"]),_qArray([63820,1,"樓"]),_qArray([63821,1,"淚"]),_qArray([63822,1,"漏"]),_qArray([63823,1,"累"]),_qArray([63824,1,"縷"]),_qArray([63825,1,"陋"]),_qArray([63826,1,"勒"]),_qArray([63827,1,"肋"]),_qArray([63828,1,"凜"]),_qArray([63829,1,"凌"]),_qArray([63830,1,"稜"]),_qArray([63831,1,"綾"]),_qArray([63832,1,"菱"]),_qArray([63833,1,"陵"]),_qArray([63834,1,"讀"]),_qArray([63835,1,"拏"]),_qArray([63836,1,"樂"]),_qArray([63837,1,"諾"]),_qArray([63838,1,"丹"]),_qArray([63839,1,"寧"]),_qArray([63840,1,"怒"]),_qArray([63841,1,"率"]),_qArray([63842,1,"異"]),_qArray([63843,1,"北"]),_qArray([63844,1,"磻"]),_qArray([63845,1,"便"]),_qArray([63846,1,"復"]),_qArray([63847,1,"不"]),_qArray([63848,1,"泌"]),_qArray([63849,1,"數"]),_qArray([63850,1,"索"]),_qArray([63851,1,"參"]),_qArray([63852,1,"塞"]),_qArray([63853,1,"省"]),_qArray([63854,1,"葉"]),_qArray([63855,1,"說"]),_qArray([63856,1,"殺"]),_qArray([63857,1,"辰"]),_qArray([63858,1,"沈"]),_qArray([63859,1,"拾"]),_qArray([63860,1,"若"]),_qArray([63861,1,"掠"]),_qArray([63862,1,"略"]),_qArray([63863,1,"亮"]),_qArray([63864,1,"兩"]),_qArray([63865,1,"凉"]),_qArray([63866,1,"梁"]),_qArray([63867,1,"糧"]),_qArray([63868,1,"良"]),_qArray([63869,1,"諒"]),_qArray([63870,1,"量"]),_qArray([63871,1,"勵"]),_qArray([63872,1,"呂"]),_qArray([63873,1,"女"]),_qArray([63874,1,"廬"]),_qArray([63875,1,"旅"]),_qArray([63876,1,"濾"]),_qArray([63877,1,"礪"]),_qArray([63878,1,"閭"]),_qArray([63879,1,"驪"]),_qArray([63880,1,"麗"]),_qArray([63881,1,"黎"]),_qArray([63882,1,"力"]),_qArray([63883,1,"曆"]),_qArray([63884,1,"歷"]),_qArray([63885,1,"轢"]),_qArray([63886,1,"年"]),_qArray([63887,1,"憐"]),_qArray([63888,1,"戀"]),_qArray([63889,1,"撚"]),_qArray([63890,1,"漣"]),_qArray([63891,1,"煉"]),_qArray([63892,1,"璉"]),_qArray([63893,1,"秊"]),_qArray([63894,1,"練"]),_qArray([63895,1,"聯"]),_qArray([63896,1,"輦"]),_qArray([63897,1,"蓮"]),_qArray([63898,1,"連"]),_qArray([63899,1,"鍊"]),_qArray([63900,1,"列"]),_qArray([63901,1,"劣"]),_qArray([63902,1,"咽"]),_qArray([63903,1,"烈"]),_qArray([63904,1,"裂"]),_qArray([63905,1,"說"]),_qArray([63906,1,"廉"]),_qArray([63907,1,"念"]),_qArray([63908,1,"捻"]),_qArray([63909,1,"殮"]),_qArray([63910,1,"簾"]),_qArray([63911,1,"獵"]),_qArray([63912,1,"令"]),_qArray([63913,1,"囹"]),_qArray([63914,1,"寧"]),_qArray([63915,1,"嶺"]),_qArray([63916,1,"怜"]),_qArray([63917,1,"玲"]),_qArray([63918,1,"瑩"]),_qArray([63919,1,"羚"]),_qArray([63920,1,"聆"]),_qArray([63921,1,"鈴"]),_qArray([63922,1,"零"]),_qArray([63923,1,"靈"]),_qArray([63924,1,"領"]),_qArray([63925,1,"例"]),_qArray([63926,1,"禮"]),_qArray([63927,1,"醴"]),_qArray([63928,1,"隸"]),_qArray([63929,1,"惡"]),_qArray([63930,1,"了"]),_qArray([63931,1,"僚"]),_qArray([63932,1,"寮"]),_qArray([63933,1,"尿"]),_qArray([63934,1,"料"]),_qArray([63935,1,"樂"]),_qArray([63936,1,"燎"]),_qArray([63937,1,"療"]),_qArray([63938,1,"蓼"]),_qArray([63939,1,"遼"]),_qArray([63940,1,"龍"]),_qArray([63941,1,"暈"]),_qArray([63942,1,"阮"]),_qArray([63943,1,"劉"]),_qArray([63944,1,"杻"]),_qArray([63945,1,"柳"]),_qArray([63946,1,"流"]),_qArray([63947,1,"溜"]),_qArray([63948,1,"琉"]),_qArray([63949,1,"留"]),_qArray([63950,1,"硫"]),_qArray([63951,1,"紐"]),_qArray([63952,1,"類"]),_qArray([63953,1,"六"]),_qArray([63954,1,"戮"]),_qArray([63955,1,"陸"]),_qArray([63956,1,"倫"]),_qArray([63957,1,"崙"]),_qArray([63958,1,"淪"]),_qArray([63959,1,"輪"]),_qArray([63960,1,"律"]),_qArray([63961,1,"慄"]),_qArray([63962,1,"栗"]),_qArray([63963,1,"率"]),_qArray([63964,1,"隆"]),_qArray([63965,1,"利"]),_qArray([63966,1,"吏"]),_qArray([63967,1,"履"]),_qArray([63968,1,"易"]),_qArray([63969,1,"李"]),_qArray([63970,1,"梨"]),_qArray([63971,1,"泥"]),_qArray([63972,1,"理"]),_qArray([63973,1,"痢"]),_qArray([63974,1,"罹"]),_qArray([63975,1,"裏"]),_qArray([63976,1,"裡"]),_qArray([63977,1,"里"]),_qArray([63978,1,"離"]),_qArray([63979,1,"匿"]),_qArray([63980,1,"溺"]),_qArray([63981,1,"吝"]),_qArray([63982,1,"燐"]),_qArray([63983,1,"璘"]),_qArray([63984,1,"藺"]),_qArray([63985,1,"隣"]),_qArray([63986,1,"鱗"]),_qArray([63987,1,"麟"]),_qArray([63988,1,"林"]),_qArray([63989,1,"淋"]),_qArray([63990,1,"臨"]),_qArray([63991,1,"立"]),_qArray([63992,1,"笠"]),_qArray([63993,1,"粒"]),_qArray([63994,1,"狀"]),_qArray([63995,1,"炙"]),_qArray([63996,1,"識"]),_qArray([63997,1,"什"]),_qArray([63998,1,"茶"]),_qArray([63999,1,"刺"]),_qArray([64000,1,"切"]),_qArray([64001,1,"度"]),_qArray([64002,1,"拓"]),_qArray([64003,1,"糖"]),_qArray([64004,1,"宅"]),_qArray([64005,1,"洞"]),_qArray([64006,1,"暴"]),_qArray([64007,1,"輻"]),_qArray([64008,1,"行"]),_qArray([64009,1,"降"]),_qArray([64010,1,"見"]),_qArray([64011,1,"廓"]),_qArray([64012,1,"兀"]),_qArray([64013,1,"嗀"]),_qArray([_qArray([64014,64015]),2]),_qArray([64016,1,"塚"]),_qArray([64017,2]),_qArray([64018,1,"晴"]),_qArray([_qArray([64019,64020]),2]),_qArray([64021,1,"凞"]),_qArray([64022,1,"猪"]),_qArray([64023,1,"益"]),_qArray([64024,1,"礼"]),_qArray([64025,1,"神"]),_qArray([64026,1,"祥"]),_qArray([64027,1,"福"]),_qArray([64028,1,"靖"]),_qArray([64029,1,"精"]),_qArray([64030,1,"羽"]),_qArray([64031,2]),_qArray([64032,1,"蘒"]),_qArray([64033,2]),_qArray([64034,1,"諸"]),_qArray([_qArray([64035,64036]),2]),_qArray([64037,1,"逸"]),_qArray([64038,1,"都"]),_qArray([_qArray([64039,64041]),2]),_qArray([64042,1,"飯"]),_qArray([64043,1,"飼"]),_qArray([64044,1,"館"]),_qArray([64045,1,"鶴"]),_qArray([64046,1,"郞"]),_qArray([64047,1,"隷"]),_qArray([64048,1,"侮"]),_qArray([64049,1,"僧"]),_qArray([64050,1,"免"]),_qArray([64051,1,"勉"]),_qArray([64052,1,"勤"]),_qArray([64053,1,"卑"]),_qArray([64054,1,"喝"]),_qArray([64055,1,"嘆"]),_qArray([64056,1,"器"]),_qArray([64057,1,"塀"]),_qArray([64058,1,"墨"]),_qArray([64059,1,"層"]),_qArray([64060,1,"屮"]),_qArray([64061,1,"悔"]),_qArray([64062,1,"慨"]),_qArray([64063,1,"憎"]),_qArray([64064,1,"懲"]),_qArray([64065,1,"敏"]),_qArray([64066,1,"既"]),_qArray([64067,1,"暑"]),_qArray([64068,1,"梅"]),_qArray([64069,1,"海"]),_qArray([64070,1,"渚"]),_qArray([64071,1,"漢"]),_qArray([64072,1,"煮"]),_qArray([64073,1,"爫"]),_qArray([64074,1,"琢"]),_qArray([64075,1,"碑"]),_qArray([64076,1,"社"]),_qArray([64077,1,"祉"]),_qArray([64078,1,"祈"]),_qArray([64079,1,"祐"]),_qArray([64080,1,"祖"]),_qArray([64081,1,"祝"]),_qArray([64082,1,"禍"]),_qArray([64083,1,"禎"]),_qArray([64084,1,"穀"]),_qArray([64085,1,"突"]),_qArray([64086,1,"節"]),_qArray([64087,1,"練"]),_qArray([64088,1,"縉"]),_qArray([64089,1,"繁"]),_qArray([64090,1,"署"]),_qArray([64091,1,"者"]),_qArray([64092,1,"臭"]),_qArray([_qArray([64093,64094]),1,"艹"]),_qArray([64095,1,"著"]),_qArray([64096,1,"褐"]),_qArray([64097,1,"視"]),_qArray([64098,1,"謁"]),_qArray([64099,1,"謹"]),_qArray([64100,1,"賓"]),_qArray([64101,1,"贈"]),_qArray([64102,1,"辶"]),_qArray([64103,1,"逸"]),_qArray([64104,1,"難"]),_qArray([64105,1,"響"]),_qArray([64106,1,"頻"]),_qArray([64107,1,"恵"]),_qArray([64108,1,"𤋮"]),_qArray([64109,1,"舘"]),_qArray([_qArray([64110,64111]),3]),_qArray([64112,1,"並"]),_qArray([64113,1,"况"]),_qArray([64114,1,"全"]),_qArray([64115,1,"侀"]),_qArray([64116,1,"充"]),_qArray([64117,1,"冀"]),_qArray([64118,1,"勇"]),_qArray([64119,1,"勺"]),_qArray([64120,1,"喝"]),_qArray([64121,1,"啕"]),_qArray([64122,1,"喙"]),_qArray([64123,1,"嗢"]),_qArray([64124,1,"塚"]),_qArray([64125,1,"墳"]),_qArray([64126,1,"奄"]),_qArray([64127,1,"奔"]),_qArray([64128,1,"婢"]),_qArray([64129,1,"嬨"]),_qArray([64130,1,"廒"]),_qArray([64131,1,"廙"]),_qArray([64132,1,"彩"]),_qArray([64133,1,"徭"]),_qArray([64134,1,"惘"]),_qArray([64135,1,"慎"]),_qArray([64136,1,"愈"]),_qArray([64137,1,"憎"]),_qArray([64138,1,"慠"]),_qArray([64139,1,"懲"]),_qArray([64140,1,"戴"]),_qArray([64141,1,"揄"]),_qArray([64142,1,"搜"]),_qArray([64143,1,"摒"]),_qArray([64144,1,"敖"]),_qArray([64145,1,"晴"]),_qArray([64146,1,"朗"]),_qArray([64147,1,"望"]),_qArray([64148,1,"杖"]),_qArray([64149,1,"歹"]),_qArray([64150,1,"殺"]),_qArray([64151,1,"流"]),_qArray([64152,1,"滛"]),_qArray([64153,1,"滋"]),_qArray([64154,1,"漢"]),_qArray([64155,1,"瀞"]),_qArray([64156,1,"煮"]),_qArray([64157,1,"瞧"]),_qArray([64158,1,"爵"]),_qArray([64159,1,"犯"]),_qArray([64160,1,"猪"]),_qArray([64161,1,"瑱"]),_qArray([64162,1,"甆"]),_qArray([64163,1,"画"]),_qArray([64164,1,"瘝"]),_qArray([64165,1,"瘟"]),_qArray([64166,1,"益"]),_qArray([64167,1,"盛"]),_qArray([64168,1,"直"]),_qArray([64169,1,"睊"]),_qArray([64170,1,"着"]),_qArray([64171,1,"磌"]),_qArray([64172,1,"窱"]),_qArray([64173,1,"節"]),_qArray([64174,1,"类"]),_qArray([64175,1,"絛"]),_qArray([64176,1,"練"]),_qArray([64177,1,"缾"]),_qArray([64178,1,"者"]),_qArray([64179,1,"荒"]),_qArray([64180,1,"華"]),_qArray([64181,1,"蝹"]),_qArray([64182,1,"襁"]),_qArray([64183,1,"覆"]),_qArray([64184,1,"視"]),_qArray([64185,1,"調"]),_qArray([64186,1,"諸"]),_qArray([64187,1,"請"]),_qArray([64188,1,"謁"]),_qArray([64189,1,"諾"]),_qArray([64190,1,"諭"]),_qArray([64191,1,"謹"]),_qArray([64192,1,"變"]),_qArray([64193,1,"贈"]),_qArray([64194,1,"輸"]),_qArray([64195,1,"遲"]),_qArray([64196,1,"醙"]),_qArray([64197,1,"鉶"]),_qArray([64198,1,"陼"]),_qArray([64199,1,"難"]),_qArray([64200,1,"靖"]),_qArray([64201,1,"韛"]),_qArray([64202,1,"響"]),_qArray([64203,1,"頋"]),_qArray([64204,1,"頻"]),_qArray([64205,1,"鬒"]),_qArray([64206,1,"龜"]),_qArray([64207,1,"𢡊"]),_qArray([64208,1,"𢡄"]),_qArray([64209,1,"𣏕"]),_qArray([64210,1,"㮝"]),_qArray([64211,1,"䀘"]),_qArray([64212,1,"䀹"]),_qArray([64213,1,"𥉉"]),_qArray([64214,1,"𥳐"]),_qArray([64215,1,"𧻓"]),_qArray([64216,1,"齃"]),_qArray([64217,1,"龎"]),_qArray([_qArray([64218,64255]),3]),_qArray([64256,1,"ff"]),_qArray([64257,1,"fi"]),_qArray([64258,1,"fl"]),_qArray([64259,1,"ffi"]),_qArray([64260,1,"ffl"]),_qArray([_qArray([64261,64262]),1,"st"]),_qArray([_qArray([64263,64274]),3]),_qArray([64275,1,"մն"]),_qArray([64276,1,"մե"]),_qArray([64277,1,"մի"]),_qArray([64278,1,"վն"]),_qArray([64279,1,"մխ"]),_qArray([_qArray([64280,64284]),3]),_qArray([64285,1,"יִ"]),_qArray([64286,2]),_qArray([64287,1,"ײַ"]),_qArray([64288,1,"ע"]),_qArray([64289,1,"א"]),_qArray([64290,1,"ד"]),_qArray([64291,1,"ה"]),_qArray([64292,1,"כ"]),_qArray([64293,1,"ל"]),_qArray([64294,1,"ם"]),_qArray([64295,1,"ר"]),_qArray([64296,1,"ת"]),_qArray([64297,1,"+"]),_qArray([64298,1,"שׁ"]),_qArray([64299,1,"שׂ"]),_qArray([64300,1,"שּׁ"]),_qArray([64301,1,"שּׂ"]),_qArray([64302,1,"אַ"]),_qArray([64303,1,"אָ"]),_qArray([64304,1,"אּ"]),_qArray([64305,1,"בּ"]),_qArray([64306,1,"גּ"]),_qArray([64307,1,"דּ"]),_qArray([64308,1,"הּ"]),_qArray([64309,1,"וּ"]),_qArray([64310,1,"זּ"]),_qArray([64311,3]),_qArray([64312,1,"טּ"]),_qArray([64313,1,"יּ"]),_qArray([64314,1,"ךּ"]),_qArray([64315,1,"כּ"]),_qArray([64316,1,"לּ"]),_qArray([64317,3]),_qArray([64318,1,"מּ"]),_qArray([64319,3]),_qArray([64320,1,"נּ"]),_qArray([64321,1,"סּ"]),_qArray([64322,3]),_qArray([64323,1,"ףּ"]),_qArray([64324,1,"פּ"]),_qArray([64325,3]),_qArray([64326,1,"צּ"]),_qArray([64327,1,"קּ"]),_qArray([64328,1,"רּ"]),_qArray([64329,1,"שּ"]),_qArray([64330,1,"תּ"]),_qArray([64331,1,"וֹ"]),_qArray([64332,1,"בֿ"]),_qArray([64333,1,"כֿ"]),_qArray([64334,1,"פֿ"]),_qArray([64335,1,"אל"]),_qArray([_qArray([64336,64337]),1,"ٱ"]),_qArray([_qArray([64338,64341]),1,"ٻ"]),_qArray([_qArray([64342,64345]),1,"پ"]),_qArray([_qArray([64346,64349]),1,"ڀ"]),_qArray([_qArray([64350,64353]),1,"ٺ"]),_qArray([_qArray([64354,64357]),1,"ٿ"]),_qArray([_qArray([64358,64361]),1,"ٹ"]),_qArray([_qArray([64362,64365]),1,"ڤ"]),_qArray([_qArray([64366,64369]),1,"ڦ"]),_qArray([_qArray([64370,64373]),1,"ڄ"]),_qArray([_qArray([64374,64377]),1,"ڃ"]),_qArray([_qArray([64378,64381]),1,"چ"]),_qArray([_qArray([64382,64385]),1,"ڇ"]),_qArray([_qArray([64386,64387]),1,"ڍ"]),_qArray([_qArray([64388,64389]),1,"ڌ"]),_qArray([_qArray([64390,64391]),1,"ڎ"]),_qArray([_qArray([64392,64393]),1,"ڈ"]),_qArray([_qArray([64394,64395]),1,"ژ"]),_qArray([_qArray([64396,64397]),1,"ڑ"]),_qArray([_qArray([64398,64401]),1,"ک"]),_qArray([_qArray([64402,64405]),1,"گ"]),_qArray([_qArray([64406,64409]),1,"ڳ"]),_qArray([_qArray([64410,64413]),1,"ڱ"]),_qArray([_qArray([64414,64415]),1,"ں"]),_qArray([_qArray([64416,64419]),1,"ڻ"]),_qArray([_qArray([64420,64421]),1,"ۀ"]),_qArray([_qArray([64422,64425]),1,"ہ"]),_qArray([_qArray([64426,64429]),1,"ھ"]),_qArray([_qArray([64430,64431]),1,"ے"]),_qArray([_qArray([64432,64433]),1,"ۓ"]),_qArray([_qArray([64434,64449]),2]),_qArray([64450,2]),_qArray([_qArray([64451,64466]),2]),_qArray([_qArray([64467,64470]),1,"ڭ"]),_qArray([_qArray([64471,64472]),1,"ۇ"]),_qArray([_qArray([64473,64474]),1,"ۆ"]),_qArray([_qArray([64475,64476]),1,"ۈ"]),_qArray([64477,1,"ۇٴ"]),_qArray([_qArray([64478,64479]),1,"ۋ"]),_qArray([_qArray([64480,64481]),1,"ۅ"]),_qArray([_qArray([64482,64483]),1,"ۉ"]),_qArray([_qArray([64484,64487]),1,"ې"]),_qArray([_qArray([64488,64489]),1,"ى"]),_qArray([_qArray([64490,64491]),1,"ئا"]),_qArray([_qArray([64492,64493]),1,"ئە"]),_qArray([_qArray([64494,64495]),1,"ئو"]),_qArray([_qArray([64496,64497]),1,"ئۇ"]),_qArray([_qArray([64498,64499]),1,"ئۆ"]),_qArray([_qArray([64500,64501]),1,"ئۈ"]),_qArray([_qArray([64502,64504]),1,"ئې"]),_qArray([_qArray([64505,64507]),1,"ئى"]),_qArray([_qArray([64508,64511]),1,"ی"]),_qArray([64512,1,"ئج"]),_qArray([64513,1,"ئح"]),_qArray([64514,1,"ئم"]),_qArray([64515,1,"ئى"]),_qArray([64516,1,"ئي"]),_qArray([64517,1,"بج"]),_qArray([64518,1,"بح"]),_qArray([64519,1,"بخ"]),_qArray([64520,1,"بم"]),_qArray([64521,1,"بى"]),_qArray([64522,1,"بي"]),_qArray([64523,1,"تج"]),_qArray([64524,1,"تح"]),_qArray([64525,1,"تخ"]),_qArray([64526,1,"تم"]),_qArray([64527,1,"تى"]),_qArray([64528,1,"تي"]),_qArray([64529,1,"ثج"]),_qArray([64530,1,"ثم"]),_qArray([64531,1,"ثى"]),_qArray([64532,1,"ثي"]),_qArray([64533,1,"جح"]),_qArray([64534,1,"جم"]),_qArray([64535,1,"حج"]),_qArray([64536,1,"حم"]),_qArray([64537,1,"خج"]),_qArray([64538,1,"خح"]),_qArray([64539,1,"خم"]),_qArray([64540,1,"سج"]),_qArray([64541,1,"سح"]),_qArray([64542,1,"سخ"]),_qArray([64543,1,"سم"]),_qArray([64544,1,"صح"]),_qArray([64545,1,"صم"]),_qArray([64546,1,"ضج"]),_qArray([64547,1,"ضح"]),_qArray([64548,1,"ضخ"]),_qArray([64549,1,"ضم"]),_qArray([64550,1,"طح"]),_qArray([64551,1,"طم"]),_qArray([64552,1,"ظم"]),_qArray([64553,1,"عج"]),_qArray([64554,1,"عم"]),_qArray([64555,1,"غج"]),_qArray([64556,1,"غم"]),_qArray([64557,1,"فج"]),_qArray([64558,1,"فح"]),_qArray([64559,1,"فخ"]),_qArray([64560,1,"فم"]),_qArray([64561,1,"فى"]),_qArray([64562,1,"في"]),_qArray([64563,1,"قح"]),_qArray([64564,1,"قم"]),_qArray([64565,1,"قى"]),_qArray([64566,1,"قي"]),_qArray([64567,1,"كا"]),_qArray([64568,1,"كج"]),_qArray([64569,1,"كح"]),_qArray([64570,1,"كخ"]),_qArray([64571,1,"كل"]),_qArray([64572,1,"كم"]),_qArray([64573,1,"كى"]),_qArray([64574,1,"كي"]),_qArray([64575,1,"لج"]),_qArray([64576,1,"لح"]),_qArray([64577,1,"لخ"]),_qArray([64578,1,"لم"]),_qArray([64579,1,"لى"]),_qArray([64580,1,"لي"]),_qArray([64581,1,"مج"]),_qArray([64582,1,"مح"]),_qArray([64583,1,"مخ"]),_qArray([64584,1,"مم"]),_qArray([64585,1,"مى"]),_qArray([64586,1,"مي"]),_qArray([64587,1,"نج"]),_qArray([64588,1,"نح"]),_qArray([64589,1,"نخ"]),_qArray([64590,1,"نم"]),_qArray([64591,1,"نى"]),_qArray([64592,1,"ني"]),_qArray([64593,1,"هج"]),_qArray([64594,1,"هم"]),_qArray([64595,1,"هى"]),_qArray([64596,1,"هي"]),_qArray([64597,1,"يج"]),_qArray([64598,1,"يح"]),_qArray([64599,1,"يخ"]),_qArray([64600,1,"يم"]),_qArray([64601,1,"يى"]),_qArray([64602,1,"يي"]),_qArray([64603,1,"ذٰ"]),_qArray([64604,1,"رٰ"]),_qArray([64605,1,"ىٰ"]),_qArray([64606,1," ٌّ"]),_qArray([64607,1," ٍّ"]),_qArray([64608,1," َّ"]),_qArray([64609,1," ُّ"]),_qArray([64610,1," ِّ"]),_qArray([64611,1," ّٰ"]),_qArray([64612,1,"ئر"]),_qArray([64613,1,"ئز"]),_qArray([64614,1,"ئم"]),_qArray([64615,1,"ئن"]),_qArray([64616,1,"ئى"]),_qArray([64617,1,"ئي"]),_qArray([64618,1,"بر"]),_qArray([64619,1,"بز"]),_qArray([64620,1,"بم"]),_qArray([64621,1,"بن"]),_qArray([64622,1,"بى"]),_qArray([64623,1,"بي"]),_qArray([64624,1,"تر"]),_qArray([64625,1,"تز"]),_qArray([64626,1,"تم"]),_qArray([64627,1,"تن"]),_qArray([64628,1,"تى"]),_qArray([64629,1,"تي"]),_qArray([64630,1,"ثر"]),_qArray([64631,1,"ثز"]),_qArray([64632,1,"ثم"]),_qArray([64633,1,"ثن"]),_qArray([64634,1,"ثى"]),_qArray([64635,1,"ثي"]),_qArray([64636,1,"فى"]),_qArray([64637,1,"في"]),_qArray([64638,1,"قى"]),_qArray([64639,1,"قي"]),_qArray([64640,1,"كا"]),_qArray([64641,1,"كل"]),_qArray([64642,1,"كم"]),_qArray([64643,1,"كى"]),_qArray([64644,1,"كي"]),_qArray([64645,1,"لم"]),_qArray([64646,1,"لى"]),_qArray([64647,1,"لي"]),_qArray([64648,1,"ما"]),_qArray([64649,1,"مم"]),_qArray([64650,1,"نر"]),_qArray([64651,1,"نز"]),_qArray([64652,1,"نم"]),_qArray([64653,1,"نن"]),_qArray([64654,1,"نى"]),_qArray([64655,1,"ني"]),_qArray([64656,1,"ىٰ"]),_qArray([64657,1,"ير"]),_qArray([64658,1,"يز"]),_qArray([64659,1,"يم"]),_qArray([64660,1,"ين"]),_qArray([64661,1,"يى"]),_qArray([64662,1,"يي"]),_qArray([64663,1,"ئج"]),_qArray([64664,1,"ئح"]),_qArray([64665,1,"ئخ"]),_qArray([64666,1,"ئم"]),_qArray([64667,1,"ئه"]),_qArray([64668,1,"بج"]),_qArray([64669,1,"بح"]),_qArray([64670,1,"بخ"]),_qArray([64671,1,"بم"]),_qArray([64672,1,"به"]),_qArray([64673,1,"تج"]),_qArray([64674,1,"تح"]),_qArray([64675,1,"تخ"]),_qArray([64676,1,"تم"]),_qArray([64677,1,"ته"]),_qArray([64678,1,"ثم"]),_qArray([64679,1,"جح"]),_qArray([64680,1,"جم"]),_qArray([64681,1,"حج"]),_qArray([64682,1,"حم"]),_qArray([64683,1,"خج"]),_qArray([64684,1,"خم"]),_qArray([64685,1,"سج"]),_qArray([64686,1,"سح"]),_qArray([64687,1,"سخ"]),_qArray([64688,1,"سم"]),_qArray([64689,1,"صح"]),_qArray([64690,1,"صخ"]),_qArray([64691,1,"صم"]),_qArray([64692,1,"ضج"]),_qArray([64693,1,"ضح"]),_qArray([64694,1,"ضخ"]),_qArray([64695,1,"ضم"]),_qArray([64696,1,"طح"]),_qArray([64697,1,"ظم"]),_qArray([64698,1,"عج"]),_qArray([64699,1,"عم"]),_qArray([64700,1,"غج"]),_qArray([64701,1,"غم"]),_qArray([64702,1,"فج"]),_qArray([64703,1,"فح"]),_qArray([64704,1,"فخ"]),_qArray([64705,1,"فم"]),_qArray([64706,1,"قح"]),_qArray([64707,1,"قم"]),_qArray([64708,1,"كج"]),_qArray([64709,1,"كح"]),_qArray([64710,1,"كخ"]),_qArray([64711,1,"كل"]),_qArray([64712,1,"كم"]),_qArray([64713,1,"لج"]),_qArray([64714,1,"لح"]),_qArray([64715,1,"لخ"]),_qArray([64716,1,"لم"]),_qArray([64717,1,"له"]),_qArray([64718,1,"مج"]),_qArray([64719,1,"مح"]),_qArray([64720,1,"مخ"]),_qArray([64721,1,"مم"]),_qArray([64722,1,"نج"]),_qArray([64723,1,"نح"]),_qArray([64724,1,"نخ"]),_qArray([64725,1,"نم"]),_qArray([64726,1,"نه"]),_qArray([64727,1,"هج"]),_qArray([64728,1,"هم"]),_qArray([64729,1,"هٰ"]),_qArray([64730,1,"يج"]),_qArray([64731,1,"يح"]),_qArray([64732,1,"يخ"]),_qArray([64733,1,"يم"]),_qArray([64734,1,"يه"]),_qArray([64735,1,"ئم"]),_qArray([64736,1,"ئه"]),_qArray([64737,1,"بم"]),_qArray([64738,1,"به"]),_qArray([64739,1,"تم"]),_qArray([64740,1,"ته"]),_qArray([64741,1,"ثم"]),_qArray([64742,1,"ثه"]),_qArray([64743,1,"سم"]),_qArray([64744,1,"سه"]),_qArray([64745,1,"شم"]),_qArray([64746,1,"شه"]),_qArray([64747,1,"كل"]),_qArray([64748,1,"كم"]),_qArray([64749,1,"لم"]),_qArray([64750,1,"نم"]),_qArray([64751,1,"نه"]),_qArray([64752,1,"يم"]),_qArray([64753,1,"يه"]),_qArray([64754,1,"ـَّ"]),_qArray([64755,1,"ـُّ"]),_qArray([64756,1,"ـِّ"]),_qArray([64757,1,"طى"]),_qArray([64758,1,"طي"]),_qArray([64759,1,"عى"]),_qArray([64760,1,"عي"]),_qArray([64761,1,"غى"]),_qArray([64762,1,"غي"]),_qArray([64763,1,"سى"]),_qArray([64764,1,"سي"]),_qArray([64765,1,"شى"]),_qArray([64766,1,"شي"]),_qArray([64767,1,"حى"]),_qArray([64768,1,"حي"]),_qArray([64769,1,"جى"]),_qArray([64770,1,"جي"]),_qArray([64771,1,"خى"]),_qArray([64772,1,"خي"]),_qArray([64773,1,"صى"]),_qArray([64774,1,"صي"]),_qArray([64775,1,"ضى"]),_qArray([64776,1,"ضي"]),_qArray([64777,1,"شج"]),_qArray([64778,1,"شح"]),_qArray([64779,1,"شخ"]),_qArray([64780,1,"شم"]),_qArray([64781,1,"شر"]),_qArray([64782,1,"سر"]),_qArray([64783,1,"صر"]),_qArray([64784,1,"ضر"]),_qArray([64785,1,"طى"]),_qArray([64786,1,"طي"]),_qArray([64787,1,"عى"]),_qArray([64788,1,"عي"]),_qArray([64789,1,"غى"]),_qArray([64790,1,"غي"]),_qArray([64791,1,"سى"]),_qArray([64792,1,"سي"]),_qArray([64793,1,"شى"]),_qArray([64794,1,"شي"]),_qArray([64795,1,"حى"]),_qArray([64796,1,"حي"]),_qArray([64797,1,"جى"]),_qArray([64798,1,"جي"]),_qArray([64799,1,"خى"]),_qArray([64800,1,"خي"]),_qArray([64801,1,"صى"]),_qArray([64802,1,"صي"]),_qArray([64803,1,"ضى"]),_qArray([64804,1,"ضي"]),_qArray([64805,1,"شج"]),_qArray([64806,1,"شح"]),_qArray([64807,1,"شخ"]),_qArray([64808,1,"شم"]),_qArray([64809,1,"شر"]),_qArray([64810,1,"سر"]),_qArray([64811,1,"صر"]),_qArray([64812,1,"ضر"]),_qArray([64813,1,"شج"]),_qArray([64814,1,"شح"]),_qArray([64815,1,"شخ"]),_qArray([64816,1,"شم"]),_qArray([64817,1,"سه"]),_qArray([64818,1,"شه"]),_qArray([64819,1,"طم"]),_qArray([64820,1,"سج"]),_qArray([64821,1,"سح"]),_qArray([64822,1,"سخ"]),_qArray([64823,1,"شج"]),_qArray([64824,1,"شح"]),_qArray([64825,1,"شخ"]),_qArray([64826,1,"طم"]),_qArray([64827,1,"ظم"]),_qArray([_qArray([64828,64829]),1,"اً"]),_qArray([_qArray([64830,64831]),2]),_qArray([_qArray([64832,64847]),2]),_qArray([64848,1,"تجم"]),_qArray([_qArray([64849,64850]),1,"تحج"]),_qArray([64851,1,"تحم"]),_qArray([64852,1,"تخم"]),_qArray([64853,1,"تمج"]),_qArray([64854,1,"تمح"]),_qArray([64855,1,"تمخ"]),_qArray([_qArray([64856,64857]),1,"جمح"]),_qArray([64858,1,"حمي"]),_qArray([64859,1,"حمى"]),_qArray([64860,1,"سحج"]),_qArray([64861,1,"سجح"]),_qArray([64862,1,"سجى"]),_qArray([_qArray([64863,64864]),1,"سمح"]),_qArray([64865,1,"سمج"]),_qArray([_qArray([64866,64867]),1,"سمم"]),_qArray([_qArray([64868,64869]),1,"صحح"]),_qArray([64870,1,"صمم"]),_qArray([_qArray([64871,64872]),1,"شحم"]),_qArray([64873,1,"شجي"]),_qArray([_qArray([64874,64875]),1,"شمخ"]),_qArray([_qArray([64876,64877]),1,"شمم"]),_qArray([64878,1,"ضحى"]),_qArray([_qArray([64879,64880]),1,"ضخم"]),_qArray([_qArray([64881,64882]),1,"طمح"]),_qArray([64883,1,"طمم"]),_qArray([64884,1,"طمي"]),_qArray([64885,1,"عجم"]),_qArray([_qArray([64886,64887]),1,"عمم"]),_qArray([64888,1,"عمى"]),_qArray([64889,1,"غمم"]),_qArray([64890,1,"غمي"]),_qArray([64891,1,"غمى"]),_qArray([_qArray([64892,64893]),1,"فخم"]),_qArray([64894,1,"قمح"]),_qArray([64895,1,"قمم"]),_qArray([64896,1,"لحم"]),_qArray([64897,1,"لحي"]),_qArray([64898,1,"لحى"]),_qArray([_qArray([64899,64900]),1,"لجج"]),_qArray([_qArray([64901,64902]),1,"لخم"]),_qArray([_qArray([64903,64904]),1,"لمح"]),_qArray([64905,1,"محج"]),_qArray([64906,1,"محم"]),_qArray([64907,1,"محي"]),_qArray([64908,1,"مجح"]),_qArray([64909,1,"مجم"]),_qArray([64910,1,"مخج"]),_qArray([64911,1,"مخم"]),_qArray([_qArray([64912,64913]),2]),_qArray([64914,1,"مجخ"]),_qArray([64915,1,"همج"]),_qArray([64916,1,"همم"]),_qArray([64917,1,"نحم"]),_qArray([64918,1,"نحى"]),_qArray([_qArray([64919,64920]),1,"نجم"]),_qArray([64921,1,"نجى"]),_qArray([64922,1,"نمي"]),_qArray([64923,1,"نمى"]),_qArray([_qArray([64924,64925]),1,"يمم"]),_qArray([64926,1,"بخي"]),_qArray([64927,1,"تجي"]),_qArray([64928,1,"تجى"]),_qArray([64929,1,"تخي"]),_qArray([64930,1,"تخى"]),_qArray([64931,1,"تمي"]),_qArray([64932,1,"تمى"]),_qArray([64933,1,"جمي"]),_qArray([64934,1,"جحى"]),_qArray([64935,1,"جمى"]),_qArray([64936,1,"سخى"]),_qArray([64937,1,"صحي"]),_qArray([64938,1,"شحي"]),_qArray([64939,1,"ضحي"]),_qArray([64940,1,"لجي"]),_qArray([64941,1,"لمي"]),_qArray([64942,1,"يحي"]),_qArray([64943,1,"يجي"]),_qArray([64944,1,"يمي"]),_qArray([64945,1,"ممي"]),_qArray([64946,1,"قمي"]),_qArray([64947,1,"نحي"]),_qArray([64948,1,"قمح"]),_qArray([64949,1,"لحم"]),_qArray([64950,1,"عمي"]),_qArray([64951,1,"كمي"]),_qArray([64952,1,"نجح"]),_qArray([64953,1,"مخي"]),_qArray([64954,1,"لجم"]),_qArray([64955,1,"كمم"]),_qArray([64956,1,"لجم"]),_qArray([64957,1,"نجح"]),_qArray([64958,1,"جحي"]),_qArray([64959,1,"حجي"]),_qArray([64960,1,"مجي"]),_qArray([64961,1,"فمي"]),_qArray([64962,1,"بحي"]),_qArray([64963,1,"كمم"]),_qArray([64964,1,"عجم"]),_qArray([64965,1,"صمم"]),_qArray([64966,1,"سخي"]),_qArray([64967,1,"نجي"]),_qArray([_qArray([64968,64974]),2]),_qArray([64975,2]),_qArray([_qArray([64976,65007]),3]),_qArray([65008,1,"صلے"]),_qArray([65009,1,"قلے"]),_qArray([65010,1,"الله"]),_qArray([65011,1,"اكبر"]),_qArray([65012,1,"محمد"]),_qArray([65013,1,"صلعم"]),_qArray([65014,1,"رسول"]),_qArray([65015,1,"عليه"]),_qArray([65016,1,"وسلم"]),_qArray([65017,1,"صلى"]),_qArray([65018,1,"صلى الله عليه وسلم"]),_qArray([65019,1,"جل جلاله"]),_qArray([65020,1,"ریال"]),_qArray([65021,2]),_qArray([_qArray([65022,65023]),2]),_qArray([_qArray([65024,65039]),7]),_qArray([65040,1,","]),_qArray([65041,1,"、"]),_qArray([65042,3]),_qArray([65043,1,":"]),_qArray([65044,1,";"]),_qArray([65045,1,"!"]),_qArray([65046,1,"?"]),_qArray([65047,1,"〖"]),_qArray([65048,1,"〗"]),_qArray([65049,3]),_qArray([_qArray([65050,65055]),3]),_qArray([_qArray([65056,65059]),2]),_qArray([_qArray([65060,65062]),2]),_qArray([_qArray([65063,65069]),2]),_qArray([_qArray([65070,65071]),2]),_qArray([65072,3]),_qArray([65073,1,"—"]),_qArray([65074,1,"–"]),_qArray([_qArray([65075,65076]),1,"_"]),_qArray([65077,1,"("]),_qArray([65078,1,")"]),_qArray([65079,1,"{"]),_qArray([65080,1,"}"]),_qArray([65081,1,"〔"]),_qArray([65082,1,"〕"]),_qArray([65083,1,"【"]),_qArray([65084,1,"】"]),_qArray([65085,1,"《"]),_qArray([65086,1,"》"]),_qArray([65087,1,"〈"]),_qArray([65088,1,"〉"]),_qArray([65089,1,"「"]),_qArray([65090,1,"」"]),_qArray([65091,1,"『"]),_qArray([65092,1,"』"]),_qArray([_qArray([65093,65094]),2]),_qArray([65095,1,"["]),_qArray([65096,1,"]"]),_qArray([_qArray([65097,65100]),1," ̅"]),_qArray([_qArray([65101,65103]),1,"_"]),_qArray([65104,1,","]),_qArray([65105,1,"、"]),_qArray([65106,3]),_qArray([65107,3]),_qArray([65108,1,";"]),_qArray([65109,1,":"]),_qArray([65110,1,"?"]),_qArray([65111,1,"!"]),_qArray([65112,1,"—"]),_qArray([65113,1,"("]),_qArray([65114,1,")"]),_qArray([65115,1,"{"]),_qArray([65116,1,"}"]),_qArray([65117,1,"〔"]),_qArray([65118,1,"〕"]),_qArray([65119,1,"#"]),_qArray([65120,1,"&"]),_qArray([65121,1,"*"]),_qArray([65122,1,"+"]),_qArray([65123,1,"-"]),_qArray([65124,1,"<"]),_qArray([65125,1,">"]),_qArray([65126,1,"="]),_qArray([65127,3]),_qArray([65128,1,"\\"]),_qArray([65129,1,"$"]),_qArray([65130,1,"%"]),_qArray([65131,1,"@"]),_qArray([_qArray([65132,65135]),3]),_qArray([65136,1," ً"]),_qArray([65137,1,"ـً"]),_qArray([65138,1," ٌ"]),_qArray([65139,2]),_qArray([65140,1," ٍ"]),_qArray([65141,3]),_qArray([65142,1," َ"]),_qArray([65143,1,"ـَ"]),_qArray([65144,1," ُ"]),_qArray([65145,1,"ـُ"]),_qArray([65146,1," ِ"]),_qArray([65147,1,"ـِ"]),_qArray([65148,1," ّ"]),_qArray([65149,1,"ـّ"]),_qArray([65150,1," ْ"]),_qArray([65151,1,"ـْ"]),_qArray([65152,1,"ء"]),_qArray([_qArray([65153,65154]),1,"آ"]),_qArray([_qArray([65155,65156]),1,"أ"]),_qArray([_qArray([65157,65158]),1,"ؤ"]),_qArray([_qArray([65159,65160]),1,"إ"]),_qArray([_qArray([65161,65164]),1,"ئ"]),_qArray([_qArray([65165,65166]),1,"ا"]),_qArray([_qArray([65167,65170]),1,"ب"]),_qArray([_qArray([65171,65172]),1,"ة"]),_qArray([_qArray([65173,65176]),1,"ت"]),_qArray([_qArray([65177,65180]),1,"ث"]),_qArray([_qArray([65181,65184]),1,"ج"]),_qArray([_qArray([65185,65188]),1,"ح"]),_qArray([_qArray([65189,65192]),1,"خ"]),_qArray([_qArray([65193,65194]),1,"د"]),_qArray([_qArray([65195,65196]),1,"ذ"]),_qArray([_qArray([65197,65198]),1,"ر"]),_qArray([_qArray([65199,65200]),1,"ز"]),_qArray([_qArray([65201,65204]),1,"س"]),_qArray([_qArray([65205,65208]),1,"ش"]),_qArray([_qArray([65209,65212]),1,"ص"]),_qArray([_qArray([65213,65216]),1,"ض"]),_qArray([_qArray([65217,65220]),1,"ط"]),_qArray([_qArray([65221,65224]),1,"ظ"]),_qArray([_qArray([65225,65228]),1,"ع"]),_qArray([_qArray([65229,65232]),1,"غ"]),_qArray([_qArray([65233,65236]),1,"ف"]),_qArray([_qArray([65237,65240]),1,"ق"]),_qArray([_qArray([65241,65244]),1,"ك"]),_qArray([_qArray([65245,65248]),1,"ل"]),_qArray([_qArray([65249,65252]),1,"م"]),_qArray([_qArray([65253,65256]),1,"ن"]),_qArray([_qArray([65257,65260]),1,"ه"]),_qArray([_qArray([65261,65262]),1,"و"]),_qArray([_qArray([65263,65264]),1,"ى"]),_qArray([_qArray([65265,65268]),1,"ي"]),_qArray([_qArray([65269,65270]),1,"لآ"]),_qArray([_qArray([65271,65272]),1,"لأ"]),_qArray([_qArray([65273,65274]),1,"لإ"]),_qArray([_qArray([65275,65276]),1,"لا"]),_qArray([_qArray([65277,65278]),3]),_qArray([65279,7]),_qArray([65280,3]),_qArray([65281,1,"!"]),_qArray([65282,1,"\""]),_qArray([65283,1,"#"]),_qArray([65284,1,"$"]),_qArray([65285,1,"%"]),_qArray([65286,1,"&"]),_qArray([65287,1,"'"]),_qArray([65288,1,"("]),_qArray([65289,1,")"]),_qArray([65290,1,"*"]),_qArray([65291,1,"+"]),_qArray([65292,1,","]),_qArray([65293,1,"-"]),_qArray([65294,1,"."]),_qArray([65295,1,"/"]),_qArray([65296,1,"0"]),_qArray([65297,1,"1"]),_qArray([65298,1,"2"]),_qArray([65299,1,"3"]),_qArray([65300,1,"4"]),_qArray([65301,1,"5"]),_qArray([65302,1,"6"]),_qArray([65303,1,"7"]),_qArray([65304,1,"8"]),_qArray([65305,1,"9"]),_qArray([65306,1,":"]),_qArray([65307,1,";"]),_qArray([65308,1,"<"]),_qArray([65309,1,"="]),_qArray([65310,1,">"]),_qArray([65311,1,"?"]),_qArray([65312,1,"@"]),_qArray([65313,1,"a"]),_qArray([65314,1,"b"]),_qArray([65315,1,"c"]),_qArray([65316,1,"d"]),_qArray([65317,1,"e"]),_qArray([65318,1,"f"]),_qArray([65319,1,"g"]),_qArray([65320,1,"h"]),_qArray([65321,1,"i"]),_qArray([65322,1,"j"]),_qArray([65323,1,"k"]),_qArray([65324,1,"l"]),_qArray([65325,1,"m"]),_qArray([65326,1,"n"]),_qArray([65327,1,"o"]),_qArray([65328,1,"p"]),_qArray([65329,1,"q"]),_qArray([65330,1,"r"]),_qArray([65331,1,"s"]),_qArray([65332,1,"t"]),_qArray([65333,1,"u"]),_qArray([65334,1,"v"]),_qArray([65335,1,"w"]),_qArray([65336,1,"x"]),_qArray([65337,1,"y"]),_qArray([65338,1,"z"]),_qArray([65339,1,"["]),_qArray([65340,1,"\\"]),_qArray([65341,1,"]"]),_qArray([65342,1,"^"]),_qArray([65343,1,"_"]),_qArray([65344,1,"`"]),_qArray([65345,1,"a"]),_qArray([65346,1,"b"]),_qArray([65347,1,"c"]),_qArray([65348,1,"d"]),_qArray([65349,1,"e"]),_qArray([65350,1,"f"]),_qArray([65351,1,"g"]),_qArray([65352,1,"h"]),_qArray([65353,1,"i"]),_qArray([65354,1,"j"]),_qArray([65355,1,"k"]),_qArray([65356,1,"l"]),_qArray([65357,1,"m"]),_qArray([65358,1,"n"]),_qArray([65359,1,"o"]),_qArray([65360,1,"p"]),_qArray([65361,1,"q"]),_qArray([65362,1,"r"]),_qArray([65363,1,"s"]),_qArray([65364,1,"t"]),_qArray([65365,1,"u"]),_qArray([65366,1,"v"]),_qArray([65367,1,"w"]),_qArray([65368,1,"x"]),_qArray([65369,1,"y"]),_qArray([65370,1,"z"]),_qArray([65371,1,"{"]),_qArray([65372,1,"|"]),_qArray([65373,1,"}"]),_qArray([65374,1,"~"]),_qArray([65375,1,"⦅"]),_qArray([65376,1,"⦆"]),_qArray([65377,1,"."]),_qArray([65378,1,"「"]),_qArray([65379,1,"」"]),_qArray([65380,1,"、"]),_qArray([65381,1,"・"]),_qArray([65382,1,"ヲ"]),_qArray([65383,1,"ァ"]),_qArray([65384,1,"ィ"]),_qArray([65385,1,"ゥ"]),_qArray([65386,1,"ェ"]),_qArray([65387,1,"ォ"]),_qArray([65388,1,"ャ"]),_qArray([65389,1,"ュ"]),_qArray([65390,1,"ョ"]),_qArray([65391,1,"ッ"]),_qArray([65392,1,"ー"]),_qArray([65393,1,"ア"]),_qArray([65394,1,"イ"]),_qArray([65395,1,"ウ"]),_qArray([65396,1,"エ"]),_qArray([65397,1,"オ"]),_qArray([65398,1,"カ"]),_qArray([65399,1,"キ"]),_qArray([65400,1,"ク"]),_qArray([65401,1,"ケ"]),_qArray([65402,1,"コ"]),_qArray([65403,1,"サ"]),_qArray([65404,1,"シ"]),_qArray([65405,1,"ス"]),_qArray([65406,1,"セ"]),_qArray([65407,1,"ソ"]),_qArray([65408,1,"タ"]),_qArray([65409,1,"チ"]),_qArray([65410,1,"ツ"]),_qArray([65411,1,"テ"]),_qArray([65412,1,"ト"]),_qArray([65413,1,"ナ"]),_qArray([65414,1,"ニ"]),_qArray([65415,1,"ヌ"]),_qArray([65416,1,"ネ"]),_qArray([65417,1,"ノ"]),_qArray([65418,1,"ハ"]),_qArray([65419,1,"ヒ"]),_qArray([65420,1,"フ"]),_qArray([65421,1,"ヘ"]),_qArray([65422,1,"ホ"]),_qArray([65423,1,"マ"]),_qArray([65424,1,"ミ"]),_qArray([65425,1,"ム"]),_qArray([65426,1,"メ"]),_qArray([65427,1,"モ"]),_qArray([65428,1,"ヤ"]),_qArray([65429,1,"ユ"]),_qArray([65430,1,"ヨ"]),_qArray([65431,1,"ラ"]),_qArray([65432,1,"リ"]),_qArray([65433,1,"ル"]),_qArray([65434,1,"レ"]),_qArray([65435,1,"ロ"]),_qArray([65436,1,"ワ"]),_qArray([65437,1,"ン"]),_qArray([65438,1,"゙"]),_qArray([65439,1,"゚"]),_qArray([65440,7]),_qArray([65441,1,"ᄀ"]),_qArray([65442,1,"ᄁ"]),_qArray([65443,1,"ᆪ"]),_qArray([65444,1,"ᄂ"]),_qArray([65445,1,"ᆬ"]),_qArray([65446,1,"ᆭ"]),_qArray([65447,1,"ᄃ"]),_qArray([65448,1,"ᄄ"]),_qArray([65449,1,"ᄅ"]),_qArray([65450,1,"ᆰ"]),_qArray([65451,1,"ᆱ"]),_qArray([65452,1,"ᆲ"]),_qArray([65453,1,"ᆳ"]),_qArray([65454,1,"ᆴ"]),_qArray([65455,1,"ᆵ"]),_qArray([65456,1,"ᄚ"]),_qArray([65457,1,"ᄆ"]),_qArray([65458,1,"ᄇ"]),_qArray([65459,1,"ᄈ"]),_qArray([65460,1,"ᄡ"]),_qArray([65461,1,"ᄉ"]),_qArray([65462,1,"ᄊ"]),_qArray([65463,1,"ᄋ"]),_qArray([65464,1,"ᄌ"]),_qArray([65465,1,"ᄍ"]),_qArray([65466,1,"ᄎ"]),_qArray([65467,1,"ᄏ"]),_qArray([65468,1,"ᄐ"]),_qArray([65469,1,"ᄑ"]),_qArray([65470,1,"ᄒ"]),_qArray([_qArray([65471,65473]),3]),_qArray([65474,1,"ᅡ"]),_qArray([65475,1,"ᅢ"]),_qArray([65476,1,"ᅣ"]),_qArray([65477,1,"ᅤ"]),_qArray([65478,1,"ᅥ"]),_qArray([65479,1,"ᅦ"]),_qArray([_qArray([65480,65481]),3]),_qArray([65482,1,"ᅧ"]),_qArray([65483,1,"ᅨ"]),_qArray([65484,1,"ᅩ"]),_qArray([65485,1,"ᅪ"]),_qArray([65486,1,"ᅫ"]),_qArray([65487,1,"ᅬ"]),_qArray([_qArray([65488,65489]),3]),_qArray([65490,1,"ᅭ"]),_qArray([65491,1,"ᅮ"]),_qArray([65492,1,"ᅯ"]),_qArray([65493,1,"ᅰ"]),_qArray([65494,1,"ᅱ"]),_qArray([65495,1,"ᅲ"]),_qArray([_qArray([65496,65497]),3]),_qArray([65498,1,"ᅳ"]),_qArray([65499,1,"ᅴ"]),_qArray([65500,1,"ᅵ"]),_qArray([_qArray([65501,65503]),3]),_qArray([65504,1,"¢"]),_qArray([65505,1,"£"]),_qArray([65506,1,"¬"]),_qArray([65507,1," ̄"]),_qArray([65508,1,"¦"]),_qArray([65509,1,"¥"]),_qArray([65510,1,"₩"]),_qArray([65511,3]),_qArray([65512,1,"│"]),_qArray([65513,1,"←"]),_qArray([65514,1,"↑"]),_qArray([65515,1,"→"]),_qArray([65516,1,"↓"]),_qArray([65517,1,"■"]),_qArray([65518,1,"○"]),_qArray([_qArray([65519,65528]),3]),_qArray([_qArray([65529,65531]),3]),_qArray([65532,3]),_qArray([65533,3]),_qArray([_qArray([65534,65535]),3]),_qArray([_qArray([65536,65547]),2]),_qArray([65548,3]),_qArray([_qArray([65549,65574]),2]),_qArray([65575,3]),_qArray([_qArray([65576,65594]),2]),_qArray([65595,3]),_qArray([_qArray([65596,65597]),2]),_qArray([65598,3]),_qArray([_qArray([65599,65613]),2]),_qArray([_qArray([65614,65615]),3]),_qArray([_qArray([65616,65629]),2]),_qArray([_qArray([65630,65663]),3]),_qArray([_qArray([65664,65786]),2]),_qArray([_qArray([65787,65791]),3]),_qArray([_qArray([65792,65794]),2]),_qArray([_qArray([65795,65798]),3]),_qArray([_qArray([65799,65843]),2]),_qArray([_qArray([65844,65846]),3]),_qArray([_qArray([65847,65855]),2]),_qArray([_qArray([65856,65930]),2]),_qArray([_qArray([65931,65932]),2]),_qArray([_qArray([65933,65934]),2]),_qArray([65935,3]),_qArray([_qArray([65936,65947]),2]),_qArray([65948,2]),_qArray([_qArray([65949,65951]),3]),_qArray([65952,2]),_qArray([_qArray([65953,65999]),3]),_qArray([_qArray([66000,66044]),2]),_qArray([66045,2]),_qArray([_qArray([66046,66175]),3]),_qArray([_qArray([66176,66204]),2]),_qArray([_qArray([66205,66207]),3]),_qArray([_qArray([66208,66256]),2]),_qArray([_qArray([66257,66271]),3]),_qArray([66272,2]),_qArray([_qArray([66273,66299]),2]),_qArray([_qArray([66300,66303]),3]),_qArray([_qArray([66304,66334]),2]),_qArray([66335,2]),_qArray([_qArray([66336,66339]),2]),_qArray([_qArray([66340,66348]),3]),_qArray([_qArray([66349,66351]),2]),_qArray([_qArray([66352,66368]),2]),_qArray([66369,2]),_qArray([_qArray([66370,66377]),2]),_qArray([66378,2]),_qArray([_qArray([66379,66383]),3]),_qArray([_qArray([66384,66426]),2]),_qArray([_qArray([66427,66431]),3]),_qArray([_qArray([66432,66461]),2]),_qArray([66462,3]),_qArray([66463,2]),_qArray([_qArray([66464,66499]),2]),_qArray([_qArray([66500,66503]),3]),_qArray([_qArray([66504,66511]),2]),_qArray([_qArray([66512,66517]),2]),_qArray([_qArray([66518,66559]),3]),_qArray([66560,1,"𐐨"]),_qArray([66561,1,"𐐩"]),_qArray([66562,1,"𐐪"]),_qArray([66563,1,"𐐫"]),_qArray([66564,1,"𐐬"]),_qArray([66565,1,"𐐭"]),_qArray([66566,1,"𐐮"]),_qArray([66567,1,"𐐯"]),_qArray([66568,1,"𐐰"]),_qArray([66569,1,"𐐱"]),_qArray([66570,1,"𐐲"]),_qArray([66571,1,"𐐳"]),_qArray([66572,1,"𐐴"]),_qArray([66573,1,"𐐵"]),_qArray([66574,1,"𐐶"]),_qArray([66575,1,"𐐷"]),_qArray([66576,1,"𐐸"]),_qArray([66577,1,"𐐹"]),_qArray([66578,1,"𐐺"]),_qArray([66579,1,"𐐻"]),_qArray([66580,1,"𐐼"]),_qArray([66581,1,"𐐽"]),_qArray([66582,1,"𐐾"]),_qArray([66583,1,"𐐿"]),_qArray([66584,1,"𐑀"]),_qArray([66585,1,"𐑁"]),_qArray([66586,1,"𐑂"]),_qArray([66587,1,"𐑃"]),_qArray([66588,1,"𐑄"]),_qArray([66589,1,"𐑅"]),_qArray([66590,1,"𐑆"]),_qArray([66591,1,"𐑇"]),_qArray([66592,1,"𐑈"]),_qArray([66593,1,"𐑉"]),_qArray([66594,1,"𐑊"]),_qArray([66595,1,"𐑋"]),_qArray([66596,1,"𐑌"]),_qArray([66597,1,"𐑍"]),_qArray([66598,1,"𐑎"]),_qArray([66599,1,"𐑏"]),_qArray([_qArray([66600,66637]),2]),_qArray([_qArray([66638,66717]),2]),_qArray([_qArray([66718,66719]),3]),_qArray([_qArray([66720,66729]),2]),_qArray([_qArray([66730,66735]),3]),_qArray([66736,1,"𐓘"]),_qArray([66737,1,"𐓙"]),_qArray([66738,1,"𐓚"]),_qArray([66739,1,"𐓛"]),_qArray([66740,1,"𐓜"]),_qArray([66741,1,"𐓝"]),_qArray([66742,1,"𐓞"]),_qArray([66743,1,"𐓟"]),_qArray([66744,1,"𐓠"]),_qArray([66745,1,"𐓡"]),_qArray([66746,1,"𐓢"]),_qArray([66747,1,"𐓣"]),_qArray([66748,1,"𐓤"]),_qArray([66749,1,"𐓥"]),_qArray([66750,1,"𐓦"]),_qArray([66751,1,"𐓧"]),_qArray([66752,1,"𐓨"]),_qArray([66753,1,"𐓩"]),_qArray([66754,1,"𐓪"]),_qArray([66755,1,"𐓫"]),_qArray([66756,1,"𐓬"]),_qArray([66757,1,"𐓭"]),_qArray([66758,1,"𐓮"]),_qArray([66759,1,"𐓯"]),_qArray([66760,1,"𐓰"]),_qArray([66761,1,"𐓱"]),_qArray([66762,1,"𐓲"]),_qArray([66763,1,"𐓳"]),_qArray([66764,1,"𐓴"]),_qArray([66765,1,"𐓵"]),_qArray([66766,1,"𐓶"]),_qArray([66767,1,"𐓷"]),_qArray([66768,1,"𐓸"]),_qArray([66769,1,"𐓹"]),_qArray([66770,1,"𐓺"]),_qArray([66771,1,"𐓻"]),_qArray([_qArray([66772,66775]),3]),_qArray([_qArray([66776,66811]),2]),_qArray([_qArray([66812,66815]),3]),_qArray([_qArray([66816,66855]),2]),_qArray([_qArray([66856,66863]),3]),_qArray([_qArray([66864,66915]),2]),_qArray([_qArray([66916,66926]),3]),_qArray([66927,2]),_qArray([66928,1,"𐖗"]),_qArray([66929,1,"𐖘"]),_qArray([66930,1,"𐖙"]),_qArray([66931,1,"𐖚"]),_qArray([66932,1,"𐖛"]),_qArray([66933,1,"𐖜"]),_qArray([66934,1,"𐖝"]),_qArray([66935,1,"𐖞"]),_qArray([66936,1,"𐖟"]),_qArray([66937,1,"𐖠"]),_qArray([66938,1,"𐖡"]),_qArray([66939,3]),_qArray([66940,1,"𐖣"]),_qArray([66941,1,"𐖤"]),_qArray([66942,1,"𐖥"]),_qArray([66943,1,"𐖦"]),_qArray([66944,1,"𐖧"]),_qArray([66945,1,"𐖨"]),_qArray([66946,1,"𐖩"]),_qArray([66947,1,"𐖪"]),_qArray([66948,1,"𐖫"]),_qArray([66949,1,"𐖬"]),_qArray([66950,1,"𐖭"]),_qArray([66951,1,"𐖮"]),_qArray([66952,1,"𐖯"]),_qArray([66953,1,"𐖰"]),_qArray([66954,1,"𐖱"]),_qArray([66955,3]),_qArray([66956,1,"𐖳"]),_qArray([66957,1,"𐖴"]),_qArray([66958,1,"𐖵"]),_qArray([66959,1,"𐖶"]),_qArray([66960,1,"𐖷"]),_qArray([66961,1,"𐖸"]),_qArray([66962,1,"𐖹"]),_qArray([66963,3]),_qArray([66964,1,"𐖻"]),_qArray([66965,1,"𐖼"]),_qArray([66966,3]),_qArray([_qArray([66967,66977]),2]),_qArray([66978,3]),_qArray([_qArray([66979,66993]),2]),_qArray([66994,3]),_qArray([_qArray([66995,67001]),2]),_qArray([67002,3]),_qArray([_qArray([67003,67004]),2]),_qArray([_qArray([67005,67007]),3]),_qArray([_qArray([67008,67059]),2]),_qArray([_qArray([67060,67071]),3]),_qArray([_qArray([67072,67382]),2]),_qArray([_qArray([67383,67391]),3]),_qArray([_qArray([67392,67413]),2]),_qArray([_qArray([67414,67423]),3]),_qArray([_qArray([67424,67431]),2]),_qArray([_qArray([67432,67455]),3]),_qArray([67456,2]),_qArray([67457,1,"ː"]),_qArray([67458,1,"ˑ"]),_qArray([67459,1,"æ"]),_qArray([67460,1,"ʙ"]),_qArray([67461,1,"ɓ"]),_qArray([67462,3]),_qArray([67463,1,"ʣ"]),_qArray([67464,1,"ꭦ"]),_qArray([67465,1,"ʥ"]),_qArray([67466,1,"ʤ"]),_qArray([67467,1,"ɖ"]),_qArray([67468,1,"ɗ"]),_qArray([67469,1,"ᶑ"]),_qArray([67470,1,"ɘ"]),_qArray([67471,1,"ɞ"]),_qArray([67472,1,"ʩ"]),_qArray([67473,1,"ɤ"]),_qArray([67474,1,"ɢ"]),_qArray([67475,1,"ɠ"]),_qArray([67476,1,"ʛ"]),_qArray([67477,1,"ħ"]),_qArray([67478,1,"ʜ"]),_qArray([67479,1,"ɧ"]),_qArray([67480,1,"ʄ"]),_qArray([67481,1,"ʪ"]),_qArray([67482,1,"ʫ"]),_qArray([67483,1,"ɬ"]),_qArray([67484,1,"𝼄"]),_qArray([67485,1,"ꞎ"]),_qArray([67486,1,"ɮ"]),_qArray([67487,1,"𝼅"]),_qArray([67488,1,"ʎ"]),_qArray([67489,1,"𝼆"]),_qArray([67490,1,"ø"]),_qArray([67491,1,"ɶ"]),_qArray([67492,1,"ɷ"]),_qArray([67493,1,"q"]),_qArray([67494,1,"ɺ"]),_qArray([67495,1,"𝼈"]),_qArray([67496,1,"ɽ"]),_qArray([67497,1,"ɾ"]),_qArray([67498,1,"ʀ"]),_qArray([67499,1,"ʨ"]),_qArray([67500,1,"ʦ"]),_qArray([67501,1,"ꭧ"]),_qArray([67502,1,"ʧ"]),_qArray([67503,1,"ʈ"]),_qArray([67504,1,"ⱱ"]),_qArray([67505,3]),_qArray([67506,1,"ʏ"]),_qArray([67507,1,"ʡ"]),_qArray([67508,1,"ʢ"]),_qArray([67509,1,"ʘ"]),_qArray([67510,1,"ǀ"]),_qArray([67511,1,"ǁ"]),_qArray([67512,1,"ǂ"]),_qArray([67513,1,"𝼊"]),_qArray([67514,1,"𝼞"]),_qArray([_qArray([67515,67583]),3]),_qArray([_qArray([67584,67589]),2]),_qArray([_qArray([67590,67591]),3]),_qArray([67592,2]),_qArray([67593,3]),_qArray([_qArray([67594,67637]),2]),_qArray([67638,3]),_qArray([_qArray([67639,67640]),2]),_qArray([_qArray([67641,67643]),3]),_qArray([67644,2]),_qArray([_qArray([67645,67646]),3]),_qArray([67647,2]),_qArray([_qArray([67648,67669]),2]),_qArray([67670,3]),_qArray([_qArray([67671,67679]),2]),_qArray([_qArray([67680,67702]),2]),_qArray([_qArray([67703,67711]),2]),_qArray([_qArray([67712,67742]),2]),_qArray([_qArray([67743,67750]),3]),_qArray([_qArray([67751,67759]),2]),_qArray([_qArray([67760,67807]),3]),_qArray([_qArray([67808,67826]),2]),_qArray([67827,3]),_qArray([_qArray([67828,67829]),2]),_qArray([_qArray([67830,67834]),3]),_qArray([_qArray([67835,67839]),2]),_qArray([_qArray([67840,67861]),2]),_qArray([_qArray([67862,67865]),2]),_qArray([_qArray([67866,67867]),2]),_qArray([_qArray([67868,67870]),3]),_qArray([67871,2]),_qArray([_qArray([67872,67897]),2]),_qArray([_qArray([67898,67902]),3]),_qArray([67903,2]),_qArray([_qArray([67904,67929]),2]),_qArray([_qArray([67930,67967]),3]),_qArray([_qArray([67968,68023]),2]),_qArray([_qArray([68024,68027]),3]),_qArray([_qArray([68028,68029]),2]),_qArray([_qArray([68030,68031]),2]),_qArray([_qArray([68032,68047]),2]),_qArray([_qArray([68048,68049]),3]),_qArray([_qArray([68050,68095]),2]),_qArray([_qArray([68096,68099]),2]),_qArray([68100,3]),_qArray([_qArray([68101,68102]),2]),_qArray([_qArray([68103,68107]),3]),_qArray([_qArray([68108,68115]),2]),_qArray([68116,3]),_qArray([_qArray([68117,68119]),2]),_qArray([68120,3]),_qArray([_qArray([68121,68147]),2]),_qArray([_qArray([68148,68149]),2]),_qArray([_qArray([68150,68151]),3]),_qArray([_qArray([68152,68154]),2]),_qArray([_qArray([68155,68158]),3]),_qArray([68159,2]),_qArray([_qArray([68160,68167]),2]),_qArray([68168,2]),_qArray([_qArray([68169,68175]),3]),_qArray([_qArray([68176,68184]),2]),_qArray([_qArray([68185,68191]),3]),_qArray([_qArray([68192,68220]),2]),_qArray([_qArray([68221,68223]),2]),_qArray([_qArray([68224,68252]),2]),_qArray([_qArray([68253,68255]),2]),_qArray([_qArray([68256,68287]),3]),_qArray([_qArray([68288,68295]),2]),_qArray([68296,2]),_qArray([_qArray([68297,68326]),2]),_qArray([_qArray([68327,68330]),3]),_qArray([_qArray([68331,68342]),2]),_qArray([_qArray([68343,68351]),3]),_qArray([_qArray([68352,68405]),2]),_qArray([_qArray([68406,68408]),3]),_qArray([_qArray([68409,68415]),2]),_qArray([_qArray([68416,68437]),2]),_qArray([_qArray([68438,68439]),3]),_qArray([_qArray([68440,68447]),2]),_qArray([_qArray([68448,68466]),2]),_qArray([_qArray([68467,68471]),3]),_qArray([_qArray([68472,68479]),2]),_qArray([_qArray([68480,68497]),2]),_qArray([_qArray([68498,68504]),3]),_qArray([_qArray([68505,68508]),2]),_qArray([_qArray([68509,68520]),3]),_qArray([_qArray([68521,68527]),2]),_qArray([_qArray([68528,68607]),3]),_qArray([_qArray([68608,68680]),2]),_qArray([_qArray([68681,68735]),3]),_qArray([68736,1,"𐳀"]),_qArray([68737,1,"𐳁"]),_qArray([68738,1,"𐳂"]),_qArray([68739,1,"𐳃"]),_qArray([68740,1,"𐳄"]),_qArray([68741,1,"𐳅"]),_qArray([68742,1,"𐳆"]),_qArray([68743,1,"𐳇"]),_qArray([68744,1,"𐳈"]),_qArray([68745,1,"𐳉"]),_qArray([68746,1,"𐳊"]),_qArray([68747,1,"𐳋"]),_qArray([68748,1,"𐳌"]),_qArray([68749,1,"𐳍"]),_qArray([68750,1,"𐳎"]),_qArray([68751,1,"𐳏"]),_qArray([68752,1,"𐳐"]),_qArray([68753,1,"𐳑"]),_qArray([68754,1,"𐳒"]),_qArray([68755,1,"𐳓"]),_qArray([68756,1,"𐳔"]),_qArray([68757,1,"𐳕"]),_qArray([68758,1,"𐳖"]),_qArray([68759,1,"𐳗"]),_qArray([68760,1,"𐳘"]),_qArray([68761,1,"𐳙"]),_qArray([68762,1,"𐳚"]),_qArray([68763,1,"𐳛"]),_qArray([68764,1,"𐳜"]),_qArray([68765,1,"𐳝"]),_qArray([68766,1,"𐳞"]),_qArray([68767,1,"𐳟"]),_qArray([68768,1,"𐳠"]),_qArray([68769,1,"𐳡"]),_qArray([68770,1,"𐳢"]),_qArray([68771,1,"𐳣"]),_qArray([68772,1,"𐳤"]),_qArray([68773,1,"𐳥"]),_qArray([68774,1,"𐳦"]),_qArray([68775,1,"𐳧"]),_qArray([68776,1,"𐳨"]),_qArray([68777,1,"𐳩"]),_qArray([68778,1,"𐳪"]),_qArray([68779,1,"𐳫"]),_qArray([68780,1,"𐳬"]),_qArray([68781,1,"𐳭"]),_qArray([68782,1,"𐳮"]),_qArray([68783,1,"𐳯"]),_qArray([68784,1,"𐳰"]),_qArray([68785,1,"𐳱"]),_qArray([68786,1,"𐳲"]),_qArray([_qArray([68787,68799]),3]),_qArray([_qArray([68800,68850]),2]),_qArray([_qArray([68851,68857]),3]),_qArray([_qArray([68858,68863]),2]),_qArray([_qArray([68864,68903]),2]),_qArray([_qArray([68904,68911]),3]),_qArray([_qArray([68912,68921]),2]),_qArray([_qArray([68922,68927]),3]),_qArray([_qArray([68928,68943]),2]),_qArray([68944,1,"𐵰"]),_qArray([68945,1,"𐵱"]),_qArray([68946,1,"𐵲"]),_qArray([68947,1,"𐵳"]),_qArray([68948,1,"𐵴"]),_qArray([68949,1,"𐵵"]),_qArray([68950,1,"𐵶"]),_qArray([68951,1,"𐵷"]),_qArray([68952,1,"𐵸"]),_qArray([68953,1,"𐵹"]),_qArray([68954,1,"𐵺"]),_qArray([68955,1,"𐵻"]),_qArray([68956,1,"𐵼"]),_qArray([68957,1,"𐵽"]),_qArray([68958,1,"𐵾"]),_qArray([68959,1,"𐵿"]),_qArray([68960,1,"𐶀"]),_qArray([68961,1,"𐶁"]),_qArray([68962,1,"𐶂"]),_qArray([68963,1,"𐶃"]),_qArray([68964,1,"𐶄"]),_qArray([68965,1,"𐶅"]),_qArray([_qArray([68966,68968]),3]),_qArray([_qArray([68969,68973]),2]),_qArray([68974,2]),_qArray([_qArray([68975,68997]),2]),_qArray([_qArray([68998,69005]),3]),_qArray([_qArray([69006,69007]),2]),_qArray([_qArray([69008,69215]),3]),_qArray([_qArray([69216,69246]),2]),_qArray([69247,3]),_qArray([_qArray([69248,69289]),2]),_qArray([69290,3]),_qArray([_qArray([69291,69292]),2]),_qArray([69293,2]),_qArray([_qArray([69294,69295]),3]),_qArray([_qArray([69296,69297]),2]),_qArray([_qArray([69298,69313]),3]),_qArray([_qArray([69314,69316]),2]),_qArray([_qArray([69317,69319]),2]),_qArray([_qArray([69320,69327]),3]),_qArray([_qArray([69328,69336]),2]),_qArray([_qArray([69337,69369]),3]),_qArray([_qArray([69370,69371]),2]),_qArray([69372,2]),_qArray([_qArray([69373,69375]),2]),_qArray([_qArray([69376,69404]),2]),_qArray([_qArray([69405,69414]),2]),_qArray([69415,2]),_qArray([_qArray([69416,69423]),3]),_qArray([_qArray([69424,69456]),2]),_qArray([_qArray([69457,69465]),2]),_qArray([_qArray([69466,69487]),3]),_qArray([_qArray([69488,69509]),2]),_qArray([_qArray([69510,69513]),2]),_qArray([_qArray([69514,69551]),3]),_qArray([_qArray([69552,69572]),2]),_qArray([_qArray([69573,69579]),2]),_qArray([_qArray([69580,69599]),3]),_qArray([_qArray([69600,69622]),2]),_qArray([_qArray([69623,69631]),3]),_qArray([_qArray([69632,69702]),2]),_qArray([_qArray([69703,69709]),2]),_qArray([_qArray([69710,69713]),3]),_qArray([_qArray([69714,69733]),2]),_qArray([_qArray([69734,69743]),2]),_qArray([_qArray([69744,69749]),2]),_qArray([_qArray([69750,69758]),3]),_qArray([69759,2]),_qArray([_qArray([69760,69818]),2]),_qArray([_qArray([69819,69820]),2]),_qArray([69821,3]),_qArray([_qArray([69822,69825]),2]),_qArray([69826,2]),_qArray([_qArray([69827,69836]),3]),_qArray([69837,3]),_qArray([_qArray([69838,69839]),3]),_qArray([_qArray([69840,69864]),2]),_qArray([_qArray([69865,69871]),3]),_qArray([_qArray([69872,69881]),2]),_qArray([_qArray([69882,69887]),3]),_qArray([_qArray([69888,69940]),2]),_qArray([69941,3]),_qArray([_qArray([69942,69951]),2]),_qArray([_qArray([69952,69955]),2]),_qArray([_qArray([69956,69958]),2]),_qArray([69959,2]),_qArray([_qArray([69960,69967]),3]),_qArray([_qArray([69968,70003]),2]),_qArray([_qArray([70004,70005]),2]),_qArray([70006,2]),_qArray([_qArray([70007,70015]),3]),_qArray([_qArray([70016,70084]),2]),_qArray([_qArray([70085,70088]),2]),_qArray([_qArray([70089,70092]),2]),_qArray([70093,2]),_qArray([_qArray([70094,70095]),2]),_qArray([_qArray([70096,70105]),2]),_qArray([70106,2]),_qArray([70107,2]),_qArray([70108,2]),_qArray([_qArray([70109,70111]),2]),_qArray([70112,3]),_qArray([_qArray([70113,70132]),2]),_qArray([_qArray([70133,70143]),3]),_qArray([_qArray([70144,70161]),2]),_qArray([70162,3]),_qArray([_qArray([70163,70199]),2]),_qArray([_qArray([70200,70205]),2]),_qArray([70206,2]),_qArray([_qArray([70207,70209]),2]),_qArray([_qArray([70210,70271]),3]),_qArray([_qArray([70272,70278]),2]),_qArray([70279,3]),_qArray([70280,2]),_qArray([70281,3]),_qArray([_qArray([70282,70285]),2]),_qArray([70286,3]),_qArray([_qArray([70287,70301]),2]),_qArray([70302,3]),_qArray([_qArray([70303,70312]),2]),_qArray([70313,2]),_qArray([_qArray([70314,70319]),3]),_qArray([_qArray([70320,70378]),2]),_qArray([_qArray([70379,70383]),3]),_qArray([_qArray([70384,70393]),2]),_qArray([_qArray([70394,70399]),3]),_qArray([70400,2]),_qArray([_qArray([70401,70403]),2]),_qArray([70404,3]),_qArray([_qArray([70405,70412]),2]),_qArray([_qArray([70413,70414]),3]),_qArray([_qArray([70415,70416]),2]),_qArray([_qArray([70417,70418]),3]),_qArray([_qArray([70419,70440]),2]),_qArray([70441,3]),_qArray([_qArray([70442,70448]),2]),_qArray([70449,3]),_qArray([_qArray([70450,70451]),2]),_qArray([70452,3]),_qArray([_qArray([70453,70457]),2]),_qArray([70458,3]),_qArray([70459,2]),_qArray([_qArray([70460,70468]),2]),_qArray([_qArray([70469,70470]),3]),_qArray([_qArray([70471,70472]),2]),_qArray([_qArray([70473,70474]),3]),_qArray([_qArray([70475,70477]),2]),_qArray([_qArray([70478,70479]),3]),_qArray([70480,2]),_qArray([_qArray([70481,70486]),3]),_qArray([70487,2]),_qArray([_qArray([70488,70492]),3]),_qArray([_qArray([70493,70499]),2]),_qArray([_qArray([70500,70501]),3]),_qArray([_qArray([70502,70508]),2]),_qArray([_qArray([70509,70511]),3]),_qArray([_qArray([70512,70516]),2]),_qArray([_qArray([70517,70527]),3]),_qArray([_qArray([70528,70537]),2]),_qArray([70538,3]),_qArray([70539,2]),_qArray([_qArray([70540,70541]),3]),_qArray([70542,2]),_qArray([70543,3]),_qArray([_qArray([70544,70581]),2]),_qArray([70582,3]),_qArray([_qArray([70583,70592]),2]),_qArray([70593,3]),_qArray([70594,2]),_qArray([_qArray([70595,70596]),3]),_qArray([70597,2]),_qArray([70598,3]),_qArray([_qArray([70599,70602]),2]),_qArray([70603,3]),_qArray([_qArray([70604,70611]),2]),_qArray([_qArray([70612,70613]),2]),_qArray([70614,3]),_qArray([_qArray([70615,70616]),2]),_qArray([_qArray([70617,70624]),3]),_qArray([_qArray([70625,70626]),2]),_qArray([_qArray([70627,70655]),3]),_qArray([_qArray([70656,70730]),2]),_qArray([_qArray([70731,70735]),2]),_qArray([_qArray([70736,70745]),2]),_qArray([70746,2]),_qArray([70747,2]),_qArray([70748,3]),_qArray([70749,2]),_qArray([70750,2]),_qArray([70751,2]),_qArray([_qArray([70752,70753]),2]),_qArray([_qArray([70754,70783]),3]),_qArray([_qArray([70784,70853]),2]),_qArray([70854,2]),_qArray([70855,2]),_qArray([_qArray([70856,70863]),3]),_qArray([_qArray([70864,70873]),2]),_qArray([_qArray([70874,71039]),3]),_qArray([_qArray([71040,71093]),2]),_qArray([_qArray([71094,71095]),3]),_qArray([_qArray([71096,71104]),2]),_qArray([_qArray([71105,71113]),2]),_qArray([_qArray([71114,71127]),2]),_qArray([_qArray([71128,71133]),2]),_qArray([_qArray([71134,71167]),3]),_qArray([_qArray([71168,71232]),2]),_qArray([_qArray([71233,71235]),2]),_qArray([71236,2]),_qArray([_qArray([71237,71247]),3]),_qArray([_qArray([71248,71257]),2]),_qArray([_qArray([71258,71263]),3]),_qArray([_qArray([71264,71276]),2]),_qArray([_qArray([71277,71295]),3]),_qArray([_qArray([71296,71351]),2]),_qArray([71352,2]),_qArray([71353,2]),_qArray([_qArray([71354,71359]),3]),_qArray([_qArray([71360,71369]),2]),_qArray([_qArray([71370,71375]),3]),_qArray([_qArray([71376,71395]),2]),_qArray([_qArray([71396,71423]),3]),_qArray([_qArray([71424,71449]),2]),_qArray([71450,2]),_qArray([_qArray([71451,71452]),3]),_qArray([_qArray([71453,71467]),2]),_qArray([_qArray([71468,71471]),3]),_qArray([_qArray([71472,71481]),2]),_qArray([_qArray([71482,71487]),2]),_qArray([_qArray([71488,71494]),2]),_qArray([_qArray([71495,71679]),3]),_qArray([_qArray([71680,71738]),2]),_qArray([71739,2]),_qArray([_qArray([71740,71839]),3]),_qArray([71840,1,"𑣀"]),_qArray([71841,1,"𑣁"]),_qArray([71842,1,"𑣂"]),_qArray([71843,1,"𑣃"]),_qArray([71844,1,"𑣄"]),_qArray([71845,1,"𑣅"]),_qArray([71846,1,"𑣆"]),_qArray([71847,1,"𑣇"]),_qArray([71848,1,"𑣈"]),_qArray([71849,1,"𑣉"]),_qArray([71850,1,"𑣊"]),_qArray([71851,1,"𑣋"]),_qArray([71852,1,"𑣌"]),_qArray([71853,1,"𑣍"]),_qArray([71854,1,"𑣎"]),_qArray([71855,1,"𑣏"]),_qArray([71856,1,"𑣐"]),_qArray([71857,1,"𑣑"]),_qArray([71858,1,"𑣒"]),_qArray([71859,1,"𑣓"]),_qArray([71860,1,"𑣔"]),_qArray([71861,1,"𑣕"]),_qArray([71862,1,"𑣖"]),_qArray([71863,1,"𑣗"]),_qArray([71864,1,"𑣘"]),_qArray([71865,1,"𑣙"]),_qArray([71866,1,"𑣚"]),_qArray([71867,1,"𑣛"]),_qArray([71868,1,"𑣜"]),_qArray([71869,1,"𑣝"]),_qArray([71870,1,"𑣞"]),_qArray([71871,1,"𑣟"]),_qArray([_qArray([71872,71913]),2]),_qArray([_qArray([71914,71922]),2]),_qArray([_qArray([71923,71934]),3]),_qArray([71935,2]),_qArray([_qArray([71936,71942]),2]),_qArray([_qArray([71943,71944]),3]),_qArray([71945,2]),_qArray([_qArray([71946,71947]),3]),_qArray([_qArray([71948,71955]),2]),_qArray([71956,3]),_qArray([_qArray([71957,71958]),2]),_qArray([71959,3]),_qArray([_qArray([71960,71989]),2]),_qArray([71990,3]),_qArray([_qArray([71991,71992]),2]),_qArray([_qArray([71993,71994]),3]),_qArray([_qArray([71995,72003]),2]),_qArray([_qArray([72004,72006]),2]),_qArray([_qArray([72007,72015]),3]),_qArray([_qArray([72016,72025]),2]),_qArray([_qArray([72026,72095]),3]),_qArray([_qArray([72096,72103]),2]),_qArray([_qArray([72104,72105]),3]),_qArray([_qArray([72106,72151]),2]),_qArray([_qArray([72152,72153]),3]),_qArray([_qArray([72154,72161]),2]),_qArray([72162,2]),_qArray([_qArray([72163,72164]),2]),_qArray([_qArray([72165,72191]),3]),_qArray([_qArray([72192,72254]),2]),_qArray([_qArray([72255,72262]),2]),_qArray([72263,2]),_qArray([_qArray([72264,72271]),3]),_qArray([_qArray([72272,72323]),2]),_qArray([_qArray([72324,72325]),2]),_qArray([_qArray([72326,72345]),2]),_qArray([_qArray([72346,72348]),2]),_qArray([72349,2]),_qArray([_qArray([72350,72354]),2]),_qArray([_qArray([72355,72367]),3]),_qArray([_qArray([72368,72383]),2]),_qArray([_qArray([72384,72440]),2]),_qArray([_qArray([72441,72447]),3]),_qArray([_qArray([72448,72457]),2]),_qArray([_qArray([72458,72543]),3]),_qArray([_qArray([72544,72551]),2]),_qArray([_qArray([72552,72639]),3]),_qArray([_qArray([72640,72672]),2]),_qArray([72673,2]),_qArray([_qArray([72674,72687]),3]),_qArray([_qArray([72688,72697]),2]),_qArray([_qArray([72698,72703]),3]),_qArray([_qArray([72704,72712]),2]),_qArray([72713,3]),_qArray([_qArray([72714,72758]),2]),_qArray([72759,3]),_qArray([_qArray([72760,72768]),2]),_qArray([_qArray([72769,72773]),2]),_qArray([_qArray([72774,72783]),3]),_qArray([_qArray([72784,72793]),2]),_qArray([_qArray([72794,72812]),2]),_qArray([_qArray([72813,72815]),3]),_qArray([_qArray([72816,72817]),2]),_qArray([_qArray([72818,72847]),2]),_qArray([_qArray([72848,72849]),3]),_qArray([_qArray([72850,72871]),2]),_qArray([72872,3]),_qArray([_qArray([72873,72886]),2]),_qArray([_qArray([72887,72959]),3]),_qArray([_qArray([72960,72966]),2]),_qArray([72967,3]),_qArray([_qArray([72968,72969]),2]),_qArray([72970,3]),_qArray([_qArray([72971,73014]),2]),_qArray([_qArray([73015,73017]),3]),_qArray([73018,2]),_qArray([73019,3]),_qArray([_qArray([73020,73021]),2]),_qArray([73022,3]),_qArray([_qArray([73023,73031]),2]),_qArray([_qArray([73032,73039]),3]),_qArray([_qArray([73040,73049]),2]),_qArray([_qArray([73050,73055]),3]),_qArray([_qArray([73056,73061]),2]),_qArray([73062,3]),_qArray([_qArray([73063,73064]),2]),_qArray([73065,3]),_qArray([_qArray([73066,73102]),2]),_qArray([73103,3]),_qArray([_qArray([73104,73105]),2]),_qArray([73106,3]),_qArray([_qArray([73107,73112]),2]),_qArray([_qArray([73113,73119]),3]),_qArray([_qArray([73120,73129]),2]),_qArray([_qArray([73130,73135]),3]),_qArray([_qArray([73136,73179]),2]),_qArray([_qArray([73180,73183]),3]),_qArray([_qArray([73184,73193]),2]),_qArray([_qArray([73194,73439]),3]),_qArray([_qArray([73440,73462]),2]),_qArray([_qArray([73463,73464]),2]),_qArray([_qArray([73465,73471]),3]),_qArray([_qArray([73472,73488]),2]),_qArray([73489,3]),_qArray([_qArray([73490,73530]),2]),_qArray([_qArray([73531,73533]),3]),_qArray([_qArray([73534,73538]),2]),_qArray([_qArray([73539,73551]),2]),_qArray([_qArray([73552,73561]),2]),_qArray([73562,2]),_qArray([_qArray([73563,73647]),3]),_qArray([73648,2]),_qArray([_qArray([73649,73663]),3]),_qArray([_qArray([73664,73713]),2]),_qArray([_qArray([73714,73726]),3]),_qArray([73727,2]),_qArray([_qArray([73728,74606]),2]),_qArray([_qArray([74607,74648]),2]),_qArray([74649,2]),_qArray([_qArray([74650,74751]),3]),_qArray([_qArray([74752,74850]),2]),_qArray([_qArray([74851,74862]),2]),_qArray([74863,3]),_qArray([_qArray([74864,74867]),2]),_qArray([74868,2]),_qArray([_qArray([74869,74879]),3]),_qArray([_qArray([74880,75075]),2]),_qArray([_qArray([75076,77711]),3]),_qArray([_qArray([77712,77808]),2]),_qArray([_qArray([77809,77810]),2]),_qArray([_qArray([77811,77823]),3]),_qArray([_qArray([77824,78894]),2]),_qArray([78895,2]),_qArray([_qArray([78896,78904]),3]),_qArray([_qArray([78905,78911]),3]),_qArray([_qArray([78912,78933]),2]),_qArray([_qArray([78934,78943]),3]),_qArray([_qArray([78944,82938]),2]),_qArray([_qArray([82939,82943]),3]),_qArray([_qArray([82944,83526]),2]),_qArray([_qArray([83527,90367]),3]),_qArray([_qArray([90368,90425]),2]),_qArray([_qArray([90426,92159]),3]),_qArray([_qArray([92160,92728]),2]),_qArray([_qArray([92729,92735]),3]),_qArray([_qArray([92736,92766]),2]),_qArray([92767,3]),_qArray([_qArray([92768,92777]),2]),_qArray([_qArray([92778,92781]),3]),_qArray([_qArray([92782,92783]),2]),_qArray([_qArray([92784,92862]),2]),_qArray([92863,3]),_qArray([_qArray([92864,92873]),2]),_qArray([_qArray([92874,92879]),3]),_qArray([_qArray([92880,92909]),2]),_qArray([_qArray([92910,92911]),3]),_qArray([_qArray([92912,92916]),2]),_qArray([92917,2]),_qArray([_qArray([92918,92927]),3]),_qArray([_qArray([92928,92982]),2]),_qArray([_qArray([92983,92991]),2]),_qArray([_qArray([92992,92995]),2]),_qArray([_qArray([92996,92997]),2]),_qArray([_qArray([92998,93007]),3]),_qArray([_qArray([93008,93017]),2]),_qArray([93018,3]),_qArray([_qArray([93019,93025]),2]),_qArray([93026,3]),_qArray([_qArray([93027,93047]),2]),_qArray([_qArray([93048,93052]),3]),_qArray([_qArray([93053,93071]),2]),_qArray([_qArray([93072,93503]),3]),_qArray([_qArray([93504,93548]),2]),_qArray([_qArray([93549,93551]),2]),_qArray([_qArray([93552,93561]),2]),_qArray([_qArray([93562,93759]),3]),_qArray([93760,1,"𖹠"]),_qArray([93761,1,"𖹡"]),_qArray([93762,1,"𖹢"]),_qArray([93763,1,"𖹣"]),_qArray([93764,1,"𖹤"]),_qArray([93765,1,"𖹥"]),_qArray([93766,1,"𖹦"]),_qArray([93767,1,"𖹧"]),_qArray([93768,1,"𖹨"]),_qArray([93769,1,"𖹩"]),_qArray([93770,1,"𖹪"]),_qArray([93771,1,"𖹫"]),_qArray([93772,1,"𖹬"]),_qArray([93773,1,"𖹭"]),_qArray([93774,1,"𖹮"]),_qArray([93775,1,"𖹯"]),_qArray([93776,1,"𖹰"]),_qArray([93777,1,"𖹱"]),_qArray([93778,1,"𖹲"]),_qArray([93779,1,"𖹳"]),_qArray([93780,1,"𖹴"]),_qArray([93781,1,"𖹵"]),_qArray([93782,1,"𖹶"]),_qArray([93783,1,"𖹷"]),_qArray([93784,1,"𖹸"]),_qArray([93785,1,"𖹹"]),_qArray([93786,1,"𖹺"]),_qArray([93787,1,"𖹻"]),_qArray([93788,1,"𖹼"]),_qArray([93789,1,"𖹽"]),_qArray([93790,1,"𖹾"]),_qArray([93791,1,"𖹿"]),_qArray([_qArray([93792,93823]),2]),_qArray([_qArray([93824,93850]),2]),_qArray([_qArray([93851,93855]),3]),_qArray([93856,1,"𖺻"]),_qArray([93857,1,"𖺼"]),_qArray([93858,1,"𖺽"]),_qArray([93859,1,"𖺾"]),_qArray([93860,1,"𖺿"]),_qArray([93861,1,"𖻀"]),_qArray([93862,1,"𖻁"]),_qArray([93863,1,"𖻂"]),_qArray([93864,1,"𖻃"]),_qArray([93865,1,"𖻄"]),_qArray([93866,1,"𖻅"]),_qArray([93867,1,"𖻆"]),_qArray([93868,1,"𖻇"]),_qArray([93869,1,"𖻈"]),_qArray([93870,1,"𖻉"]),_qArray([93871,1,"𖻊"]),_qArray([93872,1,"𖻋"]),_qArray([93873,1,"𖻌"]),_qArray([93874,1,"𖻍"]),_qArray([93875,1,"𖻎"]),_qArray([93876,1,"𖻏"]),_qArray([93877,1,"𖻐"]),_qArray([93878,1,"𖻑"]),_qArray([93879,1,"𖻒"]),_qArray([93880,1,"𖻓"]),_qArray([_qArray([93881,93882]),3]),_qArray([_qArray([93883,93907]),2]),_qArray([_qArray([93908,93951]),3]),_qArray([_qArray([93952,94020]),2]),_qArray([_qArray([94021,94026]),2]),_qArray([_qArray([94027,94030]),3]),_qArray([94031,2]),_qArray([_qArray([94032,94078]),2]),_qArray([_qArray([94079,94087]),2]),_qArray([_qArray([94088,94094]),3]),_qArray([_qArray([94095,94111]),2]),_qArray([_qArray([94112,94175]),3]),_qArray([94176,2]),_qArray([94177,2]),_qArray([94178,2]),_qArray([94179,2]),_qArray([94180,2]),_qArray([_qArray([94181,94191]),3]),_qArray([_qArray([94192,94193]),2]),_qArray([_qArray([94194,94195]),2]),_qArray([_qArray([94196,94198]),2]),_qArray([_qArray([94199,94207]),3]),_qArray([_qArray([94208,100332]),2]),_qArray([_qArray([100333,100337]),2]),_qArray([_qArray([100338,100343]),2]),_qArray([_qArray([100344,100351]),2]),_qArray([_qArray([100352,101106]),2]),_qArray([_qArray([101107,101589]),2]),_qArray([_qArray([101590,101630]),3]),_qArray([101631,2]),_qArray([_qArray([101632,101640]),2]),_qArray([_qArray([101641,101662]),2]),_qArray([_qArray([101663,101759]),3]),_qArray([_qArray([101760,101874]),2]),_qArray([_qArray([101875,110575]),3]),_qArray([_qArray([110576,110579]),2]),_qArray([110580,3]),_qArray([_qArray([110581,110587]),2]),_qArray([110588,3]),_qArray([_qArray([110589,110590]),2]),_qArray([110591,3]),_qArray([_qArray([110592,110593]),2]),_qArray([_qArray([110594,110878]),2]),_qArray([_qArray([110879,110882]),2]),_qArray([_qArray([110883,110897]),3]),_qArray([110898,2]),_qArray([_qArray([110899,110927]),3]),_qArray([_qArray([110928,110930]),2]),_qArray([_qArray([110931,110932]),3]),_qArray([110933,2]),_qArray([_qArray([110934,110947]),3]),_qArray([_qArray([110948,110951]),2]),_qArray([_qArray([110952,110959]),3]),_qArray([_qArray([110960,111355]),2]),_qArray([_qArray([111356,113663]),3]),_qArray([_qArray([113664,113770]),2]),_qArray([_qArray([113771,113775]),3]),_qArray([_qArray([113776,113788]),2]),_qArray([_qArray([113789,113791]),3]),_qArray([_qArray([113792,113800]),2]),_qArray([_qArray([113801,113807]),3]),_qArray([_qArray([113808,113817]),2]),_qArray([_qArray([113818,113819]),3]),_qArray([113820,2]),_qArray([_qArray([113821,113822]),2]),_qArray([113823,2]),_qArray([_qArray([113824,113827]),7]),_qArray([_qArray([113828,117759]),3]),_qArray([_qArray([117760,117973]),2]),_qArray([117974,1,"a"]),_qArray([117975,1,"b"]),_qArray([117976,1,"c"]),_qArray([117977,1,"d"]),_qArray([117978,1,"e"]),_qArray([117979,1,"f"]),_qArray([117980,1,"g"]),_qArray([117981,1,"h"]),_qArray([117982,1,"i"]),_qArray([117983,1,"j"]),_qArray([117984,1,"k"]),_qArray([117985,1,"l"]),_qArray([117986,1,"m"]),_qArray([117987,1,"n"]),_qArray([117988,1,"o"]),_qArray([117989,1,"p"]),_qArray([117990,1,"q"]),_qArray([117991,1,"r"]),_qArray([117992,1,"s"]),_qArray([117993,1,"t"]),_qArray([117994,1,"u"]),_qArray([117995,1,"v"]),_qArray([117996,1,"w"]),_qArray([117997,1,"x"]),_qArray([117998,1,"y"]),_qArray([117999,1,"z"]),_qArray([118000,1,"0"]),_qArray([118001,1,"1"]),_qArray([118002,1,"2"]),_qArray([118003,1,"3"]),_qArray([118004,1,"4"]),_qArray([118005,1,"5"]),_qArray([118006,1,"6"]),_qArray([118007,1,"7"]),_qArray([118008,1,"8"]),_qArray([118009,1,"9"]),_qArray([_qArray([118010,118012]),2]),_qArray([_qArray([118013,118015]),3]),_qArray([_qArray([118016,118451]),2]),_qArray([_qArray([118452,118457]),3]),_qArray([_qArray([118458,118480]),2]),_qArray([_qArray([118481,118495]),3]),_qArray([_qArray([118496,118512]),2]),_qArray([_qArray([118513,118527]),3]),_qArray([_qArray([118528,118573]),2]),_qArray([_qArray([118574,118575]),3]),_qArray([_qArray([118576,118598]),2]),_qArray([_qArray([118599,118607]),3]),_qArray([_qArray([118608,118723]),2]),_qArray([_qArray([118724,118783]),3]),_qArray([_qArray([118784,119029]),2]),_qArray([_qArray([119030,119039]),3]),_qArray([_qArray([119040,119078]),2]),_qArray([_qArray([119079,119080]),3]),_qArray([119081,2]),_qArray([_qArray([119082,119133]),2]),_qArray([119134,1,"𝅗𝅥"]),_qArray([119135,1,"𝅘𝅥"]),_qArray([119136,1,"𝅘𝅥𝅮"]),_qArray([119137,1,"𝅘𝅥𝅯"]),_qArray([119138,1,"𝅘𝅥𝅰"]),_qArray([119139,1,"𝅘𝅥𝅱"]),_qArray([119140,1,"𝅘𝅥𝅲"]),_qArray([_qArray([119141,119154]),2]),_qArray([_qArray([119155,119162]),7]),_qArray([_qArray([119163,119226]),2]),_qArray([119227,1,"𝆹𝅥"]),_qArray([119228,1,"𝆺𝅥"]),_qArray([119229,1,"𝆹𝅥𝅮"]),_qArray([119230,1,"𝆺𝅥𝅮"]),_qArray([119231,1,"𝆹𝅥𝅯"]),_qArray([119232,1,"𝆺𝅥𝅯"]),_qArray([_qArray([119233,119261]),2]),_qArray([_qArray([119262,119272]),2]),_qArray([_qArray([119273,119274]),2]),_qArray([_qArray([119275,119295]),3]),_qArray([_qArray([119296,119365]),2]),_qArray([_qArray([119366,119487]),3]),_qArray([_qArray([119488,119507]),2]),_qArray([_qArray([119508,119519]),3]),_qArray([_qArray([119520,119539]),2]),_qArray([_qArray([119540,119551]),3]),_qArray([_qArray([119552,119638]),2]),_qArray([_qArray([119639,119647]),3]),_qArray([_qArray([119648,119665]),2]),_qArray([_qArray([119666,119672]),2]),_qArray([_qArray([119673,119807]),3]),_qArray([119808,1,"a"]),_qArray([119809,1,"b"]),_qArray([119810,1,"c"]),_qArray([119811,1,"d"]),_qArray([119812,1,"e"]),_qArray([119813,1,"f"]),_qArray([119814,1,"g"]),_qArray([119815,1,"h"]),_qArray([119816,1,"i"]),_qArray([119817,1,"j"]),_qArray([119818,1,"k"]),_qArray([119819,1,"l"]),_qArray([119820,1,"m"]),_qArray([119821,1,"n"]),_qArray([119822,1,"o"]),_qArray([119823,1,"p"]),_qArray([119824,1,"q"]),_qArray([119825,1,"r"]),_qArray([119826,1,"s"]),_qArray([119827,1,"t"]),_qArray([119828,1,"u"]),_qArray([119829,1,"v"]),_qArray([119830,1,"w"]),_qArray([119831,1,"x"]),_qArray([119832,1,"y"]),_qArray([119833,1,"z"]),_qArray([119834,1,"a"]),_qArray([119835,1,"b"]),_qArray([119836,1,"c"]),_qArray([119837,1,"d"]),_qArray([119838,1,"e"]),_qArray([119839,1,"f"]),_qArray([119840,1,"g"]),_qArray([119841,1,"h"]),_qArray([119842,1,"i"]),_qArray([119843,1,"j"]),_qArray([119844,1,"k"]),_qArray([119845,1,"l"]),_qArray([119846,1,"m"]),_qArray([119847,1,"n"]),_qArray([119848,1,"o"]),_qArray([119849,1,"p"]),_qArray([119850,1,"q"]),_qArray([119851,1,"r"]),_qArray([119852,1,"s"]),_qArray([119853,1,"t"]),_qArray([119854,1,"u"]),_qArray([119855,1,"v"]),_qArray([119856,1,"w"]),_qArray([119857,1,"x"]),_qArray([119858,1,"y"]),_qArray([119859,1,"z"]),_qArray([119860,1,"a"]),_qArray([119861,1,"b"]),_qArray([119862,1,"c"]),_qArray([119863,1,"d"]),_qArray([119864,1,"e"]),_qArray([119865,1,"f"]),_qArray([119866,1,"g"]),_qArray([119867,1,"h"]),_qArray([119868,1,"i"]),_qArray([119869,1,"j"]),_qArray([119870,1,"k"]),_qArray([119871,1,"l"]),_qArray([119872,1,"m"]),_qArray([119873,1,"n"]),_qArray([119874,1,"o"]),_qArray([119875,1,"p"]),_qArray([119876,1,"q"]),_qArray([119877,1,"r"]),_qArray([119878,1,"s"]),_qArray([119879,1,"t"]),_qArray([119880,1,"u"]),_qArray([119881,1,"v"]),_qArray([119882,1,"w"]),_qArray([119883,1,"x"]),_qArray([119884,1,"y"]),_qArray([119885,1,"z"]),_qArray([119886,1,"a"]),_qArray([119887,1,"b"]),_qArray([119888,1,"c"]),_qArray([119889,1,"d"]),_qArray([119890,1,"e"]),_qArray([119891,1,"f"]),_qArray([119892,1,"g"]),_qArray([119893,3]),_qArray([119894,1,"i"]),_qArray([119895,1,"j"]),_qArray([119896,1,"k"]),_qArray([119897,1,"l"]),_qArray([119898,1,"m"]),_qArray([119899,1,"n"]),_qArray([119900,1,"o"]),_qArray([119901,1,"p"]),_qArray([119902,1,"q"]),_qArray([119903,1,"r"]),_qArray([119904,1,"s"]),_qArray([119905,1,"t"]),_qArray([119906,1,"u"]),_qArray([119907,1,"v"]),_qArray([119908,1,"w"]),_qArray([119909,1,"x"]),_qArray([119910,1,"y"]),_qArray([119911,1,"z"]),_qArray([119912,1,"a"]),_qArray([119913,1,"b"]),_qArray([119914,1,"c"]),_qArray([119915,1,"d"]),_qArray([119916,1,"e"]),_qArray([119917,1,"f"]),_qArray([119918,1,"g"]),_qArray([119919,1,"h"]),_qArray([119920,1,"i"]),_qArray([119921,1,"j"]),_qArray([119922,1,"k"]),_qArray([119923,1,"l"]),_qArray([119924,1,"m"]),_qArray([119925,1,"n"]),_qArray([119926,1,"o"]),_qArray([119927,1,"p"]),_qArray([119928,1,"q"]),_qArray([119929,1,"r"]),_qArray([119930,1,"s"]),_qArray([119931,1,"t"]),_qArray([119932,1,"u"]),_qArray([119933,1,"v"]),_qArray([119934,1,"w"]),_qArray([119935,1,"x"]),_qArray([119936,1,"y"]),_qArray([119937,1,"z"]),_qArray([119938,1,"a"]),_qArray([119939,1,"b"]),_qArray([119940,1,"c"]),_qArray([119941,1,"d"]),_qArray([119942,1,"e"]),_qArray([119943,1,"f"]),_qArray([119944,1,"g"]),_qArray([119945,1,"h"]),_qArray([119946,1,"i"]),_qArray([119947,1,"j"]),_qArray([119948,1,"k"]),_qArray([119949,1,"l"]),_qArray([119950,1,"m"]),_qArray([119951,1,"n"]),_qArray([119952,1,"o"]),_qArray([119953,1,"p"]),_qArray([119954,1,"q"]),_qArray([119955,1,"r"]),_qArray([119956,1,"s"]),_qArray([119957,1,"t"]),_qArray([119958,1,"u"]),_qArray([119959,1,"v"]),_qArray([119960,1,"w"]),_qArray([119961,1,"x"]),_qArray([119962,1,"y"]),_qArray([119963,1,"z"]),_qArray([119964,1,"a"]),_qArray([119965,3]),_qArray([119966,1,"c"]),_qArray([119967,1,"d"]),_qArray([_qArray([119968,119969]),3]),_qArray([119970,1,"g"]),_qArray([_qArray([119971,119972]),3]),_qArray([119973,1,"j"]),_qArray([119974,1,"k"]),_qArray([_qArray([119975,119976]),3]),_qArray([119977,1,"n"]),_qArray([119978,1,"o"]),_qArray([119979,1,"p"]),_qArray([119980,1,"q"]),_qArray([119981,3]),_qArray([119982,1,"s"]),_qArray([119983,1,"t"]),_qArray([119984,1,"u"]),_qArray([119985,1,"v"]),_qArray([119986,1,"w"]),_qArray([119987,1,"x"]),_qArray([119988,1,"y"]),_qArray([119989,1,"z"]),_qArray([119990,1,"a"]),_qArray([119991,1,"b"]),_qArray([119992,1,"c"]),_qArray([119993,1,"d"]),_qArray([119994,3]),_qArray([119995,1,"f"]),_qArray([119996,3]),_qArray([119997,1,"h"]),_qArray([119998,1,"i"]),_qArray([119999,1,"j"]),_qArray([120000,1,"k"]),_qArray([120001,1,"l"]),_qArray([120002,1,"m"]),_qArray([120003,1,"n"]),_qArray([120004,3]),_qArray([120005,1,"p"]),_qArray([120006,1,"q"]),_qArray([120007,1,"r"]),_qArray([120008,1,"s"]),_qArray([120009,1,"t"]),_qArray([120010,1,"u"]),_qArray([120011,1,"v"]),_qArray([120012,1,"w"]),_qArray([120013,1,"x"]),_qArray([120014,1,"y"]),_qArray([120015,1,"z"]),_qArray([120016,1,"a"]),_qArray([120017,1,"b"]),_qArray([120018,1,"c"]),_qArray([120019,1,"d"]),_qArray([120020,1,"e"]),_qArray([120021,1,"f"]),_qArray([120022,1,"g"]),_qArray([120023,1,"h"]),_qArray([120024,1,"i"]),_qArray([120025,1,"j"]),_qArray([120026,1,"k"]),_qArray([120027,1,"l"]),_qArray([120028,1,"m"]),_qArray([120029,1,"n"]),_qArray([120030,1,"o"]),_qArray([120031,1,"p"]),_qArray([120032,1,"q"]),_qArray([120033,1,"r"]),_qArray([120034,1,"s"]),_qArray([120035,1,"t"]),_qArray([120036,1,"u"]),_qArray([120037,1,"v"]),_qArray([120038,1,"w"]),_qArray([120039,1,"x"]),_qArray([120040,1,"y"]),_qArray([120041,1,"z"]),_qArray([120042,1,"a"]),_qArray([120043,1,"b"]),_qArray([120044,1,"c"]),_qArray([120045,1,"d"]),_qArray([120046,1,"e"]),_qArray([120047,1,"f"]),_qArray([120048,1,"g"]),_qArray([120049,1,"h"]),_qArray([120050,1,"i"]),_qArray([120051,1,"j"]),_qArray([120052,1,"k"]),_qArray([120053,1,"l"]),_qArray([120054,1,"m"]),_qArray([120055,1,"n"]),_qArray([120056,1,"o"]),_qArray([120057,1,"p"]),_qArray([120058,1,"q"]),_qArray([120059,1,"r"]),_qArray([120060,1,"s"]),_qArray([120061,1,"t"]),_qArray([120062,1,"u"]),_qArray([120063,1,"v"]),_qArray([120064,1,"w"]),_qArray([120065,1,"x"]),_qArray([120066,1,"y"]),_qArray([120067,1,"z"]),_qArray([120068,1,"a"]),_qArray([120069,1,"b"]),_qArray([120070,3]),_qArray([120071,1,"d"]),_qArray([120072,1,"e"]),_qArray([120073,1,"f"]),_qArray([120074,1,"g"]),_qArray([_qArray([120075,120076]),3]),_qArray([120077,1,"j"]),_qArray([120078,1,"k"]),_qArray([120079,1,"l"]),_qArray([120080,1,"m"]),_qArray([120081,1,"n"]),_qArray([120082,1,"o"]),_qArray([120083,1,"p"]),_qArray([120084,1,"q"]),_qArray([120085,3]),_qArray([120086,1,"s"]),_qArray([120087,1,"t"]),_qArray([120088,1,"u"]),_qArray([120089,1,"v"]),_qArray([120090,1,"w"]),_qArray([120091,1,"x"]),_qArray([120092,1,"y"]),_qArray([120093,3]),_qArray([120094,1,"a"]),_qArray([120095,1,"b"]),_qArray([120096,1,"c"]),_qArray([120097,1,"d"]),_qArray([120098,1,"e"]),_qArray([120099,1,"f"]),_qArray([120100,1,"g"]),_qArray([120101,1,"h"]),_qArray([120102,1,"i"]),_qArray([120103,1,"j"]),_qArray([120104,1,"k"]),_qArray([120105,1,"l"]),_qArray([120106,1,"m"]),_qArray([120107,1,"n"]),_qArray([120108,1,"o"]),_qArray([120109,1,"p"]),_qArray([120110,1,"q"]),_qArray([120111,1,"r"]),_qArray([120112,1,"s"]),_qArray([120113,1,"t"]),_qArray([120114,1,"u"]),_qArray([120115,1,"v"]),_qArray([120116,1,"w"]),_qArray([120117,1,"x"]),_qArray([120118,1,"y"]),_qArray([120119,1,"z"]),_qArray([120120,1,"a"]),_qArray([120121,1,"b"]),_qArray([120122,3]),_qArray([120123,1,"d"]),_qArray([120124,1,"e"]),_qArray([120125,1,"f"]),_qArray([120126,1,"g"]),_qArray([120127,3]),_qArray([120128,1,"i"]),_qArray([120129,1,"j"]),_qArray([120130,1,"k"]),_qArray([120131,1,"l"]),_qArray([120132,1,"m"]),_qArray([120133,3]),_qArray([120134,1,"o"]),_qArray([_qArray([120135,120137]),3]),_qArray([120138,1,"s"]),_qArray([120139,1,"t"]),_qArray([120140,1,"u"]),_qArray([120141,1,"v"]),_qArray([120142,1,"w"]),_qArray([120143,1,"x"]),_qArray([120144,1,"y"]),_qArray([120145,3]),_qArray([120146,1,"a"]),_qArray([120147,1,"b"]),_qArray([120148,1,"c"]),_qArray([120149,1,"d"]),_qArray([120150,1,"e"]),_qArray([120151,1,"f"]),_qArray([120152,1,"g"]),_qArray([120153,1,"h"]),_qArray([120154,1,"i"]),_qArray([120155,1,"j"]),_qArray([120156,1,"k"]),_qArray([120157,1,"l"]),_qArray([120158,1,"m"]),_qArray([120159,1,"n"]),_qArray([120160,1,"o"]),_qArray([120161,1,"p"]),_qArray([120162,1,"q"]),_qArray([120163,1,"r"]),_qArray([120164,1,"s"]),_qArray([120165,1,"t"]),_qArray([120166,1,"u"]),_qArray([120167,1,"v"]),_qArray([120168,1,"w"]),_qArray([120169,1,"x"]),_qArray([120170,1,"y"]),_qArray([120171,1,"z"]),_qArray([120172,1,"a"]),_qArray([120173,1,"b"]),_qArray([120174,1,"c"]),_qArray([120175,1,"d"]),_qArray([120176,1,"e"]),_qArray([120177,1,"f"]),_qArray([120178,1,"g"]),_qArray([120179,1,"h"]),_qArray([120180,1,"i"]),_qArray([120181,1,"j"]),_qArray([120182,1,"k"]),_qArray([120183,1,"l"]),_qArray([120184,1,"m"]),_qArray([120185,1,"n"]),_qArray([120186,1,"o"]),_qArray([120187,1,"p"]),_qArray([120188,1,"q"]),_qArray([120189,1,"r"]),_qArray([120190,1,"s"]),_qArray([120191,1,"t"]),_qArray([120192,1,"u"]),_qArray([120193,1,"v"]),_qArray([120194,1,"w"]),_qArray([120195,1,"x"]),_qArray([120196,1,"y"]),_qArray([120197,1,"z"]),_qArray([120198,1,"a"]),_qArray([120199,1,"b"]),_qArray([120200,1,"c"]),_qArray([120201,1,"d"]),_qArray([120202,1,"e"]),_qArray([120203,1,"f"]),_qArray([120204,1,"g"]),_qArray([120205,1,"h"]),_qArray([120206,1,"i"]),_qArray([120207,1,"j"]),_qArray([120208,1,"k"]),_qArray([120209,1,"l"]),_qArray([120210,1,"m"]),_qArray([120211,1,"n"]),_qArray([120212,1,"o"]),_qArray([120213,1,"p"]),_qArray([120214,1,"q"]),_qArray([120215,1,"r"]),_qArray([120216,1,"s"]),_qArray([120217,1,"t"]),_qArray([120218,1,"u"]),_qArray([120219,1,"v"]),_qArray([120220,1,"w"]),_qArray([120221,1,"x"]),_qArray([120222,1,"y"]),_qArray([120223,1,"z"]),_qArray([120224,1,"a"]),_qArray([120225,1,"b"]),_qArray([120226,1,"c"]),_qArray([120227,1,"d"]),_qArray([120228,1,"e"]),_qArray([120229,1,"f"]),_qArray([120230,1,"g"]),_qArray([120231,1,"h"]),_qArray([120232,1,"i"]),_qArray([120233,1,"j"]),_qArray([120234,1,"k"]),_qArray([120235,1,"l"]),_qArray([120236,1,"m"]),_qArray([120237,1,"n"]),_qArray([120238,1,"o"]),_qArray([120239,1,"p"]),_qArray([120240,1,"q"]),_qArray([120241,1,"r"]),_qArray([120242,1,"s"]),_qArray([120243,1,"t"]),_qArray([120244,1,"u"]),_qArray([120245,1,"v"]),_qArray([120246,1,"w"]),_qArray([120247,1,"x"]),_qArray([120248,1,"y"]),_qArray([120249,1,"z"]),_qArray([120250,1,"a"]),_qArray([120251,1,"b"]),_qArray([120252,1,"c"]),_qArray([120253,1,"d"]),_qArray([120254,1,"e"]),_qArray([120255,1,"f"]),_qArray([120256,1,"g"]),_qArray([120257,1,"h"]),_qArray([120258,1,"i"]),_qArray([120259,1,"j"]),_qArray([120260,1,"k"]),_qArray([120261,1,"l"]),_qArray([120262,1,"m"]),_qArray([120263,1,"n"]),_qArray([120264,1,"o"]),_qArray([120265,1,"p"]),_qArray([120266,1,"q"]),_qArray([120267,1,"r"]),_qArray([120268,1,"s"]),_qArray([120269,1,"t"]),_qArray([120270,1,"u"]),_qArray([120271,1,"v"]),_qArray([120272,1,"w"]),_qArray([120273,1,"x"]),_qArray([120274,1,"y"]),_qArray([120275,1,"z"]),_qArray([120276,1,"a"]),_qArray([120277,1,"b"]),_qArray([120278,1,"c"]),_qArray([120279,1,"d"]),_qArray([120280,1,"e"]),_qArray([120281,1,"f"]),_qArray([120282,1,"g"]),_qArray([120283,1,"h"]),_qArray([120284,1,"i"]),_qArray([120285,1,"j"]),_qArray([120286,1,"k"]),_qArray([120287,1,"l"]),_qArray([120288,1,"m"]),_qArray([120289,1,"n"]),_qArray([120290,1,"o"]),_qArray([120291,1,"p"]),_qArray([120292,1,"q"]),_qArray([120293,1,"r"]),_qArray([120294,1,"s"]),_qArray([120295,1,"t"]),_qArray([120296,1,"u"]),_qArray([120297,1,"v"]),_qArray([120298,1,"w"]),_qArray([120299,1,"x"]),_qArray([120300,1,"y"]),_qArray([120301,1,"z"]),_qArray([120302,1,"a"]),_qArray([120303,1,"b"]),_qArray([120304,1,"c"]),_qArray([120305,1,"d"]),_qArray([120306,1,"e"]),_qArray([120307,1,"f"]),_qArray([120308,1,"g"]),_qArray([120309,1,"h"]),_qArray([120310,1,"i"]),_qArray([120311,1,"j"]),_qArray([120312,1,"k"]),_qArray([120313,1,"l"]),_qArray([120314,1,"m"]),_qArray([120315,1,"n"]),_qArray([120316,1,"o"]),_qArray([120317,1,"p"]),_qArray([120318,1,"q"]),_qArray([120319,1,"r"]),_qArray([120320,1,"s"]),_qArray([120321,1,"t"]),_qArray([120322,1,"u"]),_qArray([120323,1,"v"]),_qArray([120324,1,"w"]),_qArray([120325,1,"x"]),_qArray([120326,1,"y"]),_qArray([120327,1,"z"]),_qArray([120328,1,"a"]),_qArray([120329,1,"b"]),_qArray([120330,1,"c"]),_qArray([120331,1,"d"]),_qArray([120332,1,"e"]),_qArray([120333,1,"f"]),_qArray([120334,1,"g"]),_qArray([120335,1,"h"]),_qArray([120336,1,"i"]),_qArray([120337,1,"j"]),_qArray([120338,1,"k"]),_qArray([120339,1,"l"]),_qArray([120340,1,"m"]),_qArray([120341,1,"n"]),_qArray([120342,1,"o"]),_qArray([120343,1,"p"]),_qArray([120344,1,"q"]),_qArray([120345,1,"r"]),_qArray([120346,1,"s"]),_qArray([120347,1,"t"]),_qArray([120348,1,"u"]),_qArray([120349,1,"v"]),_qArray([120350,1,"w"]),_qArray([120351,1,"x"]),_qArray([120352,1,"y"]),_qArray([120353,1,"z"]),_qArray([120354,1,"a"]),_qArray([120355,1,"b"]),_qArray([120356,1,"c"]),_qArray([120357,1,"d"]),_qArray([120358,1,"e"]),_qArray([120359,1,"f"]),_qArray([120360,1,"g"]),_qArray([120361,1,"h"]),_qArray([120362,1,"i"]),_qArray([120363,1,"j"]),_qArray([120364,1,"k"]),_qArray([120365,1,"l"]),_qArray([120366,1,"m"]),_qArray([120367,1,"n"]),_qArray([120368,1,"o"]),_qArray([120369,1,"p"]),_qArray([120370,1,"q"]),_qArray([120371,1,"r"]),_qArray([120372,1,"s"]),_qArray([120373,1,"t"]),_qArray([120374,1,"u"]),_qArray([120375,1,"v"]),_qArray([120376,1,"w"]),_qArray([120377,1,"x"]),_qArray([120378,1,"y"]),_qArray([120379,1,"z"]),_qArray([120380,1,"a"]),_qArray([120381,1,"b"]),_qArray([120382,1,"c"]),_qArray([120383,1,"d"]),_qArray([120384,1,"e"]),_qArray([120385,1,"f"]),_qArray([120386,1,"g"]),_qArray([120387,1,"h"]),_qArray([120388,1,"i"]),_qArray([120389,1,"j"]),_qArray([120390,1,"k"]),_qArray([120391,1,"l"]),_qArray([120392,1,"m"]),_qArray([120393,1,"n"]),_qArray([120394,1,"o"]),_qArray([120395,1,"p"]),_qArray([120396,1,"q"]),_qArray([120397,1,"r"]),_qArray([120398,1,"s"]),_qArray([120399,1,"t"]),_qArray([120400,1,"u"]),_qArray([120401,1,"v"]),_qArray([120402,1,"w"]),_qArray([120403,1,"x"]),_qArray([120404,1,"y"]),_qArray([120405,1,"z"]),_qArray([120406,1,"a"]),_qArray([120407,1,"b"]),_qArray([120408,1,"c"]),_qArray([120409,1,"d"]),_qArray([120410,1,"e"]),_qArray([120411,1,"f"]),_qArray([120412,1,"g"]),_qArray([120413,1,"h"]),_qArray([120414,1,"i"]),_qArray([120415,1,"j"]),_qArray([120416,1,"k"]),_qArray([120417,1,"l"]),_qArray([120418,1,"m"]),_qArray([120419,1,"n"]),_qArray([120420,1,"o"]),_qArray([120421,1,"p"]),_qArray([120422,1,"q"]),_qArray([120423,1,"r"]),_qArray([120424,1,"s"]),_qArray([120425,1,"t"]),_qArray([120426,1,"u"]),_qArray([120427,1,"v"]),_qArray([120428,1,"w"]),_qArray([120429,1,"x"]),_qArray([120430,1,"y"]),_qArray([120431,1,"z"]),_qArray([120432,1,"a"]),_qArray([120433,1,"b"]),_qArray([120434,1,"c"]),_qArray([120435,1,"d"]),_qArray([120436,1,"e"]),_qArray([120437,1,"f"]),_qArray([120438,1,"g"]),_qArray([120439,1,"h"]),_qArray([120440,1,"i"]),_qArray([120441,1,"j"]),_qArray([120442,1,"k"]),_qArray([120443,1,"l"]),_qArray([120444,1,"m"]),_qArray([120445,1,"n"]),_qArray([120446,1,"o"]),_qArray([120447,1,"p"]),_qArray([120448,1,"q"]),_qArray([120449,1,"r"]),_qArray([120450,1,"s"]),_qArray([120451,1,"t"]),_qArray([120452,1,"u"]),_qArray([120453,1,"v"]),_qArray([120454,1,"w"]),_qArray([120455,1,"x"]),_qArray([120456,1,"y"]),_qArray([120457,1,"z"]),_qArray([120458,1,"a"]),_qArray([120459,1,"b"]),_qArray([120460,1,"c"]),_qArray([120461,1,"d"]),_qArray([120462,1,"e"]),_qArray([120463,1,"f"]),_qArray([120464,1,"g"]),_qArray([120465,1,"h"]),_qArray([120466,1,"i"]),_qArray([120467,1,"j"]),_qArray([120468,1,"k"]),_qArray([120469,1,"l"]),_qArray([120470,1,"m"]),_qArray([120471,1,"n"]),_qArray([120472,1,"o"]),_qArray([120473,1,"p"]),_qArray([120474,1,"q"]),_qArray([120475,1,"r"]),_qArray([120476,1,"s"]),_qArray([120477,1,"t"]),_qArray([120478,1,"u"]),_qArray([120479,1,"v"]),_qArray([120480,1,"w"]),_qArray([120481,1,"x"]),_qArray([120482,1,"y"]),_qArray([120483,1,"z"]),_qArray([120484,1,"ı"]),_qArray([120485,1,"ȷ"]),_qArray([_qArray([120486,120487]),3]),_qArray([120488,1,"α"]),_qArray([120489,1,"β"]),_qArray([120490,1,"γ"]),_qArray([120491,1,"δ"]),_qArray([120492,1,"ε"]),_qArray([120493,1,"ζ"]),_qArray([120494,1,"η"]),_qArray([120495,1,"θ"]),_qArray([120496,1,"ι"]),_qArray([120497,1,"κ"]),_qArray([120498,1,"λ"]),_qArray([120499,1,"μ"]),_qArray([120500,1,"ν"]),_qArray([120501,1,"ξ"]),_qArray([120502,1,"ο"]),_qArray([120503,1,"π"]),_qArray([120504,1,"ρ"]),_qArray([120505,1,"θ"]),_qArray([120506,1,"σ"]),_qArray([120507,1,"τ"]),_qArray([120508,1,"υ"]),_qArray([120509,1,"φ"]),_qArray([120510,1,"χ"]),_qArray([120511,1,"ψ"]),_qArray([120512,1,"ω"]),_qArray([120513,1,"∇"]),_qArray([120514,1,"α"]),_qArray([120515,1,"β"]),_qArray([120516,1,"γ"]),_qArray([120517,1,"δ"]),_qArray([120518,1,"ε"]),_qArray([120519,1,"ζ"]),_qArray([120520,1,"η"]),_qArray([120521,1,"θ"]),_qArray([120522,1,"ι"]),_qArray([120523,1,"κ"]),_qArray([120524,1,"λ"]),_qArray([120525,1,"μ"]),_qArray([120526,1,"ν"]),_qArray([120527,1,"ξ"]),_qArray([120528,1,"ο"]),_qArray([120529,1,"π"]),_qArray([120530,1,"ρ"]),_qArray([_qArray([120531,120532]),1,"σ"]),_qArray([120533,1,"τ"]),_qArray([120534,1,"υ"]),_qArray([120535,1,"φ"]),_qArray([120536,1,"χ"]),_qArray([120537,1,"ψ"]),_qArray([120538,1,"ω"]),_qArray([120539,1,"∂"]),_qArray([120540,1,"ε"]),_qArray([120541,1,"θ"]),_qArray([120542,1,"κ"]),_qArray([120543,1,"φ"]),_qArray([120544,1,"ρ"]),_qArray([120545,1,"π"]),_qArray([120546,1,"α"]),_qArray([120547,1,"β"]),_qArray([120548,1,"γ"]),_qArray([120549,1,"δ"]),_qArray([120550,1,"ε"]),_qArray([120551,1,"ζ"]),_qArray([120552,1,"η"]),_qArray([120553,1,"θ"]),_qArray([120554,1,"ι"]),_qArray([120555,1,"κ"]),_qArray([120556,1,"λ"]),_qArray([120557,1,"μ"]),_qArray([120558,1,"ν"]),_qArray([120559,1,"ξ"]),_qArray([120560,1,"ο"]),_qArray([120561,1,"π"]),_qArray([120562,1,"ρ"]),_qArray([120563,1,"θ"]),_qArray([120564,1,"σ"]),_qArray([120565,1,"τ"]),_qArray([120566,1,"υ"]),_qArray([120567,1,"φ"]),_qArray([120568,1,"χ"]),_qArray([120569,1,"ψ"]),_qArray([120570,1,"ω"]),_qArray([120571,1,"∇"]),_qArray([120572,1,"α"]),_qArray([120573,1,"β"]),_qArray([120574,1,"γ"]),_qArray([120575,1,"δ"]),_qArray([120576,1,"ε"]),_qArray([120577,1,"ζ"]),_qArray([120578,1,"η"]),_qArray([120579,1,"θ"]),_qArray([120580,1,"ι"]),_qArray([120581,1,"κ"]),_qArray([120582,1,"λ"]),_qArray([120583,1,"μ"]),_qArray([120584,1,"ν"]),_qArray([120585,1,"ξ"]),_qArray([120586,1,"ο"]),_qArray([120587,1,"π"]),_qArray([120588,1,"ρ"]),_qArray([_qArray([120589,120590]),1,"σ"]),_qArray([120591,1,"τ"]),_qArray([120592,1,"υ"]),_qArray([120593,1,"φ"]),_qArray([120594,1,"χ"]),_qArray([120595,1,"ψ"]),_qArray([120596,1,"ω"]),_qArray([120597,1,"∂"]),_qArray([120598,1,"ε"]),_qArray([120599,1,"θ"]),_qArray([120600,1,"κ"]),_qArray([120601,1,"φ"]),_qArray([120602,1,"ρ"]),_qArray([120603,1,"π"]),_qArray([120604,1,"α"]),_qArray([120605,1,"β"]),_qArray([120606,1,"γ"]),_qArray([120607,1,"δ"]),_qArray([120608,1,"ε"]),_qArray([120609,1,"ζ"]),_qArray([120610,1,"η"]),_qArray([120611,1,"θ"]),_qArray([120612,1,"ι"]),_qArray([120613,1,"κ"]),_qArray([120614,1,"λ"]),_qArray([120615,1,"μ"]),_qArray([120616,1,"ν"]),_qArray([120617,1,"ξ"]),_qArray([120618,1,"ο"]),_qArray([120619,1,"π"]),_qArray([120620,1,"ρ"]),_qArray([120621,1,"θ"]),_qArray([120622,1,"σ"]),_qArray([120623,1,"τ"]),_qArray([120624,1,"υ"]),_qArray([120625,1,"φ"]),_qArray([120626,1,"χ"]),_qArray([120627,1,"ψ"]),_qArray([120628,1,"ω"]),_qArray([120629,1,"∇"]),_qArray([120630,1,"α"]),_qArray([120631,1,"β"]),_qArray([120632,1,"γ"]),_qArray([120633,1,"δ"]),_qArray([120634,1,"ε"]),_qArray([120635,1,"ζ"]),_qArray([120636,1,"η"]),_qArray([120637,1,"θ"]),_qArray([120638,1,"ι"]),_qArray([120639,1,"κ"]),_qArray([120640,1,"λ"]),_qArray([120641,1,"μ"]),_qArray([120642,1,"ν"]),_qArray([120643,1,"ξ"]),_qArray([120644,1,"ο"]),_qArray([120645,1,"π"]),_qArray([120646,1,"ρ"]),_qArray([_qArray([120647,120648]),1,"σ"]),_qArray([120649,1,"τ"]),_qArray([120650,1,"υ"]),_qArray([120651,1,"φ"]),_qArray([120652,1,"χ"]),_qArray([120653,1,"ψ"]),_qArray([120654,1,"ω"]),_qArray([120655,1,"∂"]),_qArray([120656,1,"ε"]),_qArray([120657,1,"θ"]),_qArray([120658,1,"κ"]),_qArray([120659,1,"φ"]),_qArray([120660,1,"ρ"]),_qArray([120661,1,"π"]),_qArray([120662,1,"α"]),_qArray([120663,1,"β"]),_qArray([120664,1,"γ"]),_qArray([120665,1,"δ"]),_qArray([120666,1,"ε"]),_qArray([120667,1,"ζ"]),_qArray([120668,1,"η"]),_qArray([120669,1,"θ"]),_qArray([120670,1,"ι"]),_qArray([120671,1,"κ"]),_qArray([120672,1,"λ"]),_qArray([120673,1,"μ"]),_qArray([120674,1,"ν"]),_qArray([120675,1,"ξ"]),_qArray([120676,1,"ο"]),_qArray([120677,1,"π"]),_qArray([120678,1,"ρ"]),_qArray([120679,1,"θ"]),_qArray([120680,1,"σ"]),_qArray([120681,1,"τ"]),_qArray([120682,1,"υ"]),_qArray([120683,1,"φ"]),_qArray([120684,1,"χ"]),_qArray([120685,1,"ψ"]),_qArray([120686,1,"ω"]),_qArray([120687,1,"∇"]),_qArray([120688,1,"α"]),_qArray([120689,1,"β"]),_qArray([120690,1,"γ"]),_qArray([120691,1,"δ"]),_qArray([120692,1,"ε"]),_qArray([120693,1,"ζ"]),_qArray([120694,1,"η"]),_qArray([120695,1,"θ"]),_qArray([120696,1,"ι"]),_qArray([120697,1,"κ"]),_qArray([120698,1,"λ"]),_qArray([120699,1,"μ"]),_qArray([120700,1,"ν"]),_qArray([120701,1,"ξ"]),_qArray([120702,1,"ο"]),_qArray([120703,1,"π"]),_qArray([120704,1,"ρ"]),_qArray([_qArray([120705,120706]),1,"σ"]),_qArray([120707,1,"τ"]),_qArray([120708,1,"υ"]),_qArray([120709,1,"φ"]),_qArray([120710,1,"χ"]),_qArray([120711,1,"ψ"]),_qArray([120712,1,"ω"]),_qArray([120713,1,"∂"]),_qArray([120714,1,"ε"]),_qArray([120715,1,"θ"]),_qArray([120716,1,"κ"]),_qArray([120717,1,"φ"]),_qArray([120718,1,"ρ"]),_qArray([120719,1,"π"]),_qArray([120720,1,"α"]),_qArray([120721,1,"β"]),_qArray([120722,1,"γ"]),_qArray([120723,1,"δ"]),_qArray([120724,1,"ε"]),_qArray([120725,1,"ζ"]),_qArray([120726,1,"η"]),_qArray([120727,1,"θ"]),_qArray([120728,1,"ι"]),_qArray([120729,1,"κ"]),_qArray([120730,1,"λ"]),_qArray([120731,1,"μ"]),_qArray([120732,1,"ν"]),_qArray([120733,1,"ξ"]),_qArray([120734,1,"ο"]),_qArray([120735,1,"π"]),_qArray([120736,1,"ρ"]),_qArray([120737,1,"θ"]),_qArray([120738,1,"σ"]),_qArray([120739,1,"τ"]),_qArray([120740,1,"υ"]),_qArray([120741,1,"φ"]),_qArray([120742,1,"χ"]),_qArray([120743,1,"ψ"]),_qArray([120744,1,"ω"]),_qArray([120745,1,"∇"]),_qArray([120746,1,"α"]),_qArray([120747,1,"β"]),_qArray([120748,1,"γ"]),_qArray([120749,1,"δ"]),_qArray([120750,1,"ε"]),_qArray([120751,1,"ζ"]),_qArray([120752,1,"η"]),_qArray([120753,1,"θ"]),_qArray([120754,1,"ι"]),_qArray([120755,1,"κ"]),_qArray([120756,1,"λ"]),_qArray([120757,1,"μ"]),_qArray([120758,1,"ν"]),_qArray([120759,1,"ξ"]),_qArray([120760,1,"ο"]),_qArray([120761,1,"π"]),_qArray([120762,1,"ρ"]),_qArray([_qArray([120763,120764]),1,"σ"]),_qArray([120765,1,"τ"]),_qArray([120766,1,"υ"]),_qArray([120767,1,"φ"]),_qArray([120768,1,"χ"]),_qArray([120769,1,"ψ"]),_qArray([120770,1,"ω"]),_qArray([120771,1,"∂"]),_qArray([120772,1,"ε"]),_qArray([120773,1,"θ"]),_qArray([120774,1,"κ"]),_qArray([120775,1,"φ"]),_qArray([120776,1,"ρ"]),_qArray([120777,1,"π"]),_qArray([_qArray([120778,120779]),1,"ϝ"]),_qArray([_qArray([120780,120781]),3]),_qArray([120782,1,"0"]),_qArray([120783,1,"1"]),_qArray([120784,1,"2"]),_qArray([120785,1,"3"]),_qArray([120786,1,"4"]),_qArray([120787,1,"5"]),_qArray([120788,1,"6"]),_qArray([120789,1,"7"]),_qArray([120790,1,"8"]),_qArray([120791,1,"9"]),_qArray([120792,1,"0"]),_qArray([120793,1,"1"]),_qArray([120794,1,"2"]),_qArray([120795,1,"3"]),_qArray([120796,1,"4"]),_qArray([120797,1,"5"]),_qArray([120798,1,"6"]),_qArray([120799,1,"7"]),_qArray([120800,1,"8"]),_qArray([120801,1,"9"]),_qArray([120802,1,"0"]),_qArray([120803,1,"1"]),_qArray([120804,1,"2"]),_qArray([120805,1,"3"]),_qArray([120806,1,"4"]),_qArray([120807,1,"5"]),_qArray([120808,1,"6"]),_qArray([120809,1,"7"]),_qArray([120810,1,"8"]),_qArray([120811,1,"9"]),_qArray([120812,1,"0"]),_qArray([120813,1,"1"]),_qArray([120814,1,"2"]),_qArray([120815,1,"3"]),_qArray([120816,1,"4"]),_qArray([120817,1,"5"]),_qArray([120818,1,"6"]),_qArray([120819,1,"7"]),_qArray([120820,1,"8"]),_qArray([120821,1,"9"]),_qArray([120822,1,"0"]),_qArray([120823,1,"1"]),_qArray([120824,1,"2"]),_qArray([120825,1,"3"]),_qArray([120826,1,"4"]),_qArray([120827,1,"5"]),_qArray([120828,1,"6"]),_qArray([120829,1,"7"]),_qArray([120830,1,"8"]),_qArray([120831,1,"9"]),_qArray([_qArray([120832,121343]),2]),_qArray([_qArray([121344,121398]),2]),_qArray([_qArray([121399,121402]),2]),_qArray([_qArray([121403,121452]),2]),_qArray([_qArray([121453,121460]),2]),_qArray([121461,2]),_qArray([_qArray([121462,121475]),2]),_qArray([121476,2]),_qArray([_qArray([121477,121483]),2]),_qArray([_qArray([121484,121498]),3]),_qArray([_qArray([121499,121503]),2]),_qArray([121504,3]),_qArray([_qArray([121505,121519]),2]),_qArray([_qArray([121520,122623]),3]),_qArray([_qArray([122624,122654]),2]),_qArray([_qArray([122655,122660]),3]),_qArray([_qArray([122661,122666]),2]),_qArray([_qArray([122667,122879]),3]),_qArray([_qArray([122880,122886]),2]),_qArray([122887,3]),_qArray([_qArray([122888,122904]),2]),_qArray([_qArray([122905,122906]),3]),_qArray([_qArray([122907,122913]),2]),_qArray([122914,3]),_qArray([_qArray([122915,122916]),2]),_qArray([122917,3]),_qArray([_qArray([122918,122922]),2]),_qArray([_qArray([122923,122927]),3]),_qArray([122928,1,"а"]),_qArray([122929,1,"б"]),_qArray([122930,1,"в"]),_qArray([122931,1,"г"]),_qArray([122932,1,"д"]),_qArray([122933,1,"е"]),_qArray([122934,1,"ж"]),_qArray([122935,1,"з"]),_qArray([122936,1,"и"]),_qArray([122937,1,"к"]),_qArray([122938,1,"л"]),_qArray([122939,1,"м"]),_qArray([122940,1,"о"]),_qArray([122941,1,"п"]),_qArray([122942,1,"р"]),_qArray([122943,1,"с"]),_qArray([122944,1,"т"]),_qArray([122945,1,"у"]),_qArray([122946,1,"ф"]),_qArray([122947,1,"х"]),_qArray([122948,1,"ц"]),_qArray([122949,1,"ч"]),_qArray([122950,1,"ш"]),_qArray([122951,1,"ы"]),_qArray([122952,1,"э"]),_qArray([122953,1,"ю"]),_qArray([122954,1,"ꚉ"]),_qArray([122955,1,"ә"]),_qArray([122956,1,"і"]),_qArray([122957,1,"ј"]),_qArray([122958,1,"ө"]),_qArray([122959,1,"ү"]),_qArray([122960,1,"ӏ"]),_qArray([122961,1,"а"]),_qArray([122962,1,"б"]),_qArray([122963,1,"в"]),_qArray([122964,1,"г"]),_qArray([122965,1,"д"]),_qArray([122966,1,"е"]),_qArray([122967,1,"ж"]),_qArray([122968,1,"з"]),_qArray([122969,1,"и"]),_qArray([122970,1,"к"]),_qArray([122971,1,"л"]),_qArray([122972,1,"о"]),_qArray([122973,1,"п"]),_qArray([122974,1,"с"]),_qArray([122975,1,"у"]),_qArray([122976,1,"ф"]),_qArray([122977,1,"х"]),_qArray([122978,1,"ц"]),_qArray([122979,1,"ч"]),_qArray([122980,1,"ш"]),_qArray([122981,1,"ъ"]),_qArray([122982,1,"ы"]),_qArray([122983,1,"ґ"]),_qArray([122984,1,"і"]),_qArray([122985,1,"ѕ"]),_qArray([122986,1,"џ"]),_qArray([122987,1,"ҫ"]),_qArray([122988,1,"ꙑ"]),_qArray([122989,1,"ұ"]),_qArray([_qArray([122990,123022]),3]),_qArray([123023,2]),_qArray([_qArray([123024,123135]),3]),_qArray([_qArray([123136,123180]),2]),_qArray([_qArray([123181,123183]),3]),_qArray([_qArray([123184,123197]),2]),_qArray([_qArray([123198,123199]),3]),_qArray([_qArray([123200,123209]),2]),_qArray([_qArray([123210,123213]),3]),_qArray([123214,2]),_qArray([123215,2]),_qArray([_qArray([123216,123535]),3]),_qArray([_qArray([123536,123566]),2]),_qArray([_qArray([123567,123583]),3]),_qArray([_qArray([123584,123641]),2]),_qArray([_qArray([123642,123646]),3]),_qArray([123647,2]),_qArray([_qArray([123648,124111]),3]),_qArray([_qArray([124112,124153]),2]),_qArray([_qArray([124154,124367]),3]),_qArray([_qArray([124368,124410]),2]),_qArray([_qArray([124411,124414]),3]),_qArray([124415,2]),_qArray([_qArray([124416,124607]),3]),_qArray([_qArray([124608,124638]),2]),_qArray([124639,3]),_qArray([_qArray([124640,124661]),2]),_qArray([_qArray([124662,124669]),3]),_qArray([_qArray([124670,124671]),2]),_qArray([_qArray([124672,124895]),3]),_qArray([_qArray([124896,124902]),2]),_qArray([124903,3]),_qArray([_qArray([124904,124907]),2]),_qArray([124908,3]),_qArray([_qArray([124909,124910]),2]),_qArray([124911,3]),_qArray([_qArray([124912,124926]),2]),_qArray([124927,3]),_qArray([_qArray([124928,125124]),2]),_qArray([_qArray([125125,125126]),3]),_qArray([_qArray([125127,125135]),2]),_qArray([_qArray([125136,125142]),2]),_qArray([_qArray([125143,125183]),3]),_qArray([125184,1,"𞤢"]),_qArray([125185,1,"𞤣"]),_qArray([125186,1,"𞤤"]),_qArray([125187,1,"𞤥"]),_qArray([125188,1,"𞤦"]),_qArray([125189,1,"𞤧"]),_qArray([125190,1,"𞤨"]),_qArray([125191,1,"𞤩"]),_qArray([125192,1,"𞤪"]),_qArray([125193,1,"𞤫"]),_qArray([125194,1,"𞤬"]),_qArray([125195,1,"𞤭"]),_qArray([125196,1,"𞤮"]),_qArray([125197,1,"𞤯"]),_qArray([125198,1,"𞤰"]),_qArray([125199,1,"𞤱"]),_qArray([125200,1,"𞤲"]),_qArray([125201,1,"𞤳"]),_qArray([125202,1,"𞤴"]),_qArray([125203,1,"𞤵"]),_qArray([125204,1,"𞤶"]),_qArray([125205,1,"𞤷"]),_qArray([125206,1,"𞤸"]),_qArray([125207,1,"𞤹"]),_qArray([125208,1,"𞤺"]),_qArray([125209,1,"𞤻"]),_qArray([125210,1,"𞤼"]),_qArray([125211,1,"𞤽"]),_qArray([125212,1,"𞤾"]),_qArray([125213,1,"𞤿"]),_qArray([125214,1,"𞥀"]),_qArray([125215,1,"𞥁"]),_qArray([125216,1,"𞥂"]),_qArray([125217,1,"𞥃"]),_qArray([_qArray([125218,125258]),2]),_qArray([125259,2]),_qArray([_qArray([125260,125263]),3]),_qArray([_qArray([125264,125273]),2]),_qArray([_qArray([125274,125277]),3]),_qArray([_qArray([125278,125279]),2]),_qArray([_qArray([125280,126064]),3]),_qArray([_qArray([126065,126132]),2]),_qArray([_qArray([126133,126208]),3]),_qArray([_qArray([126209,126269]),2]),_qArray([_qArray([126270,126463]),3]),_qArray([126464,1,"ا"]),_qArray([126465,1,"ب"]),_qArray([126466,1,"ج"]),_qArray([126467,1,"د"]),_qArray([126468,3]),_qArray([126469,1,"و"]),_qArray([126470,1,"ز"]),_qArray([126471,1,"ح"]),_qArray([126472,1,"ط"]),_qArray([126473,1,"ي"]),_qArray([126474,1,"ك"]),_qArray([126475,1,"ل"]),_qArray([126476,1,"م"]),_qArray([126477,1,"ن"]),_qArray([126478,1,"س"]),_qArray([126479,1,"ع"]),_qArray([126480,1,"ف"]),_qArray([126481,1,"ص"]),_qArray([126482,1,"ق"]),_qArray([126483,1,"ر"]),_qArray([126484,1,"ش"]),_qArray([126485,1,"ت"]),_qArray([126486,1,"ث"]),_qArray([126487,1,"خ"]),_qArray([126488,1,"ذ"]),_qArray([126489,1,"ض"]),_qArray([126490,1,"ظ"]),_qArray([126491,1,"غ"]),_qArray([126492,1,"ٮ"]),_qArray([126493,1,"ں"]),_qArray([126494,1,"ڡ"]),_qArray([126495,1,"ٯ"]),_qArray([126496,3]),_qArray([126497,1,"ب"]),_qArray([126498,1,"ج"]),_qArray([126499,3]),_qArray([126500,1,"ه"]),_qArray([_qArray([126501,126502]),3]),_qArray([126503,1,"ح"]),_qArray([126504,3]),_qArray([126505,1,"ي"]),_qArray([126506,1,"ك"]),_qArray([126507,1,"ل"]),_qArray([126508,1,"م"]),_qArray([126509,1,"ن"]),_qArray([126510,1,"س"]),_qArray([126511,1,"ع"]),_qArray([126512,1,"ف"]),_qArray([126513,1,"ص"]),_qArray([126514,1,"ق"]),_qArray([126515,3]),_qArray([126516,1,"ش"]),_qArray([126517,1,"ت"]),_qArray([126518,1,"ث"]),_qArray([126519,1,"خ"]),_qArray([126520,3]),_qArray([126521,1,"ض"]),_qArray([126522,3]),_qArray([126523,1,"غ"]),_qArray([_qArray([126524,126529]),3]),_qArray([126530,1,"ج"]),_qArray([_qArray([126531,126534]),3]),_qArray([126535,1,"ح"]),_qArray([126536,3]),_qArray([126537,1,"ي"]),_qArray([126538,3]),_qArray([126539,1,"ل"]),_qArray([126540,3]),_qArray([126541,1,"ن"]),_qArray([126542,1,"س"]),_qArray([126543,1,"ع"]),_qArray([126544,3]),_qArray([126545,1,"ص"]),_qArray([126546,1,"ق"]),_qArray([126547,3]),_qArray([126548,1,"ش"]),_qArray([_qArray([126549,126550]),3]),_qArray([126551,1,"خ"]),_qArray([126552,3]),_qArray([126553,1,"ض"]),_qArray([126554,3]),_qArray([126555,1,"غ"]),_qArray([126556,3]),_qArray([126557,1,"ں"]),_qArray([126558,3]),_qArray([126559,1,"ٯ"]),_qArray([126560,3]),_qArray([126561,1,"ب"]),_qArray([126562,1,"ج"]),_qArray([126563,3]),_qArray([126564,1,"ه"]),_qArray([_qArray([126565,126566]),3]),_qArray([126567,1,"ح"]),_qArray([126568,1,"ط"]),_qArray([126569,1,"ي"]),_qArray([126570,1,"ك"]),_qArray([126571,3]),_qArray([126572,1,"م"]),_qArray([126573,1,"ن"]),_qArray([126574,1,"س"]),_qArray([126575,1,"ع"]),_qArray([126576,1,"ف"]),_qArray([126577,1,"ص"]),_qArray([126578,1,"ق"]),_qArray([126579,3]),_qArray([126580,1,"ش"]),_qArray([126581,1,"ت"]),_qArray([126582,1,"ث"]),_qArray([126583,1,"خ"]),_qArray([126584,3]),_qArray([126585,1,"ض"]),_qArray([126586,1,"ظ"]),_qArray([126587,1,"غ"]),_qArray([126588,1,"ٮ"]),_qArray([126589,3]),_qArray([126590,1,"ڡ"]),_qArray([126591,3]),_qArray([126592,1,"ا"]),_qArray([126593,1,"ب"]),_qArray([126594,1,"ج"]),_qArray([126595,1,"د"]),_qArray([126596,1,"ه"]),_qArray([126597,1,"و"]),_qArray([126598,1,"ز"]),_qArray([126599,1,"ح"]),_qArray([126600,1,"ط"]),_qArray([126601,1,"ي"]),_qArray([126602,3]),_qArray([126603,1,"ل"]),_qArray([126604,1,"م"]),_qArray([126605,1,"ن"]),_qArray([126606,1,"س"]),_qArray([126607,1,"ع"]),_qArray([126608,1,"ف"]),_qArray([126609,1,"ص"]),_qArray([126610,1,"ق"]),_qArray([126611,1,"ر"]),_qArray([126612,1,"ش"]),_qArray([126613,1,"ت"]),_qArray([126614,1,"ث"]),_qArray([126615,1,"خ"]),_qArray([126616,1,"ذ"]),_qArray([126617,1,"ض"]),_qArray([126618,1,"ظ"]),_qArray([126619,1,"غ"]),_qArray([_qArray([126620,126624]),3]),_qArray([126625,1,"ب"]),_qArray([126626,1,"ج"]),_qArray([126627,1,"د"]),_qArray([126628,3]),_qArray([126629,1,"و"]),_qArray([126630,1,"ز"]),_qArray([126631,1,"ح"]),_qArray([126632,1,"ط"]),_qArray([126633,1,"ي"]),_qArray([126634,3]),_qArray([126635,1,"ل"]),_qArray([126636,1,"م"]),_qArray([126637,1,"ن"]),_qArray([126638,1,"س"]),_qArray([126639,1,"ع"]),_qArray([126640,1,"ف"]),_qArray([126641,1,"ص"]),_qArray([126642,1,"ق"]),_qArray([126643,1,"ر"]),_qArray([126644,1,"ش"]),_qArray([126645,1,"ت"]),_qArray([126646,1,"ث"]),_qArray([126647,1,"خ"]),_qArray([126648,1,"ذ"]),_qArray([126649,1,"ض"]),_qArray([126650,1,"ظ"]),_qArray([126651,1,"غ"]),_qArray([_qArray([126652,126703]),3]),_qArray([_qArray([126704,126705]),2]),_qArray([_qArray([126706,126975]),3]),_qArray([_qArray([126976,127019]),2]),_qArray([_qArray([127020,127023]),3]),_qArray([_qArray([127024,127123]),2]),_qArray([_qArray([127124,127135]),3]),_qArray([_qArray([127136,127150]),2]),_qArray([_qArray([127151,127152]),3]),_qArray([_qArray([127153,127166]),2]),_qArray([127167,2]),_qArray([127168,3]),_qArray([_qArray([127169,127183]),2]),_qArray([127184,3]),_qArray([_qArray([127185,127199]),2]),_qArray([_qArray([127200,127221]),2]),_qArray([_qArray([127222,127231]),3]),_qArray([127232,3]),_qArray([127233,1,"0,"]),_qArray([127234,1,"1,"]),_qArray([127235,1,"2,"]),_qArray([127236,1,"3,"]),_qArray([127237,1,"4,"]),_qArray([127238,1,"5,"]),_qArray([127239,1,"6,"]),_qArray([127240,1,"7,"]),_qArray([127241,1,"8,"]),_qArray([127242,1,"9,"]),_qArray([_qArray([127243,127244]),2]),_qArray([_qArray([127245,127247]),2]),_qArray([127248,1,"(a)"]),_qArray([127249,1,"(b)"]),_qArray([127250,1,"(c)"]),_qArray([127251,1,"(d)"]),_qArray([127252,1,"(e)"]),_qArray([127253,1,"(f)"]),_qArray([127254,1,"(g)"]),_qArray([127255,1,"(h)"]),_qArray([127256,1,"(i)"]),_qArray([127257,1,"(j)"]),_qArray([127258,1,"(k)"]),_qArray([127259,1,"(l)"]),_qArray([127260,1,"(m)"]),_qArray([127261,1,"(n)"]),_qArray([127262,1,"(o)"]),_qArray([127263,1,"(p)"]),_qArray([127264,1,"(q)"]),_qArray([127265,1,"(r)"]),_qArray([127266,1,"(s)"]),_qArray([127267,1,"(t)"]),_qArray([127268,1,"(u)"]),_qArray([127269,1,"(v)"]),_qArray([127270,1,"(w)"]),_qArray([127271,1,"(x)"]),_qArray([127272,1,"(y)"]),_qArray([127273,1,"(z)"]),_qArray([127274,1,"〔s〕"]),_qArray([127275,1,"c"]),_qArray([127276,1,"r"]),_qArray([127277,1,"cd"]),_qArray([127278,1,"wz"]),_qArray([127279,2]),_qArray([127280,1,"a"]),_qArray([127281,1,"b"]),_qArray([127282,1,"c"]),_qArray([127283,1,"d"]),_qArray([127284,1,"e"]),_qArray([127285,1,"f"]),_qArray([127286,1,"g"]),_qArray([127287,1,"h"]),_qArray([127288,1,"i"]),_qArray([127289,1,"j"]),_qArray([127290,1,"k"]),_qArray([127291,1,"l"]),_qArray([127292,1,"m"]),_qArray([127293,1,"n"]),_qArray([127294,1,"o"]),_qArray([127295,1,"p"]),_qArray([127296,1,"q"]),_qArray([127297,1,"r"]),_qArray([127298,1,"s"]),_qArray([127299,1,"t"]),_qArray([127300,1,"u"]),_qArray([127301,1,"v"]),_qArray([127302,1,"w"]),_qArray([127303,1,"x"]),_qArray([127304,1,"y"]),_qArray([127305,1,"z"]),_qArray([127306,1,"hv"]),_qArray([127307,1,"mv"]),_qArray([127308,1,"sd"]),_qArray([127309,1,"ss"]),_qArray([127310,1,"ppv"]),_qArray([127311,1,"wc"]),_qArray([_qArray([127312,127318]),2]),_qArray([127319,2]),_qArray([_qArray([127320,127326]),2]),_qArray([127327,2]),_qArray([_qArray([127328,127337]),2]),_qArray([127338,1,"mc"]),_qArray([127339,1,"md"]),_qArray([127340,1,"mr"]),_qArray([_qArray([127341,127343]),2]),_qArray([_qArray([127344,127352]),2]),_qArray([127353,2]),_qArray([127354,2]),_qArray([_qArray([127355,127356]),2]),_qArray([_qArray([127357,127358]),2]),_qArray([127359,2]),_qArray([_qArray([127360,127369]),2]),_qArray([_qArray([127370,127373]),2]),_qArray([_qArray([127374,127375]),2]),_qArray([127376,1,"dj"]),_qArray([_qArray([127377,127386]),2]),_qArray([_qArray([127387,127404]),2]),_qArray([127405,2]),_qArray([_qArray([127406,127461]),3]),_qArray([_qArray([127462,127487]),2]),_qArray([127488,1,"ほか"]),_qArray([127489,1,"ココ"]),_qArray([127490,1,"サ"]),_qArray([_qArray([127491,127503]),3]),_qArray([127504,1,"手"]),_qArray([127505,1,"字"]),_qArray([127506,1,"双"]),_qArray([127507,1,"デ"]),_qArray([127508,1,"二"]),_qArray([127509,1,"多"]),_qArray([127510,1,"解"]),_qArray([127511,1,"天"]),_qArray([127512,1,"交"]),_qArray([127513,1,"映"]),_qArray([127514,1,"無"]),_qArray([127515,1,"料"]),_qArray([127516,1,"前"]),_qArray([127517,1,"後"]),_qArray([127518,1,"再"]),_qArray([127519,1,"新"]),_qArray([127520,1,"初"]),_qArray([127521,1,"終"]),_qArray([127522,1,"生"]),_qArray([127523,1,"販"]),_qArray([127524,1,"声"]),_qArray([127525,1,"吹"]),_qArray([127526,1,"演"]),_qArray([127527,1,"投"]),_qArray([127528,1,"捕"]),_qArray([127529,1,"一"]),_qArray([127530,1,"三"]),_qArray([127531,1,"遊"]),_qArray([127532,1,"左"]),_qArray([127533,1,"中"]),_qArray([127534,1,"右"]),_qArray([127535,1,"指"]),_qArray([127536,1,"走"]),_qArray([127537,1,"打"]),_qArray([127538,1,"禁"]),_qArray([127539,1,"空"]),_qArray([127540,1,"合"]),_qArray([127541,1,"満"]),_qArray([127542,1,"有"]),_qArray([127543,1,"月"]),_qArray([127544,1,"申"]),_qArray([127545,1,"割"]),_qArray([127546,1,"営"]),_qArray([127547,1,"配"]),_qArray([_qArray([127548,127551]),3]),_qArray([127552,1,"〔本〕"]),_qArray([127553,1,"〔三〕"]),_qArray([127554,1,"〔二〕"]),_qArray([127555,1,"〔安〕"]),_qArray([127556,1,"〔点〕"]),_qArray([127557,1,"〔打〕"]),_qArray([127558,1,"〔盗〕"]),_qArray([127559,1,"〔勝〕"]),_qArray([127560,1,"〔敗〕"]),_qArray([_qArray([127561,127567]),3]),_qArray([127568,1,"得"]),_qArray([127569,1,"可"]),_qArray([_qArray([127570,127583]),3]),_qArray([_qArray([127584,127589]),2]),_qArray([_qArray([127590,127743]),3]),_qArray([_qArray([127744,127776]),2]),_qArray([_qArray([127777,127788]),2]),_qArray([_qArray([127789,127791]),2]),_qArray([_qArray([127792,127797]),2]),_qArray([127798,2]),_qArray([_qArray([127799,127868]),2]),_qArray([127869,2]),_qArray([_qArray([127870,127871]),2]),_qArray([_qArray([127872,127891]),2]),_qArray([_qArray([127892,127903]),2]),_qArray([_qArray([127904,127940]),2]),_qArray([127941,2]),_qArray([_qArray([127942,127946]),2]),_qArray([_qArray([127947,127950]),2]),_qArray([_qArray([127951,127955]),2]),_qArray([_qArray([127956,127967]),2]),_qArray([_qArray([127968,127984]),2]),_qArray([_qArray([127985,127991]),2]),_qArray([_qArray([127992,127999]),2]),_qArray([_qArray([128000,128062]),2]),_qArray([128063,2]),_qArray([128064,2]),_qArray([128065,2]),_qArray([_qArray([128066,128247]),2]),_qArray([128248,2]),_qArray([_qArray([128249,128252]),2]),_qArray([_qArray([128253,128254]),2]),_qArray([128255,2]),_qArray([_qArray([128256,128317]),2]),_qArray([_qArray([128318,128319]),2]),_qArray([_qArray([128320,128323]),2]),_qArray([_qArray([128324,128330]),2]),_qArray([_qArray([128331,128335]),2]),_qArray([_qArray([128336,128359]),2]),_qArray([_qArray([128360,128377]),2]),_qArray([128378,2]),_qArray([_qArray([128379,128419]),2]),_qArray([128420,2]),_qArray([_qArray([128421,128506]),2]),_qArray([_qArray([128507,128511]),2]),_qArray([128512,2]),_qArray([_qArray([128513,128528]),2]),_qArray([128529,2]),_qArray([_qArray([128530,128532]),2]),_qArray([128533,2]),_qArray([128534,2]),_qArray([128535,2]),_qArray([128536,2]),_qArray([128537,2]),_qArray([128538,2]),_qArray([128539,2]),_qArray([_qArray([128540,128542]),2]),_qArray([128543,2]),_qArray([_qArray([128544,128549]),2]),_qArray([_qArray([128550,128551]),2]),_qArray([_qArray([128552,128555]),2]),_qArray([128556,2]),_qArray([128557,2]),_qArray([_qArray([128558,128559]),2]),_qArray([_qArray([128560,128563]),2]),_qArray([128564,2]),_qArray([_qArray([128565,128576]),2]),_qArray([_qArray([128577,128578]),2]),_qArray([_qArray([128579,128580]),2]),_qArray([_qArray([128581,128591]),2]),_qArray([_qArray([128592,128639]),2]),_qArray([_qArray([128640,128709]),2]),_qArray([_qArray([128710,128719]),2]),_qArray([128720,2]),_qArray([_qArray([128721,128722]),2]),_qArray([_qArray([128723,128724]),2]),_qArray([128725,2]),_qArray([_qArray([128726,128727]),2]),_qArray([128728,2]),_qArray([_qArray([128729,128731]),3]),_qArray([128732,2]),_qArray([_qArray([128733,128735]),2]),_qArray([_qArray([128736,128748]),2]),_qArray([_qArray([128749,128751]),3]),_qArray([_qArray([128752,128755]),2]),_qArray([_qArray([128756,128758]),2]),_qArray([_qArray([128759,128760]),2]),_qArray([128761,2]),_qArray([128762,2]),_qArray([_qArray([128763,128764]),2]),_qArray([_qArray([128765,128767]),3]),_qArray([_qArray([128768,128883]),2]),_qArray([_qArray([128884,128886]),2]),_qArray([_qArray([128887,128890]),2]),_qArray([_qArray([128891,128895]),2]),_qArray([_qArray([128896,128980]),2]),_qArray([_qArray([128981,128984]),2]),_qArray([128985,2]),_qArray([_qArray([128986,128991]),3]),_qArray([_qArray([128992,129003]),2]),_qArray([_qArray([129004,129007]),3]),_qArray([129008,2]),_qArray([_qArray([129009,129023]),3]),_qArray([_qArray([129024,129035]),2]),_qArray([_qArray([129036,129039]),3]),_qArray([_qArray([129040,129095]),2]),_qArray([_qArray([129096,129103]),3]),_qArray([_qArray([129104,129113]),2]),_qArray([_qArray([129114,129119]),3]),_qArray([_qArray([129120,129159]),2]),_qArray([_qArray([129160,129167]),3]),_qArray([_qArray([129168,129197]),2]),_qArray([_qArray([129198,129199]),3]),_qArray([_qArray([129200,129201]),2]),_qArray([_qArray([129202,129211]),2]),_qArray([_qArray([129212,129215]),3]),_qArray([_qArray([129216,129217]),2]),_qArray([_qArray([129218,129231]),3]),_qArray([_qArray([129232,129240]),2]),_qArray([_qArray([129241,129279]),3]),_qArray([_qArray([129280,129291]),2]),_qArray([129292,2]),_qArray([_qArray([129293,129295]),2]),_qArray([_qArray([129296,129304]),2]),_qArray([_qArray([129305,129310]),2]),_qArray([129311,2]),_qArray([_qArray([129312,129319]),2]),_qArray([_qArray([129320,129327]),2]),_qArray([129328,2]),_qArray([_qArray([129329,129330]),2]),_qArray([_qArray([129331,129342]),2]),_qArray([129343,2]),_qArray([_qArray([129344,129355]),2]),_qArray([129356,2]),_qArray([_qArray([129357,129359]),2]),_qArray([_qArray([129360,129374]),2]),_qArray([_qArray([129375,129387]),2]),_qArray([_qArray([129388,129392]),2]),_qArray([129393,2]),_qArray([129394,2]),_qArray([_qArray([129395,129398]),2]),_qArray([_qArray([129399,129400]),2]),_qArray([129401,2]),_qArray([129402,2]),_qArray([129403,2]),_qArray([_qArray([129404,129407]),2]),_qArray([_qArray([129408,129412]),2]),_qArray([_qArray([129413,129425]),2]),_qArray([_qArray([129426,129431]),2]),_qArray([_qArray([129432,129442]),2]),_qArray([_qArray([129443,129444]),2]),_qArray([_qArray([129445,129450]),2]),_qArray([_qArray([129451,129453]),2]),_qArray([_qArray([129454,129455]),2]),_qArray([_qArray([129456,129465]),2]),_qArray([_qArray([129466,129471]),2]),_qArray([129472,2]),_qArray([_qArray([129473,129474]),2]),_qArray([_qArray([129475,129482]),2]),_qArray([129483,2]),_qArray([129484,2]),_qArray([_qArray([129485,129487]),2]),_qArray([_qArray([129488,129510]),2]),_qArray([_qArray([129511,129535]),2]),_qArray([_qArray([129536,129619]),2]),_qArray([_qArray([129620,129623]),2]),_qArray([_qArray([129624,129631]),3]),_qArray([_qArray([129632,129645]),2]),_qArray([_qArray([129646,129647]),3]),_qArray([_qArray([129648,129651]),2]),_qArray([129652,2]),_qArray([_qArray([129653,129655]),2]),_qArray([_qArray([129656,129658]),2]),_qArray([_qArray([129659,129660]),2]),_qArray([_qArray([129661,129663]),3]),_qArray([_qArray([129664,129666]),2]),_qArray([_qArray([129667,129670]),2]),_qArray([_qArray([129671,129672]),2]),_qArray([129673,2]),_qArray([129674,2]),_qArray([_qArray([129675,129677]),3]),_qArray([129678,2]),_qArray([129679,2]),_qArray([_qArray([129680,129685]),2]),_qArray([_qArray([129686,129704]),2]),_qArray([_qArray([129705,129708]),2]),_qArray([_qArray([129709,129711]),2]),_qArray([_qArray([129712,129718]),2]),_qArray([_qArray([129719,129722]),2]),_qArray([_qArray([129723,129725]),2]),_qArray([129726,2]),_qArray([129727,2]),_qArray([_qArray([129728,129730]),2]),_qArray([_qArray([129731,129733]),2]),_qArray([129734,2]),_qArray([129735,3]),_qArray([129736,2]),_qArray([_qArray([129737,129740]),3]),_qArray([129741,2]),_qArray([_qArray([129742,129743]),2]),_qArray([_qArray([129744,129750]),2]),_qArray([_qArray([129751,129753]),2]),_qArray([_qArray([129754,129755]),2]),_qArray([129756,2]),_qArray([_qArray([129757,129758]),3]),_qArray([129759,2]),_qArray([_qArray([129760,129767]),2]),_qArray([129768,2]),_qArray([129769,2]),_qArray([129770,2]),_qArray([_qArray([129771,129774]),3]),_qArray([129775,2]),_qArray([_qArray([129776,129782]),2]),_qArray([_qArray([129783,129784]),2]),_qArray([_qArray([129785,129791]),3]),_qArray([_qArray([129792,129938]),2]),_qArray([129939,3]),_qArray([_qArray([129940,129994]),2]),_qArray([_qArray([129995,130031]),2]),_qArray([130032,1,"0"]),_qArray([130033,1,"1"]),_qArray([130034,1,"2"]),_qArray([130035,1,"3"]),_qArray([130036,1,"4"]),_qArray([130037,1,"5"]),_qArray([130038,1,"6"]),_qArray([130039,1,"7"]),_qArray([130040,1,"8"]),_qArray([130041,1,"9"]),_qArray([130042,2]),_qArray([_qArray([130043,131069]),3]),_qArray([_qArray([131070,131071]),3]),_qArray([_qArray([131072,173782]),2]),_qArray([_qArray([173783,173789]),2]),_qArray([_qArray([173790,173791]),2]),_qArray([_qArray([173792,173823]),3]),_qArray([_qArray([173824,177972]),2]),_qArray([_qArray([177973,177976]),2]),_qArray([177977,2]),_qArray([_qArray([177978,177983]),2]),_qArray([_qArray([177984,178205]),2]),_qArray([_qArray([178206,178207]),3]),_qArray([_qArray([178208,183969]),2]),_qArray([_qArray([183970,183981]),2]),_qArray([_qArray([183982,183983]),3]),_qArray([_qArray([183984,191456]),2]),_qArray([_qArray([191457,191471]),3]),_qArray([_qArray([191472,192093]),2]),_qArray([_qArray([192094,194559]),3]),_qArray([194560,1,"丽"]),_qArray([194561,1,"丸"]),_qArray([194562,1,"乁"]),_qArray([194563,1,"𠄢"]),_qArray([194564,1,"你"]),_qArray([194565,1,"侮"]),_qArray([194566,1,"侻"]),_qArray([194567,1,"倂"]),_qArray([194568,1,"偺"]),_qArray([194569,1,"備"]),_qArray([194570,1,"僧"]),_qArray([194571,1,"像"]),_qArray([194572,1,"㒞"]),_qArray([194573,1,"𠘺"]),_qArray([194574,1,"免"]),_qArray([194575,1,"兔"]),_qArray([194576,1,"兤"]),_qArray([194577,1,"具"]),_qArray([194578,1,"𠔜"]),_qArray([194579,1,"㒹"]),_qArray([194580,1,"內"]),_qArray([194581,1,"再"]),_qArray([194582,1,"𠕋"]),_qArray([194583,1,"冗"]),_qArray([194584,1,"冤"]),_qArray([194585,1,"仌"]),_qArray([194586,1,"冬"]),_qArray([194587,1,"况"]),_qArray([194588,1,"𩇟"]),_qArray([194589,1,"凵"]),_qArray([194590,1,"刃"]),_qArray([194591,1,"㓟"]),_qArray([194592,1,"刻"]),_qArray([194593,1,"剆"]),_qArray([194594,1,"割"]),_qArray([194595,1,"剷"]),_qArray([194596,1,"㔕"]),_qArray([194597,1,"勇"]),_qArray([194598,1,"勉"]),_qArray([194599,1,"勤"]),_qArray([194600,1,"勺"]),_qArray([194601,1,"包"]),_qArray([194602,1,"匆"]),_qArray([194603,1,"北"]),_qArray([194604,1,"卉"]),_qArray([194605,1,"卑"]),_qArray([194606,1,"博"]),_qArray([194607,1,"即"]),_qArray([194608,1,"卽"]),_qArray([_qArray([194609,194611]),1,"卿"]),_qArray([194612,1,"𠨬"]),_qArray([194613,1,"灰"]),_qArray([194614,1,"及"]),_qArray([194615,1,"叟"]),_qArray([194616,1,"𠭣"]),_qArray([194617,1,"叫"]),_qArray([194618,1,"叱"]),_qArray([194619,1,"吆"]),_qArray([194620,1,"咞"]),_qArray([194621,1,"吸"]),_qArray([194622,1,"呈"]),_qArray([194623,1,"周"]),_qArray([194624,1,"咢"]),_qArray([194625,1,"哶"]),_qArray([194626,1,"唐"]),_qArray([194627,1,"啓"]),_qArray([194628,1,"啣"]),_qArray([_qArray([194629,194630]),1,"善"]),_qArray([194631,1,"喙"]),_qArray([194632,1,"喫"]),_qArray([194633,1,"喳"]),_qArray([194634,1,"嗂"]),_qArray([194635,1,"圖"]),_qArray([194636,1,"嘆"]),_qArray([194637,1,"圗"]),_qArray([194638,1,"噑"]),_qArray([194639,1,"噴"]),_qArray([194640,1,"切"]),_qArray([194641,1,"壮"]),_qArray([194642,1,"城"]),_qArray([194643,1,"埴"]),_qArray([194644,1,"堍"]),_qArray([194645,1,"型"]),_qArray([194646,1,"堲"]),_qArray([194647,1,"報"]),_qArray([194648,1,"墬"]),_qArray([194649,1,"𡓤"]),_qArray([194650,1,"売"]),_qArray([194651,1,"壷"]),_qArray([194652,1,"夆"]),_qArray([194653,1,"多"]),_qArray([194654,1,"夢"]),_qArray([194655,1,"奢"]),_qArray([194656,1,"𡚨"]),_qArray([194657,1,"𡛪"]),_qArray([194658,1,"姬"]),_qArray([194659,1,"娛"]),_qArray([194660,1,"娧"]),_qArray([194661,1,"姘"]),_qArray([194662,1,"婦"]),_qArray([194663,1,"㛮"]),_qArray([194664,1,"㛼"]),_qArray([194665,1,"嬈"]),_qArray([_qArray([194666,194667]),1,"嬾"]),_qArray([194668,1,"𡧈"]),_qArray([194669,1,"寃"]),_qArray([194670,1,"寘"]),_qArray([194671,1,"寧"]),_qArray([194672,1,"寳"]),_qArray([194673,1,"𡬘"]),_qArray([194674,1,"寿"]),_qArray([194675,1,"将"]),_qArray([194676,1,"当"]),_qArray([194677,1,"尢"]),_qArray([194678,1,"㞁"]),_qArray([194679,1,"屠"]),_qArray([194680,1,"屮"]),_qArray([194681,1,"峀"]),_qArray([194682,1,"岍"]),_qArray([194683,1,"𡷤"]),_qArray([194684,1,"嵃"]),_qArray([194685,1,"𡷦"]),_qArray([194686,1,"嵮"]),_qArray([194687,1,"嵫"]),_qArray([194688,1,"嵼"]),_qArray([194689,1,"巡"]),_qArray([194690,1,"巢"]),_qArray([194691,1,"㠯"]),_qArray([194692,1,"巽"]),_qArray([194693,1,"帨"]),_qArray([194694,1,"帽"]),_qArray([194695,1,"幩"]),_qArray([194696,1,"㡢"]),_qArray([194697,1,"𢆃"]),_qArray([194698,1,"㡼"]),_qArray([194699,1,"庰"]),_qArray([194700,1,"庳"]),_qArray([194701,1,"庶"]),_qArray([194702,1,"廊"]),_qArray([194703,1,"𪎒"]),_qArray([194704,1,"廾"]),_qArray([_qArray([194705,194706]),1,"𢌱"]),_qArray([194707,1,"舁"]),_qArray([_qArray([194708,194709]),1,"弢"]),_qArray([194710,1,"㣇"]),_qArray([194711,1,"𣊸"]),_qArray([194712,1,"𦇚"]),_qArray([194713,1,"形"]),_qArray([194714,1,"彫"]),_qArray([194715,1,"㣣"]),_qArray([194716,1,"徚"]),_qArray([194717,1,"忍"]),_qArray([194718,1,"志"]),_qArray([194719,1,"忹"]),_qArray([194720,1,"悁"]),_qArray([194721,1,"㤺"]),_qArray([194722,1,"㤜"]),_qArray([194723,1,"悔"]),_qArray([194724,1,"𢛔"]),_qArray([194725,1,"惇"]),_qArray([194726,1,"慈"]),_qArray([194727,1,"慌"]),_qArray([194728,1,"慎"]),_qArray([194729,1,"慌"]),_qArray([194730,1,"慺"]),_qArray([194731,1,"憎"]),_qArray([194732,1,"憲"]),_qArray([194733,1,"憤"]),_qArray([194734,1,"憯"]),_qArray([194735,1,"懞"]),_qArray([194736,1,"懲"]),_qArray([194737,1,"懶"]),_qArray([194738,1,"成"]),_qArray([194739,1,"戛"]),_qArray([194740,1,"扝"]),_qArray([194741,1,"抱"]),_qArray([194742,1,"拔"]),_qArray([194743,1,"捐"]),_qArray([194744,1,"𢬌"]),_qArray([194745,1,"挽"]),_qArray([194746,1,"拼"]),_qArray([194747,1,"捨"]),_qArray([194748,1,"掃"]),_qArray([194749,1,"揤"]),_qArray([194750,1,"𢯱"]),_qArray([194751,1,"搢"]),_qArray([194752,1,"揅"]),_qArray([194753,1,"掩"]),_qArray([194754,1,"㨮"]),_qArray([194755,1,"摩"]),_qArray([194756,1,"摾"]),_qArray([194757,1,"撝"]),_qArray([194758,1,"摷"]),_qArray([194759,1,"㩬"]),_qArray([194760,1,"敏"]),_qArray([194761,1,"敬"]),_qArray([194762,1,"𣀊"]),_qArray([194763,1,"旣"]),_qArray([194764,1,"書"]),_qArray([194765,1,"晉"]),_qArray([194766,1,"㬙"]),_qArray([194767,1,"暑"]),_qArray([194768,1,"㬈"]),_qArray([194769,1,"㫤"]),_qArray([194770,1,"冒"]),_qArray([194771,1,"冕"]),_qArray([194772,1,"最"]),_qArray([194773,1,"暜"]),_qArray([194774,1,"肭"]),_qArray([194775,1,"䏙"]),_qArray([194776,1,"朗"]),_qArray([194777,1,"望"]),_qArray([194778,1,"朡"]),_qArray([194779,1,"杞"]),_qArray([194780,1,"杓"]),_qArray([194781,1,"𣏃"]),_qArray([194782,1,"㭉"]),_qArray([194783,1,"柺"]),_qArray([194784,1,"枅"]),_qArray([194785,1,"桒"]),_qArray([194786,1,"梅"]),_qArray([194787,1,"𣑭"]),_qArray([194788,1,"梎"]),_qArray([194789,1,"栟"]),_qArray([194790,1,"椔"]),_qArray([194791,1,"㮝"]),_qArray([194792,1,"楂"]),_qArray([194793,1,"榣"]),_qArray([194794,1,"槪"]),_qArray([194795,1,"檨"]),_qArray([194796,1,"𣚣"]),_qArray([194797,1,"櫛"]),_qArray([194798,1,"㰘"]),_qArray([194799,1,"次"]),_qArray([194800,1,"𣢧"]),_qArray([194801,1,"歔"]),_qArray([194802,1,"㱎"]),_qArray([194803,1,"歲"]),_qArray([194804,1,"殟"]),_qArray([194805,1,"殺"]),_qArray([194806,1,"殻"]),_qArray([194807,1,"𣪍"]),_qArray([194808,1,"𡴋"]),_qArray([194809,1,"𣫺"]),_qArray([194810,1,"汎"]),_qArray([194811,1,"𣲼"]),_qArray([194812,1,"沿"]),_qArray([194813,1,"泍"]),_qArray([194814,1,"汧"]),_qArray([194815,1,"洖"]),_qArray([194816,1,"派"]),_qArray([194817,1,"海"]),_qArray([194818,1,"流"]),_qArray([194819,1,"浩"]),_qArray([194820,1,"浸"]),_qArray([194821,1,"涅"]),_qArray([194822,1,"𣴞"]),_qArray([194823,1,"洴"]),_qArray([194824,1,"港"]),_qArray([194825,1,"湮"]),_qArray([194826,1,"㴳"]),_qArray([194827,1,"滋"]),_qArray([194828,1,"滇"]),_qArray([194829,1,"𣻑"]),_qArray([194830,1,"淹"]),_qArray([194831,1,"潮"]),_qArray([194832,1,"𣽞"]),_qArray([194833,1,"𣾎"]),_qArray([194834,1,"濆"]),_qArray([194835,1,"瀹"]),_qArray([194836,1,"瀞"]),_qArray([194837,1,"瀛"]),_qArray([194838,1,"㶖"]),_qArray([194839,1,"灊"]),_qArray([194840,1,"災"]),_qArray([194841,1,"灷"]),_qArray([194842,1,"炭"]),_qArray([194843,1,"𠔥"]),_qArray([194844,1,"煅"]),_qArray([194845,1,"𤉣"]),_qArray([194846,1,"熜"]),_qArray([194847,1,"𤎫"]),_qArray([194848,1,"爨"]),_qArray([194849,1,"爵"]),_qArray([194850,1,"牐"]),_qArray([194851,1,"𤘈"]),_qArray([194852,1,"犀"]),_qArray([194853,1,"犕"]),_qArray([194854,1,"𤜵"]),_qArray([194855,1,"𤠔"]),_qArray([194856,1,"獺"]),_qArray([194857,1,"王"]),_qArray([194858,1,"㺬"]),_qArray([194859,1,"玥"]),_qArray([_qArray([194860,194861]),1,"㺸"]),_qArray([194862,1,"瑇"]),_qArray([194863,1,"瑜"]),_qArray([194864,1,"瑱"]),_qArray([194865,1,"璅"]),_qArray([194866,1,"瓊"]),_qArray([194867,1,"㼛"]),_qArray([194868,1,"甤"]),_qArray([194869,1,"𤰶"]),_qArray([194870,1,"甾"]),_qArray([194871,1,"𤲒"]),_qArray([194872,1,"異"]),_qArray([194873,1,"𢆟"]),_qArray([194874,1,"瘐"]),_qArray([194875,1,"𤾡"]),_qArray([194876,1,"𤾸"]),_qArray([194877,1,"𥁄"]),_qArray([194878,1,"㿼"]),_qArray([194879,1,"䀈"]),_qArray([194880,1,"直"]),_qArray([194881,1,"𥃳"]),_qArray([194882,1,"𥃲"]),_qArray([194883,1,"𥄙"]),_qArray([194884,1,"𥄳"]),_qArray([194885,1,"眞"]),_qArray([_qArray([194886,194887]),1,"真"]),_qArray([194888,1,"睊"]),_qArray([194889,1,"䀹"]),_qArray([194890,1,"瞋"]),_qArray([194891,1,"䁆"]),_qArray([194892,1,"䂖"]),_qArray([194893,1,"𥐝"]),_qArray([194894,1,"硎"]),_qArray([194895,1,"碌"]),_qArray([194896,1,"磌"]),_qArray([194897,1,"䃣"]),_qArray([194898,1,"𥘦"]),_qArray([194899,1,"祖"]),_qArray([194900,1,"𥚚"]),_qArray([194901,1,"𥛅"]),_qArray([194902,1,"福"]),_qArray([194903,1,"秫"]),_qArray([194904,1,"䄯"]),_qArray([194905,1,"穀"]),_qArray([194906,1,"穊"]),_qArray([194907,1,"穏"]),_qArray([194908,1,"𥥼"]),_qArray([_qArray([194909,194910]),1,"𥪧"]),_qArray([194911,1,"竮"]),_qArray([194912,1,"䈂"]),_qArray([194913,1,"𥮫"]),_qArray([194914,1,"篆"]),_qArray([194915,1,"築"]),_qArray([194916,1,"䈧"]),_qArray([194917,1,"𥲀"]),_qArray([194918,1,"糒"]),_qArray([194919,1,"䊠"]),_qArray([194920,1,"糨"]),_qArray([194921,1,"糣"]),_qArray([194922,1,"紀"]),_qArray([194923,1,"𥾆"]),_qArray([194924,1,"絣"]),_qArray([194925,1,"䌁"]),_qArray([194926,1,"緇"]),_qArray([194927,1,"縂"]),_qArray([194928,1,"繅"]),_qArray([194929,1,"䌴"]),_qArray([194930,1,"𦈨"]),_qArray([194931,1,"𦉇"]),_qArray([194932,1,"䍙"]),_qArray([194933,1,"𦋙"]),_qArray([194934,1,"罺"]),_qArray([194935,1,"𦌾"]),_qArray([194936,1,"羕"]),_qArray([194937,1,"翺"]),_qArray([194938,1,"者"]),_qArray([194939,1,"𦓚"]),_qArray([194940,1,"𦔣"]),_qArray([194941,1,"聠"]),_qArray([194942,1,"𦖨"]),_qArray([194943,1,"聰"]),_qArray([194944,1,"𣍟"]),_qArray([194945,1,"䏕"]),_qArray([194946,1,"育"]),_qArray([194947,1,"脃"]),_qArray([194948,1,"䐋"]),_qArray([194949,1,"脾"]),_qArray([194950,1,"媵"]),_qArray([194951,1,"𦞧"]),_qArray([194952,1,"𦞵"]),_qArray([194953,1,"𣎓"]),_qArray([194954,1,"𣎜"]),_qArray([194955,1,"舁"]),_qArray([194956,1,"舄"]),_qArray([194957,1,"辞"]),_qArray([194958,1,"䑫"]),_qArray([194959,1,"芑"]),_qArray([194960,1,"芋"]),_qArray([194961,1,"芝"]),_qArray([194962,1,"劳"]),_qArray([194963,1,"花"]),_qArray([194964,1,"芳"]),_qArray([194965,1,"芽"]),_qArray([194966,1,"苦"]),_qArray([194967,1,"𦬼"]),_qArray([194968,1,"若"]),_qArray([194969,1,"茝"]),_qArray([194970,1,"荣"]),_qArray([194971,1,"莭"]),_qArray([194972,1,"茣"]),_qArray([194973,1,"莽"]),_qArray([194974,1,"菧"]),_qArray([194975,1,"著"]),_qArray([194976,1,"荓"]),_qArray([194977,1,"菊"]),_qArray([194978,1,"菌"]),_qArray([194979,1,"菜"]),_qArray([194980,1,"𦰶"]),_qArray([194981,1,"𦵫"]),_qArray([194982,1,"𦳕"]),_qArray([194983,1,"䔫"]),_qArray([194984,1,"蓱"]),_qArray([194985,1,"蓳"]),_qArray([194986,1,"蔖"]),_qArray([194987,1,"𧏊"]),_qArray([194988,1,"蕤"]),_qArray([194989,1,"𦼬"]),_qArray([194990,1,"䕝"]),_qArray([194991,1,"䕡"]),_qArray([194992,1,"𦾱"]),_qArray([194993,1,"𧃒"]),_qArray([194994,1,"䕫"]),_qArray([194995,1,"虐"]),_qArray([194996,1,"虜"]),_qArray([194997,1,"虧"]),_qArray([194998,1,"虩"]),_qArray([194999,1,"蚩"]),_qArray([195000,1,"蚈"]),_qArray([195001,1,"蜎"]),_qArray([195002,1,"蛢"]),_qArray([195003,1,"蝹"]),_qArray([195004,1,"蜨"]),_qArray([195005,1,"蝫"]),_qArray([195006,1,"螆"]),_qArray([195007,1,"䗗"]),_qArray([195008,1,"蟡"]),_qArray([195009,1,"蠁"]),_qArray([195010,1,"䗹"]),_qArray([195011,1,"衠"]),_qArray([195012,1,"衣"]),_qArray([195013,1,"𧙧"]),_qArray([195014,1,"裗"]),_qArray([195015,1,"裞"]),_qArray([195016,1,"䘵"]),_qArray([195017,1,"裺"]),_qArray([195018,1,"㒻"]),_qArray([195019,1,"𧢮"]),_qArray([195020,1,"𧥦"]),_qArray([195021,1,"䚾"]),_qArray([195022,1,"䛇"]),_qArray([195023,1,"誠"]),_qArray([195024,1,"諭"]),_qArray([195025,1,"變"]),_qArray([195026,1,"豕"]),_qArray([195027,1,"𧲨"]),_qArray([195028,1,"貫"]),_qArray([195029,1,"賁"]),_qArray([195030,1,"贛"]),_qArray([195031,1,"起"]),_qArray([195032,1,"𧼯"]),_qArray([195033,1,"𠠄"]),_qArray([195034,1,"跋"]),_qArray([195035,1,"趼"]),_qArray([195036,1,"跰"]),_qArray([195037,1,"𠣞"]),_qArray([195038,1,"軔"]),_qArray([195039,1,"輸"]),_qArray([195040,1,"𨗒"]),_qArray([195041,1,"𨗭"]),_qArray([195042,1,"邔"]),_qArray([195043,1,"郱"]),_qArray([195044,1,"鄑"]),_qArray([195045,1,"𨜮"]),_qArray([195046,1,"鄛"]),_qArray([195047,1,"鈸"]),_qArray([195048,1,"鋗"]),_qArray([195049,1,"鋘"]),_qArray([195050,1,"鉼"]),_qArray([195051,1,"鏹"]),_qArray([195052,1,"鐕"]),_qArray([195053,1,"𨯺"]),_qArray([195054,1,"開"]),_qArray([195055,1,"䦕"]),_qArray([195056,1,"閷"]),_qArray([195057,1,"𨵷"]),_qArray([195058,1,"䧦"]),_qArray([195059,1,"雃"]),_qArray([195060,1,"嶲"]),_qArray([195061,1,"霣"]),_qArray([195062,1,"𩅅"]),_qArray([195063,1,"𩈚"]),_qArray([195064,1,"䩮"]),_qArray([195065,1,"䩶"]),_qArray([195066,1,"韠"]),_qArray([195067,1,"𩐊"]),_qArray([195068,1,"䪲"]),_qArray([195069,1,"𩒖"]),_qArray([_qArray([195070,195071]),1,"頋"]),_qArray([195072,1,"頩"]),_qArray([195073,1,"𩖶"]),_qArray([195074,1,"飢"]),_qArray([195075,1,"䬳"]),_qArray([195076,1,"餩"]),_qArray([195077,1,"馧"]),_qArray([195078,1,"駂"]),_qArray([195079,1,"駾"]),_qArray([195080,1,"䯎"]),_qArray([195081,1,"𩬰"]),_qArray([195082,1,"鬒"]),_qArray([195083,1,"鱀"]),_qArray([195084,1,"鳽"]),_qArray([195085,1,"䳎"]),_qArray([195086,1,"䳭"]),_qArray([195087,1,"鵧"]),_qArray([195088,1,"𪃎"]),_qArray([195089,1,"䳸"]),_qArray([195090,1,"𪄅"]),_qArray([195091,1,"𪈎"]),_qArray([195092,1,"𪊑"]),_qArray([195093,1,"麻"]),_qArray([195094,1,"䵖"]),_qArray([195095,1,"黹"]),_qArray([195096,1,"黾"]),_qArray([195097,1,"鼅"]),_qArray([195098,1,"鼏"]),_qArray([195099,1,"鼖"]),_qArray([195100,1,"鼻"]),_qArray([195101,1,"𪘀"]),_qArray([_qArray([195102,196605]),3]),_qArray([_qArray([196606,196607]),3]),_qArray([_qArray([196608,201546]),2]),_qArray([_qArray([201547,201551]),3]),_qArray([_qArray([201552,205743]),2]),_qArray([_qArray([205744,210041]),2]),_qArray([_qArray([210042,262141]),3]),_qArray([_qArray([262142,262143]),3]),_qArray([_qArray([262144,327677]),3]),_qArray([_qArray([327678,327679]),3]),_qArray([_qArray([327680,393213]),3]),_qArray([_qArray([393214,393215]),3]),_qArray([_qArray([393216,458749]),3]),_qArray([_qArray([458750,458751]),3]),_qArray([_qArray([458752,524285]),3]),_qArray([_qArray([524286,524287]),3]),_qArray([_qArray([524288,589821]),3]),_qArray([_qArray([589822,589823]),3]),_qArray([_qArray([589824,655357]),3]),_qArray([_qArray([655358,655359]),3]),_qArray([_qArray([655360,720893]),3]),_qArray([_qArray([720894,720895]),3]),_qArray([_qArray([720896,786429]),3]),_qArray([_qArray([786430,786431]),3]),_qArray([_qArray([786432,851965]),3]),_qArray([_qArray([851966,851967]),3]),_qArray([_qArray([851968,917501]),3]),_qArray([_qArray([917502,917503]),3]),_qArray([917504,3]),_qArray([917505,3]),_qArray([_qArray([917506,917535]),3]),_qArray([_qArray([917536,917631]),3]),_qArray([_qArray([917632,917759]),3]),_qArray([_qArray([917760,917999]),7]),_qArray([_qArray([918000,983037]),3]),_qArray([_qArray([983038,983039]),3]),_qArray([_qArray([983040,1048573]),3]),_qArray([_qArray([1048574,1048575]),3]),_qArray([_qArray([1048576,1114109]),3]),_qArray([_qArray([1114110,1114111]),3])]);
if(exports.implementation)setProto(exports.implementation.prototype,null);

};
factories["tr46/lib/statusMapping.js"]=function(require,module,exports){
const {Object,Array,String,Number,Boolean,Math,Reflect,RegExp,Set,Map,WeakMap,WeakSet,Symbol,Uint8Array,ArrayBuffer,SharedArrayBuffer,DataView,TypeError,RangeError,Error,TextEncoder,TextDecoder,Promise,parseInt,isNaN}=globals;
"use strict";

_qGet(module,"exports",false).STATUS_MAPPING = _qObject({
  mapped: 1,
  valid: 2,
  disallowed: 3,
  deviation: 6,
  ignored: 7
});

if(exports.implementation)setProto(exports.implementation.prototype,null);

};
factories["whatwg-url/lib/urlencoded.js"]=function(require,module,exports){
const {Object,Array,String,Number,Boolean,Math,Reflect,RegExp,Set,Map,WeakMap,WeakSet,Symbol,Uint8Array,ArrayBuffer,SharedArrayBuffer,DataView,TypeError,RangeError,Error,TextEncoder,TextDecoder,Promise,parseInt,isNaN}=globals;
"use strict";
const { utf8Encode, utf8DecodeWithoutBOM } = require("./encoding");
const { percentDecodeBytes, utf8PercentEncodeString, isURLEncodedPercentEncode } = require("./percent-encoding");

function p(char) {
  return _qMember(char,"codePointAt",false)(0);
}

// https://url.spec.whatwg.org/#concept-urlencoded-parser
function parseUrlencoded(input) {
  const sequences = strictlySplitByteSequence(input, p("&"));
  const output = _qArray([]);
  for (const bytes of _qIterable(sequences)) {
    if (_qGet(bytes,"length",false) === 0) {
      continue;
    }

    let name, value;
    const indexOfEqual = _qMember(bytes,"indexOf",false)(p("="));

    if (indexOfEqual >= 0) {
      name = _qMember(bytes,"slice",false)(0,indexOfEqual);
      value = _qMember(bytes,"slice",false)(indexOfEqual + 1);
    } else {
      name = bytes;
      value = _qView(new (Uint8Array)(0));
    }

    name = replaceByteInByteSequence(name, 0x2B, 0x20);
    value = replaceByteInByteSequence(value, 0x2B, 0x20);

    const nameString = utf8DecodeWithoutBOM(_qMember(name,"includes",false)(0x25) ? percentDecodeBytes(name) : name);
    const valueString = utf8DecodeWithoutBOM(_qMember(value,"includes",false)(0x25) ? percentDecodeBytes(value) : value);

    _qMember(output,"push",false)(_qArray([nameString, valueString]));
  }
  return output;
}

// https://url.spec.whatwg.org/#concept-urlencoded-string-parser
function parseUrlencodedString(input) {
  return parseUrlencoded(utf8Encode(input));
}

// https://url.spec.whatwg.org/#concept-urlencoded-serializer
function serializeUrlencoded(tuples) {
  // TODO: accept and use encoding argument

  let output = "";
  for (const [i, tuple] of _qIterable(_qMember(tuples,"entries",false)())) {
    const name = utf8PercentEncodeString(_qGet(tuple,0,false), isURLEncodedPercentEncode, true);
    const value = utf8PercentEncodeString(_qGet(tuple,1,false), isURLEncodedPercentEncode, true);

    if (i !== 0) {
      output += "&";
    }
    output += `${name}=${value}`;
  }
  return output;
}

function strictlySplitByteSequence(buf, cp) {
  const list = _qArray([]);
  let last = 0;
  let i = _qMember(buf,"indexOf",false)(cp);
  while (i >= 0) {
    _qMember(list,"push",false)(_qMember(buf,"slice",false)(last,i));
    last = i + 1;
    i = _qMember(buf,"indexOf",false)(cp,last);
  }
  if (last !== _qGet(buf,"length",false)) {
    _qMember(list,"push",false)(_qMember(buf,"slice",false)(last));
  }
  return list;
}

function replaceByteInByteSequence(buf, from, to) {
  let i = _qMember(buf,"indexOf",false)(from);
  while (i >= 0) {
    buf[i] = to;
    i = _qMember(buf,"indexOf",false)(from,i + 1);
  }
  return buf;
}

module.exports = _qObject({
  parseUrlencodedString,
  serializeUrlencoded
});

if(exports.implementation)setProto(exports.implementation.prototype,null);

};
factories["whatwg-url/lib/URLSearchParams.js"]=function(require,module,exports){
const {Object,Array,String,Number,Boolean,Math,Reflect,RegExp,Set,Map,WeakMap,WeakSet,Symbol,Uint8Array,ArrayBuffer,SharedArrayBuffer,DataView,TypeError,RangeError,Error,TextEncoder,TextDecoder,Promise,parseInt,isNaN}=globals;
exports.createImpl = (global,args,options)=>new (_qGet(require("./URLSearchParams-impl"),"implementation",false))(global,args,options);
if(exports.implementation)setProto(exports.implementation.prototype,null);

};
factories["whatwg-url/lib/URLSearchParams-impl.js"]=function(require,module,exports){
const {Object,Array,String,Number,Boolean,Math,Reflect,RegExp,Set,Map,WeakMap,WeakSet,Symbol,Uint8Array,ArrayBuffer,SharedArrayBuffer,DataView,TypeError,RangeError,Error,TextEncoder,TextDecoder,Promise,parseInt,isNaN}=globals;
"use strict";
const urlencoded = require("./urlencoded");

exports.implementation = class URLSearchParamsImpl {
  constructor(globalObject, constructorArgs, { doNotStripQMark }) {
    let init = _qGet(constructorArgs,0,false);
    this._list = _qArray([]);
    this._url = null;

    if (!doNotStripQMark && typeof init === "string" && _qGet(init,0,false) === "?") {
      init = _qMember(init,"slice",false)(1);
    }

    if (_qMember(Array,"isArray",false)(init)) {
      for (const pair of _qIterable(init)) {
        if (_qGet(pair,"length",false) !== 2) {
          throw new (TypeError)("Failed to construct 'URLSearchParams': parameter 1 sequence's element does not " +
                              "contain exactly two elements.");
        }
        _qMember(_qGet(this,"_list",false),"push",false)(_qArray([_qGet(pair,0,false), _qGet(pair,1,false)]));
      }
    } else if (typeof init === "object" && _qMember(Object,"getPrototypeOf",false)(init) === null) {
      for (const name of _qIterable(_qMember(Object,"keys",false)(init))) {
        const value = _qGet(init,name,false);
        _qMember(_qGet(this,"_list",false),"push",false)(_qArray([name, value]));
      }
    } else {
      this._list = _qMember(urlencoded,"parseUrlencodedString",false)(init);
    }
  }

  _updateSteps() {
    if (_qGet(this,"_url",false) !== null) {
      let serializedQuery = _qMember(urlencoded,"serializeUrlencoded",false)(_qGet(this,"_list",false));
      if (serializedQuery === "") {
        serializedQuery = null;
      }

      _qGet(_qGet(this,"_url",false),"_url",false).query = serializedQuery;
    }
  }

  get size() {
    return _qGet(_qGet(this,"_list",false),"length",false);
  }

  append(name, value) {
    _qMember(_qGet(this,"_list",false),"push",false)(_qArray([name, value]));
    _qMember(this,"_updateSteps",false)();
  }

  delete(name, value) {
    let i = 0;
    while (i < _qGet(_qGet(this,"_list",false),"length",false)) {
      if (_qGet(_qGet(_qGet(this,"_list",false),i,false),0,false) === name && (value === undefined || _qGet(_qGet(_qGet(this,"_list",false),i,false),1,false) === value)) {
        _qMember(_qGet(this,"_list",false),"splice",false)(i,1);
      } else {
        i++;
      }
    }
    _qMember(this,"_updateSteps",false)();
  }

  get(name) {
    for (const tuple of _qIterable(_qGet(this,"_list",false))) {
      if (_qGet(tuple,0,false) === name) {
        return _qGet(tuple,1,false);
      }
    }
    return null;
  }

  getAll(name) {
    const output = _qArray([]);
    for (const tuple of _qIterable(_qGet(this,"_list",false))) {
      if (_qGet(tuple,0,false) === name) {
        _qMember(output,"push",false)(_qGet(tuple,1,false));
      }
    }
    return output;
  }

  has(name, value) {
    for (const tuple of _qIterable(_qGet(this,"_list",false))) {
      if (_qGet(tuple,0,false) === name && (value === undefined || _qGet(tuple,1,false) === value)) {
        return true;
      }
    }
    return false;
  }

  set(name, value) {
    let found = false;
    let i = 0;
    while (i < _qGet(_qGet(this,"_list",false),"length",false)) {
      if (_qGet(_qGet(_qGet(this,"_list",false),i,false),0,false) === name) {
        if (found) {
          _qMember(_qGet(this,"_list",false),"splice",false)(i,1);
        } else {
          found = true;
          _qGet(_qGet(this,"_list",false),i,false)[1] = value;
          i++;
        }
      } else {
        i++;
      }
    }
    if (!found) {
      _qMember(_qGet(this,"_list",false),"push",false)(_qArray([name, value]));
    }
    _qMember(this,"_updateSteps",false)();
  }

  sort() {
    _qMember(_qGet(this,"_list",false),"sort",false)((a, b) => {
      if (_qGet(a,0,false) < _qGet(b,0,false)) {
        return -1;
      }
      if (_qGet(a,0,false) > _qGet(b,0,false)) {
        return 1;
      }
      return 0;
    });

    _qMember(this,"_updateSteps",false)();
  }

  [Symbol.iterator]() {
    return _qMember(_qGet(this,"_list",false),_qGet(Symbol,"iterator",false),false)();
  }

  toString() {
    return _qMember(urlencoded,"serializeUrlencoded",false)(_qGet(this,"_list",false));
  }
};

if(exports.implementation)setProto(exports.implementation.prototype,null);

};
factories["whatwg-url/lib/URL.js"]=function(require,module,exports){
const {Object,Array,String,Number,Boolean,Math,Reflect,RegExp,Set,Map,WeakMap,WeakSet,Symbol,Uint8Array,ArrayBuffer,SharedArrayBuffer,DataView,TypeError,RangeError,Error,TextEncoder,TextDecoder,Promise,parseInt,isNaN}=globals;
exports.createImpl = (global,args)=>new (_qGet(require("./URL-impl"),"implementation",false))(global,args);
if(exports.implementation)setProto(exports.implementation.prototype,null);

};
const edges={"whatwg-url/lib/URL-impl.js":{"./url-state-machine":"whatwg-url/lib/url-state-machine.js","./urlencoded":"whatwg-url/lib/urlencoded.js","./URLSearchParams":"whatwg-url/lib/URLSearchParams.js","./URL":"whatwg-url/lib/URL.js"},"whatwg-url/lib/url-state-machine.js":{"@exodus/bytes/encoding.js":"@exodus/bytes/encoding.js","@exodus/bytes/whatwg.js":"@exodus/bytes/whatwg.js","./infra":"whatwg-url/lib/infra.js","./encoding":"whatwg-url/lib/encoding.js","./url-miscellaneous":"whatwg-url/lib/url-miscellaneous.js","./percent-encoding":"whatwg-url/lib/percent-encoding.js"},"@exodus/bytes/encoding.js":{},"@exodus/bytes/whatwg.js":{"whatwg-url/lib/percent-encoding.js":"whatwg-url/lib/percent-encoding.js"},"whatwg-url/lib/percent-encoding.js":{"./infra":"whatwg-url/lib/infra.js","./encoding":"whatwg-url/lib/encoding.js"},"whatwg-url/lib/infra.js":{},"whatwg-url/lib/encoding.js":{},"whatwg-url/lib/url-miscellaneous.js":{"tr46":"tr46/index.js","./infra":"whatwg-url/lib/infra.js"},"tr46/index.js":{"punycode/":"punycode/punycode.js","./lib/regexes.js":"tr46/lib/regexes.js","./lib/mappingTable.json":"tr46/lib/mappingTable.json","./lib/statusMapping.js":"tr46/lib/statusMapping.js"},"punycode/punycode.js":{},"tr46/lib/regexes.js":{},"tr46/lib/mappingTable.json":{},"tr46/lib/statusMapping.js":{},"whatwg-url/lib/urlencoded.js":{"./encoding":"whatwg-url/lib/encoding.js","./percent-encoding":"whatwg-url/lib/percent-encoding.js"},"whatwg-url/lib/URLSearchParams.js":{"./URLSearchParams-impl":"whatwg-url/lib/URLSearchParams-impl.js"},"whatwg-url/lib/URLSearchParams-impl.js":{"./urlencoded":"whatwg-url/lib/urlencoded.js"},"whatwg-url/lib/URL.js":{"./URL-impl":"whatwg-url/lib/URL-impl.js"}};
const cache=create(null);
function load(id){if(cache[id])return cache[id].exports;const module=create(null);module.exports=create(null);cache[id]=module;factories[id](spec=>{const next=edges[id][spec];if(!next)throw new IntrinsicTypeError("Unknown private URL dependency");return load(next);},module,module.exports);return module.exports;}
  // Private fields keep the whole associated graph visible to the engine's
  // ordinary cycle collector, without relying on cyclic WeakMap ephemerons.
  let readURLState,readParamState;
  const privateParams=create(null);
  const stringCode=String.prototype.charCodeAt,stringSlice=String.prototype.slice,fromCode=String.fromCharCode;
  const objectKeys=Reflect.ownKeys,ownDescriptor=Object.getOwnPropertyDescriptor;
  const push=Array.prototype.push;
  function field(object,key,value){define(object,key,{value,writable:true,configurable:true,enumerable:true});}
  function error(code){const e=new IntrinsicTypeError('Invalid URL operation');if(code)field(e,'code',code);return e;}
  function _qInvalidURL(input,base){const e=error('ERR_INVALID_URL');field(e,'input',input);if(base!==undefined)field(e,'base',base);return e;}
  function usv(value){
    if(typeof value==='symbol')throw error();
    const s=toString(value);let out='',start=0;
    for(let i=0;i<s.length;i++){
      const c=apply(stringCode,s,[i]);
      if(c<0xd800||c>0xdfff)continue;
      if(c<=0xdbff && i+1<s.length){const d=apply(stringCode,s,[i+1]);if(d>=0xdc00&&d<=0xdfff){i++;continue;}}
      out+=apply(stringSlice,s,[start,i])+'\ufffd';start=i+1;
    }
    return start ? out+apply(stringSlice,s,[start]) : s;
  }
  function urlState(self){try{return readURLState(self).impl;}catch{throw error();}}
  function paramState(self){try{return readParamState(self);}catch{throw error('ERR_INVALID_THIS');}}
  const URLImpl=load('whatwg-url/lib/URL-impl.js').implementation;
  const ParamsImpl=load('whatwg-url/lib/URLSearchParams-impl.js').implementation;
  const urlDescriptors=descriptors(URLImpl.prototype),paramDescriptors=descriptors(ParamsImpl.prototype);
  function makeParams(impl){return new URLSearchParams(privateParams,impl);}
  class URL {
    #state;
    static {readURLState=self=>self.#state;}
    constructor(input,base=undefined){
      if(arguments.length===0)throw error('ERR_MISSING_ARGS');
      const url=usv(input),actualBase=base===undefined?undefined:usv(base);
      this.#state=_qObject({impl:new URLImpl(_qObject({}),_qArray([url,actualBase])),params:undefined});
    }
    toString(){return apply(urlDescriptors.href.get,urlState(this),[]);}
    toJSON(){return apply(urlDescriptors.href.get,urlState(this),[]);}
  }
  for(const name of ['href','origin','protocol','username','password','host','hostname','port','pathname','search','hash']){
    const d=urlDescriptors[name];
    const accessor={get(){return apply(d.get,urlState(this),[]);},...(d.set?{set(value){if(name==='href'){const input=usv(value);apply(d.set,urlState(this),[input]);}else{const state=urlState(this);apply(d.set,state,[usv(value)]);}}}:{}),enumerable:true,configurable:true};
    define(accessor.get,'name',{value:'get '+name,configurable:true});if(d.set)define(accessor.set,'name',{value:'set '+name,configurable:true});
    define(URL.prototype,name,accessor);
  }
  const searchParamsGetter=function(){let state;try{state=readURLState(this);}catch{throw error();}if(state.params===undefined)state.params=makeParams(state.impl._query);return state.params;};define(searchParamsGetter,'name',{value:'get searchParams',configurable:true});
  define(URL.prototype,'searchParams',{get:searchParamsGetter,enumerable:true,configurable:true});
  define(URL.prototype,tagSymbol,{value:'URL',configurable:true});
  function tuple(value){
    if(value===null || typeof value!=='object' && typeof value!=='function')throw error('ERR_INVALID_TUPLE');
    if(arrayIsArray(value)){if(value.length!==2)throw error('ERR_INVALID_TUPLE');return _qArray([usv(value[0]),usv(value[1])]);}
    if(typeof value[iteratorSymbol]!=='function')throw error('ERR_INVALID_TUPLE');
    const values=_qArray([]);
    // Application iteration is deliberately ordinary: getters, next/return and
    // conversion effects retain their specified order and IteratorClose.
    for(const item of value)apply(push,values,[usv(item)]);
    if(values.length!==2)throw error('ERR_INVALID_TUPLE');return values;
  }
  class URLSearchParams {
    #state;
    static {readParamState=self=>self.#state;}
    constructor(init=undefined,implementation=undefined){
      if(init===privateParams){this.#state=implementation;return;}
      let value;
      if(init===undefined)value='';
      else if(init!==null && (typeof init==='object' || typeof init==='function')){
        const method=init[iteratorSymbol];
        let existing;try{existing=readParamState(init);}catch{}
        if(method===this[iteratorSymbol] && existing){
          value=_qArray([]);for(let i=0;i<existing._list.length;i++)apply(push,value,[_qArray([existing._list[i][0],existing._list[i][1]])]);
        }else if(method!=null){
          if(typeof method!=='function')throw error('ERR_ARG_NOT_ITERABLE');
          value=_qArray([]);
          for(const pair of init)apply(push,value,[tuple(pair)]);
        }else{
          value=create(null);
          const keys=objectKeys(init);for(let i=0;i<keys.length;i++){const key=keys[i];
            const desc=ownDescriptor(init,key);
            if(desc && desc.enumerable){const name=usv(key),entry=usv(init[key]);field(value,name,entry);}
          }
        }
      }else value=usv(init);
      this.#state=new ParamsImpl(_qObject({}),_qArray([value]),_qObject({}));
    }
    get size(){return paramState(this)._list.length;}
    append(name,value){const state=paramState(this);if(arguments.length<2)throw error('ERR_MISSING_ARGS');apply(paramDescriptors.append.value,state,[usv(name),usv(value)]);}
    set(name,value){const state=paramState(this);if(arguments.length<2)throw error('ERR_MISSING_ARGS');apply(paramDescriptors.set.value,state,[usv(name),usv(value)]);}
    delete(name,value=undefined){const state=paramState(this);if(!arguments.length)throw error('ERR_MISSING_ARGS');apply(paramDescriptors.delete.value,state,[usv(name),value===undefined?undefined:usv(value)]);}
    has(name,value=undefined){const state=paramState(this);if(!arguments.length)throw error('ERR_MISSING_ARGS');return apply(paramDescriptors.has.value,state,[usv(name),value===undefined?undefined:usv(value)]);}
    get(name){const state=paramState(this);if(!arguments.length)throw error('ERR_MISSING_ARGS');return apply(paramDescriptors.get.value,state,[usv(name)]);}
    getAll(name){const state=paramState(this);if(!arguments.length)throw error('ERR_MISSING_ARGS');const result=apply(paramDescriptors.getAll.value,state,[usv(name)]);return setProto(result,arrayProto);}
    sort(){apply(paramDescriptors.sort.value,paramState(this),[]);}
    toString(){return apply(paramDescriptors.toString.value,paramState(this),[]);}
    forEach(callback,thisArg=undefined){
      const state=paramState(this);if(typeof callback!=='function')throw error('ERR_INVALID_ARG_TYPE');
      for(let i=0;i<state._list.length;i++){const pair=state._list[i];apply(callback,thisArg,[pair[1],pair[0],this]);}
    }
    entries(){return makeIterator(this,'entry');}
    keys(){return makeIterator(this,'key');}
    values(){return makeIterator(this,'value');}
  }
  define(URLSearchParams.prototype,iteratorSymbol,{value:URLSearchParams.prototype.entries,writable:true,configurable:true});
  define(URLSearchParams.prototype,tagSymbol,{value:'URLSearchParams',configurable:true});
  define(URLSearchParams.prototype,'size',{...ownDescriptor(URLSearchParams.prototype,'size'),enumerable:true});
  class ParamsIterator {
    #state;
    constructor(target,kind){this.#state=_qObject({target,kind,index:0});}
    next(){
      let state;try{state=this.#state;}catch{throw error('ERR_INVALID_THIS');}
      const list=paramState(state.target)._list;
      if(state.index>=list.length)return {value:undefined,done:true};
      const pair=list[state.index++];return {value:state.kind==='key'?pair[0]:state.kind==='value'?pair[1]:[pair[0],pair[1]],done:false};
    }
  }
  const iteratorPrototype=ParamsIterator.prototype;
  setProto(iteratorPrototype,getProto(getProto([][iteratorSymbol]())));
  Reflect.deleteProperty(iteratorPrototype,'constructor');
  define(iteratorPrototype,'next',{value:iteratorPrototype.next,writable:true,enumerable:true,configurable:true});
  define(iteratorPrototype,tagSymbol,{value:'URLSearchParams Iterator',configurable:true});
  function makeIterator(target,kind){paramState(target);return new ParamsIterator(target,kind);}
  for(const proto of [URL.prototype,URLSearchParams.prototype])for(const name of objectKeys(proto)){
    const d=ownDescriptor(proto,name);if(typeof name==='string' && name!=='constructor' && d.value)define(proto,name,{...d,enumerable:true});
  }
  const decode=decodeURIComponent,encode=encodeURIComponent,startsWith=String.prototype.startsWith,indexOf=String.prototype.indexOf;
  const posixResolve=path.posix.resolve,winResolve=path.win32.resolve;
  const toUnicode=load('tr46/index.js').toUnicode;
  const stateMachine=load('whatwg-url/lib/url-state-machine.js'),parseRecord=stateMachine.basicURLParse,serializeHost=stateMachine.serializeHost;
  function unicodeHost(value){
    const host=usv(value);
    if(host[0]==='[' ? host[host.length-1]!==']' : apply(indexOf,host,[':'])!==-1)return '';
    const record=parseRecord('http://'+host+'/');
    if(!record||record.username!==''||record.password!==''||record.port!==null||record.query!==null||record.fragment!==null||record.path.length!==1||record.path[0]!=='')return '';
    const ascii=serializeHost(record.host),result=toUnicode(ascii,_qObject({checkHyphens:false,checkBidi:true,checkJoiners:true,useSTD3ASCIIRules:false,transitionalProcessing:false,verifyDNSLength:false,ignoreInvalidPunycode:false}));
    // The fixed Oracle preserves accepted ASCII ACE fallback hosts as well as
    // canonical IPv4/IPv6 spellings, even when strict TR46 decoding fails.
    return result.error?ascii:result.domain;
  }
  function fileURLToPath(input,options=undefined){
    const windows=options?.windows ?? isWindows;
    const url=typeof input==='string'?new URL(input):input;
    if(!(url?.href && url.protocol && url.auth===undefined && url.path===undefined))throw error('ERR_INVALID_ARG_TYPE');
    if(url.protocol!=='file:')throw error('ERR_INVALID_URL_SCHEME');
    const hostname=url.hostname;
    if(!windows && hostname!=='')throw error('ERR_INVALID_FILE_URL_HOST');
    let pathname=url.pathname;
    for(let i=0;i<pathname.length;i++)if(pathname[i]==='%'){
      const code=apply(stringCode,pathname,[i+2])|32;
      if(pathname[i+1]==='2'&&code===102 || windows&&pathname[i+1]==='5'&&code===99)throw error('ERR_INVALID_FILE_URL_PATH');
    }
    if(windows){let converted='';for(let i=0;i<pathname.length;i++)converted+=pathname[i]==='/'?'\\':pathname[i];pathname=converted;}
    if(apply(indexOf,pathname,['%'])!==-1)pathname=decode(pathname);
    if(windows){
      if(hostname!==''){
        pathname='\\\\'+unicodeHost(hostname)+pathname;
      }else{
        const letter=apply(stringCode,pathname,[1])|32;
        if(letter<97||letter>122||pathname[2]!==':')throw error('ERR_INVALID_FILE_URL_PATH');
        pathname=apply(stringSlice,pathname,[1]);
      }
    }
    bounded(pathname);return pathname;
  }
  function encodePath(value,windows){
    let out='';
    for(let i=0;i<value.length;i++){
      const c=apply(stringCode,value,[i]),ch=value[i];
      if(windows&&ch==='\\')out+='/';
      else if(c<=32||c>126||ch==='%'||ch==='#'||ch==='?'||ch==='\\'){
        if(c>=0xd800&&c<=0xdbff){out+=encode(apply(stringSlice,value,[i,i+2]));i++;}else out+=encode(ch);
      }else out+=ch;
    }
    return out;
  }
  function pathToFileURL(filepath,options){
    if(typeof filepath!=='string')throw error('ERR_INVALID_ARG_TYPE');
    const windows=options?.windows ?? isWindows;
    const isUNC=windows && apply(startsWith,filepath,['\\\\']);
    bounded(filepath);
    let resolved=isUNC?filepath:apply(windows?winResolve:posixResolve,undefined,[filepath]);
    bounded(resolved);
    if(isUNC || windows&&apply(startsWith,resolved,['\\\\'])){
      const extended=apply(startsWith,resolved,['\\\\?\\UNC\\']),prefix=extended?8:2;
      const end=apply(indexOf,resolved,['\\',prefix]);
      if(end===-1||end===2)throw error('ERR_INVALID_ARG_VALUE');
      const hostname=apply(stringSlice,resolved,[prefix,end]),tail=apply(stringSlice,resolved,[end]);
      return new URL('file://'+hostname+encodePath(tail,true));
    }
    const last=filepath[filepath.length-1];
    if((last==='/'||windows&&last==='\\')&&resolved[resolved.length-1]!==path.sep)resolved+='/';
    const encoded=encodePath(resolved,windows);
    return new URL('file://'+(encoded[0]==='/'?'':'/')+encoded);
  }
  function legacyParse(input,parseQueryString=false,slashesDenoteHost=false){
    const text=usv(input);bounded(text);const result=_qObject({protocol:null,slashes:null,auth:null,host:null,port:null,hostname:null,hash:null,search:null,query:null,pathname:null,path:null,href:text});
    const hashAt=apply(indexOf,text,['#']),withoutHash=hashAt===-1?text:apply(stringSlice,text,[0,hashAt]);
    const queryAt=apply(indexOf,withoutHash,['?']),withoutQuery=queryAt===-1?withoutHash:apply(stringSlice,withoutHash,[0,queryAt]);
    const hasHash=hashAt!==-1,hasQuery=queryAt!==-1;
    // Colons in a path segment or authority do not introduce a scheme.
    const scheme=apply(regexpDescriptors.exec.value,/^[A-Za-z][A-Za-z0-9+.-]*:/,[withoutQuery]);
    const protocolEnd=scheme ? scheme[0].length-1 : -1;
    let parsed;
    if(scheme)try{parsed=new URL(text);}catch{}
    if(parsed && protocolEnd!==-1 && !apply(startsWith,text,[apply(stringSlice,text,[0,protocolEnd+1])+'//']) && parsed.hostname==='')parsed=undefined;
    if(apply(startsWith,text,['//'])){
      if(!slashesDenoteHost){parsed=undefined;}
      else{try{parsed=new URL('http:'+text);}catch{}}
    }
    if(parsed){
      const protocol=parsed.protocol,host=parsed.host,search=parsed.search,hash=parsed.hash,pathname=parsed.pathname;
      result.protocol=protocol||null;
      result.slashes=apply(startsWith, text, ['//']) || protocolEnd!==-1 && apply(startsWith,text,[apply(stringSlice,text,[0,protocolEnd+1])+'//']) ? true : null;
      if(apply(startsWith,text,['//']))result.slashes=true;
      const authorityStart=apply(startsWith,text,['//'])?2:(protocolEnd!==-1?protocolEnd+1:-1);
      const authorityEnd=authorityStart<0?-1:(()=>{const slash=apply(indexOf,text,['/',authorityStart]),q=apply(indexOf,text,['?',authorityStart]),h=apply(indexOf,text,['#',authorityStart]);let end=text.length;if(slash!==-1&&slash<end)end=slash;if(q!==-1&&q<end)end=q;if(h!==-1&&h<end)end=h;return end;})();
      const authority=authorityStart<0||authorityEnd<0?'':apply(stringSlice,text,[authorityStart,authorityEnd]);
      const at=apply(indexOf,authority,['@']);
      if(at!==-1){const rawAuth=apply(stringSlice,authority,[0,at]);result.auth=decode(rawAuth);}
      else if(parsed.username||parsed.password!=='')result.auth=decode(parsed.username)+(parsed.password!==''?':'+decode(parsed.password):'');
      result.host=host||null;result.hostname=parsed.hostname||null;result.port=parsed.port||null;
      result.hash=hasHash?(hash||apply(stringSlice,text,[hashAt])):null;
      result.search=hasQuery?(search||'?'):null;result.query=hasQuery?(search?apply(stringSlice,search,[1]):''):null;
      result.pathname=pathname||null;result.path=(pathname||'')+(result.search||'')||null;
      result.href=apply(startsWith,text,['//'])?text:parsed.href;
      if(apply(startsWith,text,['//'])){result.protocol=null;result.href=text;}
      return result;
    }
    if(protocolEnd>0){
      result.protocol=apply(stringSlice,text,[0,protocolEnd+1]);
      const opaque=apply(stringSlice,withoutQuery,[protocolEnd+1]),at=apply(indexOf,opaque,['@']);
      if(at!==-1){result.auth=decode(apply(stringSlice,opaque,[0,at]));const host=apply(stringSlice,opaque,[at+1]);result.host=host||null;result.hostname=host||null;}
      else if(opaque && opaque[0]!=='/'){result.host=opaque;result.hostname=opaque;}
      else result.pathname=opaque||null;
      result.hash=hasHash?apply(stringSlice,text,[hashAt]):null;result.search=hasQuery?'?'+apply(stringSlice,withoutHash,[queryAt+1]):null;result.query=hasQuery?apply(stringSlice,withoutHash,[queryAt+1]):null;
      result.path=result.pathname||null;return result;
    }
    const pathname=queryAt===-1?withoutHash:apply(stringSlice,withoutHash,[0,queryAt]),query=queryAt===-1?null:apply(stringSlice,withoutHash,[queryAt+1]);
    result.hash=hashAt===-1?null:apply(stringSlice,text,[hashAt]);result.search=queryAt===-1?null:'?'+query;result.query=query;
    result.pathname=pathname||null;result.path=(pathname||'')+(result.search||'')||null;return result;
  }
  function escapeDelimiters(text, path) {
    let output = '', start = 0;
    for (let i = 0; i < text.length; i++) {
      if (text[i] !== '#' && !(path && text[i] === '?')) continue;
      output += apply(stringSlice, text, [start, i]) + (text[i] === '#' ? '%23' : '%3F');
      start = i + 1;
    }
    return start ? output + apply(stringSlice, text, [start]) : text;
  }

  function formatField(value) {
    const text = usv(value || '');
    // Bound expansion before encoding. The whole result is checked again.
    bounded(text);
    return text;
  }

  function urlFormat(input, options) {
    if (typeof input === 'string') input = legacyParse(input);
    if (input === null || typeof input !== 'object') throw error('ERR_INVALID_ARG_TYPE');
    if (input instanceof URL) {
      if (options !== undefined) throw error('ERR_QAPLET_UNSUPPORTED');
      const href = apply(urlDescriptors.href.get, urlState(input), []);
      bounded(href);
      return href;
    }
    // A legacy request object serializes pathname and search separately.
    // Its path, href and query string are not substitutes for those fields.
    const auth = formatField(input.auth);
    let protocol = formatField(input.protocol);
    let pathname = formatField(input.pathname);
    let hash = formatField(input.hash);
    let host = formatField(input.host);
    if (!host) {
      host = formatField(input.hostname);
      if (host) {
        if (host[0] !== '[' && apply(indexOf, host, [':']) !== -1) host = '[' + host + ']';
        const port = formatField(input.port);
        if (port) host += ':' + port;
      }
    }
    if (host && auth) {
      let encoded = '', start = 0;
      for (let i = 0; i < auth.length; i++) {
        if (auth[i] !== ':') continue;
        encoded += encode(apply(stringSlice, auth, [start, i])) + ':';
        start = i + 1;
      }
      host = encoded + encode(apply(stringSlice, auth, [start])) + '@' + host;
    }
    let search = formatField(input.search);
    const query = input.query;
    if (!search && query != null && typeof query === 'object')
      throw error('ERR_QAPLET_UNSUPPORTED');
    if (protocol && protocol[protocol.length - 1] !== ':') protocol += ':';
    pathname = escapeDelimiters(pathname, true);
    if (input.slashes || (host && (protocol === 'http:' || protocol === 'https:' ||
        protocol === 'ws:' || protocol === 'wss:' || protocol === 'file:' ||
        protocol === 'ftp:' || protocol === 'gopher:'))) {
      host = '//' + host;
      if (pathname && pathname[0] !== '/') pathname = '/' + pathname;
    } else if (protocol === 'file:') host = '//' + host;
    if (search && search[0] !== '?') search = '?' + search;
    if (hash && hash[0] !== '#') hash = '#' + hash;
    const result = protocol + host + pathname + escapeDelimiters(search, false) + hash;
    bounded(result);
    return result;
  }
  setModuleService(input=>URLImpl.canParse(usv(input)));
  return {URL,URLSearchParams,fileURLToPath,pathToFileURL,parse:legacyParse,format:urlFormat};
})
