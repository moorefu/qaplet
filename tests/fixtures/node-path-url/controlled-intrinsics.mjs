import {URL,URLSearchParams} from 'node:url';
import {Buffer} from 'node:buffer';
const define=Object.defineProperty,desc=Object.getOwnPropertyDescriptor,apply=Reflect.apply,push=Array.prototype.push,del=Reflect.deleteProperty,setProto=Object.setPrototypeOf,string=String;
const saved=[];let calls=0;
const Decoder=TextDecoder,decode=TextDecoder.prototype.decode,utf8Bytes=new Uint8Array([0xc3,0xa9]),utf16Bytes=new Uint8Array([0x3d,0xd8,0x00,0xde]);
function bomb(key){calls++;throw new Error('mutable intrinsic reached: '+string(key));}
function prior(object,key){const value=desc(object,key);return value?setProto(value,null):value;}
function replace(object,key,value){apply(push,saved,[[object,key,prior(object,key)]]);define(object,key,{__proto__:null,value:()=>bomb(key),writable:true,configurable:true});}
function getter(object,key){apply(push,saved,[[object,key,prior(object,key)]]);define(object,key,{__proto__:null,get:()=>bomb(key),configurable:true});}
try{
  for(const key of ['charCodeAt','codePointAt','toLowerCase','toUpperCase','slice','substring','startsWith','endsWith','includes','indexOf','lastIndexOf','normalize','split','replace','search','match'])replace(String.prototype,key,bomb);
  for(const key of ['push','pop','shift','unshift','splice','slice','map','filter','forEach','some','every','indexOf','includes','join','sort','entries','keys','values'])replace(Array.prototype,key,bomb);
  replace(Array.prototype,Symbol.iterator,bomb);
  replace(String.prototype,Symbol.split,bomb);replace(String.prototype,Symbol.iterator,bomb);
  replace(RegExp.prototype,'exec',bomb);replace(RegExp.prototype,Symbol.replace,bomb);
  replace(Set.prototype,'has',bomb);replace(Set.prototype,'add',bomb);
  replace(Map.prototype,'get',bomb);replace(Map.prototype,'set',bomb);replace(Map.prototype,'has',bomb);
  replace(WeakMap.prototype,'get',bomb);replace(WeakMap.prototype,'set',bomb);
  replace(TextEncoder.prototype,'encode',bomb);replace(TextDecoder.prototype,'decode',bomb);
  const typed=Object.getPrototypeOf(Uint8Array.prototype);
  replace(typed,'slice',bomb);replace(typed,'indexOf',bomb);getter(typed,'length');getter(typed,'byteLength');getter(typed,'buffer');getter(typed,'byteOffset');
  const fields=['baseURL','encoding','url','stateOverride','doNotStripQMark','get','set','value','writable','enumerable','configurable','0','stream','need','seen','low','high','byte','fatal','ignoreBOM'];for(let i=0;i<fields.length;i++)getter(Object.prototype,fields[i]);
  getter(String.prototype,'0');
  const globals=['Array','Object','String','Number','Math','Reflect','RegExp','Set','Map','WeakMap','WeakSet','Uint8Array','TextEncoder','TextDecoder'];for(let i=0;i<globals.length;i++)replace(globalThis,globals[i],bomb);
  const u=new URL('https://例え.テスト:443/a/../b?x=1#h');
  if(u.href!=='https://xn--r8jz45g.xn--zckzah/b?x=1#h')throw new Error('hardened URL result');
  const ipv6=new URL('http://[2001:0db8::1]/');if(ipv6.hostname!=='[2001:db8::1]')throw new Error('hardened IPv6');
  const p=u.searchParams;p.append('a','😀');p.append('a','two');p.sort();p.delete('a','two');
  if(p.get('a')!=='😀'||p.size!==2)throw new Error('hardened params');
  u.search='?q=%ED%A0%80&bom=%EF%BB%BF';if(p.get('q')!=='\ufffd\ufffd\ufffd'||p.get('bom')!=='\ufeff')throw new Error('hardened UTF8');
  if(new URL('constructor:foo').href!=='constructor:foo')throw new Error('hardened scheme');
  if(Buffer.from('é😀').toString('utf8')!=='é😀'||apply(decode,new Decoder(),[utf8Bytes])!=='é'||apply(decode,new Decoder('utf-16le'),[utf16Bytes])!=='😀')throw new Error('hardened private codec dictionaries');
}finally{
  for(let i=saved.length-1;i>=0;i--){const entry=saved[i],object=entry[0],key=entry[1],value=entry[2];if(value)define(object,key,value);else del(object,key);}
}
if(calls)throw new Error('Intrinsic hooks observed');
