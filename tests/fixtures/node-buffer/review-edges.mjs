const assert=(ok,message)=>{if(!ok)throw new Error(message);};
const thrown=(f,name,code)=>{let error;try{f();}catch(e){error=e;}assert(error&&error.name===name&&error.code===code,'error shape');};
for(const method of ['slice','subarray']){
 const seen=[],start={valueOf(){seen.push('start');return -3;}},end={valueOf(){seen.push('end');return -1;}};
 assert(Buffer.from([10,20,30,40])[method](start,end).join(',')==='20,30'&&seen.join(',')==='start,end','one ordered conversion');
 const marker={};let endCalls=0,error;
 try{Buffer.from([1,2])[method]({valueOf(){throw marker;}},{valueOf(){endCalls++;return 1;}});}catch(e){error=e;}
 assert(error===marker&&endCalls===0,'start error before end');
}
for(const total of [undefined,null,2,-1,Infinity,NaN,1n,Symbol('length'),{valueOf(){throw new Error('unused');}}])assert(Buffer.concat([],total).length===0,'empty concat ignores total');
thrown(()=>Buffer.concat(null,0),'TypeError','ERR_INVALID_ARG_TYPE');
for(const n of [.5,1,1.5]){const source=new Uint8Array([7,8]);Object.defineProperty(source,'length',{value:n});thrown(()=>Buffer.from(source),'RangeError',undefined);}
for(const [n,want] of [[-1,''],[0,''],[2,'7,8'],[32768,'7,8'],[NaN,'7,8'],[Infinity,'7,8'],[undefined,''],['1','']]){
 const source=new Uint8Array([7,8]);Object.defineProperty(source,'length',{value:n});assert(Buffer.from(source).join(',')===want,'typed own length branch '+String(n));
}
const extended=new Uint8Array([7,8]);Object.defineProperty(extended,'length',{value:3});const copied=Buffer.from(extended);assert(copied.length===3&&copied[0]===7&&copied[1]===8,'typed copy retained prefix');
const words=new Uint16Array([257,258]);Object.defineProperty(words,'length',{value:1});thrown(()=>Buffer.from(words),'RangeError',undefined);
assert(Buffer.from({0:7,1:8,length:1}).join(',')==='7','array-like keeps declared length');
for(const split of [0,1,2,3]){
 const data=new Uint8Array([0,216,0]),d=new TextDecoder('utf-16le');
 assert(d.decode(data.subarray(0,split),{stream:true})+d.decode(data.subarray(split))==='\ufffd','one truncated UTF16 error');
 const fatal=new TextDecoder('utf-16le',{fatal:true});fatal.decode(data.subarray(0,split),{stream:true});
 thrown(()=>fatal.decode(data.subarray(split)),'TypeError','ERR_ENCODING_INVALID_ENCODED_DATA');
 assert(fatal.decode(new Uint8Array([65,0]))==='A','fatal UTF16 reset');
}
assert(new TextDecoder('utf-16le').decode(new Uint8Array([0,216,65,0,0]))==='\ufffdA\ufffd','separate UTF16 errors');
const fn=()=>{};fn.stream=true;const d=new TextDecoder();
assert(d.decode(new Uint8Array([0xc3]),fn)===''&&d.decode(new Uint8Array([0xa9]))==='é','function stream option');
const access=[];const options=()=>{};Object.defineProperty(options,'stream',{get(){access.push('stream');return false;}});
assert(d.decode(new Uint8Array([65]),options)==='A'&&access.join(',')==='stream','function option getter');
thrown(()=>d.decode(new Uint8Array([65]),3),'TypeError','ERR_INVALID_ARG_TYPE');

for(const label of ['utf8','utf-8','unicode-1-1-utf-8','unicode11utf8','unicode20utf8','x-unicode20utf8'])assert(new TextDecoder(' '+label.toUpperCase()+'\t').encoding==='utf-8','UTF8 selected label');
for(const label of ['utf-16le','utf-16','unicode','unicodefeff','ucs-2','csunicode','iso-10646-ucs-2'])assert(new TextDecoder(label).encoding==='utf-16le','UTF16 selected label');
thrown(()=>new TextDecoder('qaplet-unknown'),'RangeError','ERR_ENCODING_NOT_SUPPORTED');
