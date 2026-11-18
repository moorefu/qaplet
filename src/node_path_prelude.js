(function(currentPath, bounded, isWindows) {
  'use strict';
  const apply=Reflect.apply, bind=Function.prototype.bind;
  const uncurry=(fn)=>(self,...args)=>apply(fn,self,args);
  const ArrayPrototypeIncludes=uncurry(Array.prototype.includes),ArrayPrototypeJoin=uncurry(Array.prototype.join),ArrayPrototypePush=uncurry(Array.prototype.push),ArrayPrototypeSlice=uncurry(Array.prototype.slice);
  const StringPrototypeCharCodeAt=uncurry(String.prototype.charCodeAt),StringPrototypeIncludes=uncurry(String.prototype.includes),StringPrototypeIndexOf=uncurry(String.prototype.indexOf),StringPrototypeLastIndexOf=uncurry(String.prototype.lastIndexOf),StringPrototypeRepeat=uncurry(String.prototype.repeat),StringPrototypeSlice=uncurry(String.prototype.slice),StringPrototypeToLowerCase=uncurry(String.prototype.toLowerCase),StringPrototypeToUpperCase=uncurry(String.prototype.toUpperCase);
  const replace=String.prototype.replace,regexpReplace=RegExp.prototype[Symbol.replace],regexpExec=RegExp.prototype.exec;
  const regexpProperties=Object.getOwnPropertyDescriptors(RegExp.prototype),setProto=Object.setPrototypeOf,keys=Reflect.ownKeys,regexpKeys=keys(regexpProperties);
  // Private regexes must not dispatch through later public prototype mutations.
  function StringPrototypeReplace(value,pattern,replacement) {
    if(typeof pattern==='string')return apply(replace,value,[pattern,replacement]);
    setProto(pattern,null);
    for(let i=0;i<regexpKeys.length;i++){const key=regexpKeys[i];if(key!=='constructor')define(pattern,key,setProto(regexpProperties[key],null));}
    return apply(regexpReplace,pattern,[value,replacement]);
  }
  const FunctionPrototypeBind=(fn,self,...args)=>apply(bind,fn,[self,...args]);
  const CHAR_UPPERCASE_A=65,CHAR_LOWERCASE_A=97,CHAR_UPPERCASE_Z=90,CHAR_LOWERCASE_Z=122,CHAR_DOT=46,CHAR_FORWARD_SLASH=47,CHAR_BACKWARD_SLASH=92,CHAR_COLON=58,CHAR_QUESTION_MARK=63;
  const TypeErrorIntrinsic=TypeError,define=Object.defineProperty,isArray=Array.isArray;
  function StringPrototypeSplit(value,separator) {
    const result=[];setProto(result,null);let at=0,index;
    while((index=StringPrototypeIndexOf(value,separator,at))!==-1){ArrayPrototypePush(result,StringPrototypeSlice(value,at,index));at=index+separator.length;}
    ArrayPrototypePush(result,StringPrototypeSlice(value,at));return result;
  }
  function invalid() {const e=new TypeErrorIntrinsic('Invalid path argument');define(e,'code',{__proto__:null,value:'ERR_INVALID_ARG_TYPE',writable:true,enumerable:true,configurable:true});throw e;}
  function validateString(value) {if(typeof value!=='string')invalid();bounded(value);}
  function validateObject(value) {if(value===null || typeof value!=='object' || isArray(value))invalid();}
  const process={cwd:()=>currentPath(),env:new Proxy(Object.create(null),{get:(_,key)=>currentPath(key)})};
