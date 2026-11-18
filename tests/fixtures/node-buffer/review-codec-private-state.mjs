// Public codec results under inherited-property pollution. No private state read.
const define=Object.defineProperty,descriptor=Object.getOwnPropertyDescriptor,setProto=Object.setPrototypeOf,remove=Reflect.deleteProperty;
const fields=['need','value','seen','low','high','byte','stream','fatal','ignoreBOM'],saved=[];
const utf8=new Uint8Array([0xc3,0xa9]),utf16=new Uint8Array([0x3d,0xd8,0,0xde]);let hooks=0,semantic=0;
try{
  for(let i=0;i<fields.length;i++){const key=fields[i],prior=descriptor(Object.prototype,key);saved[i]=prior?setProto(prior,null):prior;define(Object.prototype,key,{__proto__:null,configurable:true,get(){hooks++;throw new Error('inherited codec field');}});}
  if(Buffer.from('é😀').toString('utf8')!=='é😀'||new TextDecoder().decode(utf8)!=='é'||new TextDecoder('utf-8',null).decode(utf8,null)!=='é'||new TextDecoder('utf-16le').decode(utf16)!=='😀')throw new Error('Private codec state result');
  const options=Object.create(null);define(options,'fatal',{__proto__:null,get(){semantic++;return false;}});define(options,'ignoreBOM',{__proto__:null,get(){semantic++;return false;}});
  const decoder=new TextDecoder('utf-8',options),stream=Object.create(null);define(stream,'stream',{__proto__:null,get(){semantic++;return false;}});if(decoder.decode(utf8,stream)!=='é')throw new Error('Semantic codec options');
}finally{for(let i=fields.length-1;i>=0;i--){if(saved[i])define(Object.prototype,fields[i],saved[i]);else remove(Object.prototype,fields[i]);}}
if(hooks||semantic!==5)throw new Error('Private dictionary isolation and exact explicit getter ordering');
