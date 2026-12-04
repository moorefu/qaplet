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
