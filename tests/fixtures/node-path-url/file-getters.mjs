import {URL,fileURLToPath,pathToFileURL} from 'node:url';
const eq=(a,b)=>{if(JSON.stringify(a)!==JSON.stringify(b))throw new Error('File getter order: '+JSON.stringify([a,b]));};
function failure(fn,code){let caught;try{fn();}catch(e){caught=e;}if(!caught||caught.name!=='TypeError'||(caught.code??null)!==code)throw new Error('File getter error fields');}
for(const windows of [false,true]){
  const trace=[],u=new URL('file:///C:/original');
  Object.defineProperties(u,{protocol:{get(){trace.push('protocol');return 'file:';}},hostname:{get(){trace.push('hostname');return '';}},pathname:{get(){trace.push('pathname');return windows?'/C:/changed.txt':'/changed.txt';}}});
  eq(fileURLToPath(u,{get windows(){trace.push('windows');return windows;}}),windows?'C:\\changed.txt':'/changed.txt');eq(trace,['windows','protocol','protocol','hostname','pathname']);
}
const trace=[],proxy=new Proxy(new URL('file:///a'),{get(target,key,receiver){trace.push(key);return Reflect.get(target,key,receiver);}});
failure(()=>fileURLToPath(proxy,{get windows(){trace.push('windows');return false;}}),null);eq(trace,['windows','href']);
let reads=0;const volatile=new URL('file:///a');Object.defineProperty(volatile,'protocol',{get(){return ++reads===1?'file:':'https:';}});failure(()=>fileURLToPath(volatile,{windows:false}),'ERR_INVALID_URL_SCHEME');eq(reads,2);
const chosen=()=>{};chosen.href='file:///ignored';chosen.protocol='file:';chosen.hostname='';chosen.pathname='/chosen';eq(fileURLToPath(chosen,{windows:false}),'/chosen');
const invalidTrace=[],invalid={toString(){invalidTrace.push('toString');return '/a';}};
failure(()=>pathToFileURL(invalid,{get windows(){invalidTrace.push('windows');return true;}}),'ERR_INVALID_ARG_TYPE');eq(invalidTrace,[]);
failure(()=>fileURLToPath(invalid,{get windows(){invalidTrace.push('windows');return true;}}),'ERR_INVALID_ARG_TYPE');eq(invalidTrace,['windows']);
for(const windows of [undefined,null,0,false,'yes',true]){
  const style=windows??(process.platform==='win32');eq(fileURLToPath('file:///C:/x',{windows}),style?'C:\\x':'/C:/x');
}
