import { check } from 'host:backing';
const assert=(ok,message)=>{if(!ok)throw new Error(message);};
assert(typeof Buffer.prototype.readUInt8==='function','numeric method provided');
assert(Buffer.from([42]).readUInt8()===42,'numeric read');check(0);
const refused=fn=>{let e;try{fn();}catch(x){e=x;}assert(e instanceof RangeError && e.code==='ERR_QAPLET_LIMIT','limit error');};
let b=Buffer.alloc(8),initial=check();assert(initial>=8&&initial<=16,'actual retained capacity');check(initial);
let raw=b.buffer,sibling=new Uint8Array(raw),narrow=b.subarray(1,2);b=null;
check(initial);refused(()=>Buffer.alloc(9));
raw=null;sibling=null;check(initial);narrow=null;check(0);
let encoded=new TextEncoder().encode('abcdefghijkl'),encodedBacking=encoded.buffer;
assert(encoded.length===12&&!Buffer.isBuffer(encoded),'encoder output is not subject to single Buffer cap');
const encodedCapacity=check();assert(encodedCapacity>=12&&encodedCapacity<=16,'encoder backing uses shared managed cap');
encoded=null;check(encodedCapacity);encodedBacking=null;check(0);
raw=new ArrayBuffer(16);b=Buffer.from(raw,2,4);check(16);
b.fill('é');assert(b.toString('hex')==='c3a9c3a9','fill full backing quota');check(16);
let numeric=Buffer.from(raw,0,8),numericAlias=numeric.subarray();
for(let i=0;i<50;i++){
  assert(numeric.writeDoubleLE(-0)===8&&Object.is(numericAlias.readDoubleLE(),-0),'float at full backing quota');
  assert(numeric.writeBigInt64BE(-1n)===8&&numericAlias.readBigInt64BE()===-1n,'BigInt at full backing quota');
  assert(numeric.writeUIntLE(0x123456789abc,1,6)===7&&numericAlias.readUIntLE(1,6)===0x123456789abc,'variable at full backing quota');
  check(16);
}
let numericError;try{numeric.writeUInt32LE(1,6);}catch(e){numericError=e;}
assert(numericError instanceof RangeError&&numericError.code==='ERR_OUT_OF_RANGE','synchronous numeric bounds refusal');
assert(numeric.writeFloatBE(1.5)===4&&numericAlias.readFloatBE()===1.5,'numeric refusal recovers');check(16);numeric=null;numericAlias=null;
b.set([1,2,3,4]);b.fill(b.subarray(1,3));assert(b.join(',')==='2,3,2,3','overlap pattern');check(16);
b=null;check(16);
refused(()=>Buffer.alloc(1));raw=null;check(0);
raw=Buffer.alloc(8).buffer;initial=check();raw=raw.transfer(4);check(initial);
assert(raw.byteLength===4,'transfer length');raw.transfer(0);check(0);raw=null;
raw=Buffer.alloc(8,42).buffer;initial=check();
refused(()=>raw.transferToImmutable(32));
assert(!raw.detached && new Uint8Array(raw)[0]===42,'failed immutable transfer retains source');check(initial);
let frozen=raw.transferToImmutable(16);
assert(raw.detached && frozen.immutable && new Uint8Array(frozen)[0]===42,'immutable transfer ownership');
check(16);raw=null;check(16);refused(()=>Buffer.alloc(1));frozen=null;check(0);
raw=new ArrayBuffer(8,{maxByteLength:32});b=Buffer.from(raw,0,4);initial=check();assert(initial>=8,'adopted resizable capacity');
raw.resize(4);check(initial);raw.resize(12);const grown=check();assert(grown>=12&&grown>=initial,'actual grown capacity');
refused(()=>raw.resize(20));assert(raw.byteLength===12,'refusal does not resize');check(grown);
raw.resize(0);check(grown);raw.transfer(0);check(0);raw=null;b=null;
raw=Buffer.alloc(8).buffer;raw=raw.transfer(0);initial=check();assert(initial>0,'retained empty transfer backing');raw=null;check(0);
raw=new ArrayBuffer(8,{maxByteLength:32});b=Buffer.from(raw,0,4);
refused(()=>raw.resize({valueOf(){raw.resize(16);return 20;}}));assert(raw.byteLength===16,'coercion capacity re-read');check(16);raw=null;b=null;check(0);
raw=new ArrayBuffer(8,{maxByteLength:32});b=Buffer.from(raw,0,4);let detachedError;
try{raw.resize({valueOf(){raw.transfer(0);return 8;}});}catch(e){detachedError=e;}
assert(detachedError instanceof TypeError,'coercion detachment re-read');check(0);raw=null;b=null;
let shared=new SharedArrayBuffer(4,{maxByteLength:16});b=Buffer.from(shared);check(16);
shared.grow(12);assert(shared.byteLength===12 && b.length===4,'shared growth');check(16);
refused(()=>Buffer.alloc(1));shared=null;b=null;check(0);
assert(Buffer.allocUnsafe(4).join(',')==='0,0,0,0','allocUnsafe clears');check(0);
// Observe ownership during coercion, then after the throwing call's frame unwinds.
function rejectedAllocation(value){
  let error;try{Buffer.alloc(8,value);}catch(e){error=e;}
  assert(error instanceof TypeError&&error.code===undefined,'invalid allocation ordinary error');
}
for(const make of [()=>1n,()=>Object(1n),()=>({valueOf(){check(8);return 1n;}})]){
  rejectedAllocation(make());check(0);
  let recovered=Buffer.alloc(8,5);check(8);
  assert(recovered.join(',')==='5,5,5,5,5,5,5,5','quota reusable after unwind');
  recovered=null;check(0);
}
// Empty default fill still performs user conversion. Any temporary backing it
// creates belongs to that throwing frame until actual unwind.
function rejectedEmptyFill(){
  const empty=Buffer.alloc(0),retainedEmpty=check();let calls=0,error;
  try{empty.fill({valueOf(){calls++;const temporary=Buffer.alloc(8);check(retainedEmpty+8);return 1n;}});}catch(e){error=e;}
  assert(error instanceof TypeError&&error.code===undefined&&calls===1,'default empty conversion');
}
rejectedEmptyFill();check(0);
let empty=Buffer.alloc(0),calls=0;
empty.fill({valueOf(){calls++;return Buffer.alloc(8);}},0);
assert(calls===0,'explicit empty skips allocation side effect');empty=null;check(0);
let recovered=Buffer.alloc(8,6);check(8);
recovered.fill(new DataView(recovered.buffer,0,2));check(8);
assert(recovered.join(',')==='6,6,6,6,6,6,6,6','view fill at quota');
recovered=null;check(0);
export default 'backing lifecycle: pass';
