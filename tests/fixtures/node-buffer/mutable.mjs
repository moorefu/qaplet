const assert=(ok,message)=>{if(!ok)throw new Error(message);};
let ab=new ArrayBuffer(4,{maxByteLength:16}),b=Buffer.from(ab,1,2);
b.set([7,8]);ab.resize(12);assert(b.length===2&&b.buffer===ab,'fixed view after grow');
ab.resize(1);assert(b.length===0,'out of bounds after shrink');
ab.resize(8);assert(b.length===2&&b[0]===0&&b[1]===0,'regrowth clears');
const moved=ab.transfer(10);assert(ab.detached&&b.length===0&&moved.byteLength===10&&moved.resizable,'transfer');
const fixed=moved.transferToFixedLength(20);assert(moved.detached&&!fixed.resizable&&fixed.byteLength===20,'fixed transfer');
const zero=fixed.transfer(0);assert(zero.byteLength===0&&fixed.detached,'transfer empty');
const shared=new SharedArrayBuffer(4,{maxByteLength:16});b=Buffer.from(shared,1,2);b[0]=42;shared.grow(12);
assert(b.buffer===shared&&b.length===2&&new Uint8Array(shared)[1]===42,'shared growth');
const late=new ArrayBuffer(4,{maxByteLength:16});
assert(Buffer.from(late,{valueOf(){late.resize(8);return 1;}}).length===7,'from offset coercion re-reads backing');

for(const kind of ['object','shared','fixed','detached-fixed','detached-resizable'])for(const name of ['resize','transfer','transferToFixedLength']){
  let receiver=kind==='object'?{}:kind==='shared'?new SharedArrayBuffer(1):kind==='detached-resizable'?new ArrayBuffer(1,{maxByteLength:2}):new ArrayBuffer(1);
  if(kind==='detached-fixed'||kind==='detached-resizable')receiver.transfer();
  let conversions=0,error;
  try{ArrayBuffer.prototype[name].call(receiver,{valueOf(){conversions++;return 1;}});}catch(e){error=e;}
  const expectedConversions=kind==='object'||kind==='shared'||name==='resize'&&kind!=='detached-resizable'?0:1;
  assert(conversions===expectedConversions,'receiver validation precedes only applicable user conversion');
  assert(kind==='fixed'&&name!=='resize'?error===undefined:error instanceof TypeError,'receiver error class');
}
