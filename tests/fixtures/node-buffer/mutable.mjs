const assert=(ok,message)=>{if(!ok)throw new Error(message);};
let ab=new ArrayBuffer(4,{maxByteLength:16}),b=Buffer.from(ab,1,2);
b.set([7,8]);ab.resize(12);assert(b.length===2&&b.buffer===ab,'fixed view after grow');
ab.resize(1);assert(b.length===0,'out of bounds after shrink');
ab.resize(8);assert(b.length===2&&b[0]===0&&b[1]===0,'regrowth clears');
const moved=ab.transfer(10);assert(ab.detached&&b.length===0&&moved.byteLength===10&&moved.resizable,'transfer');
const zero=moved.transfer(0);assert(zero.byteLength===0&&moved.detached,'transfer empty');
const shared=new SharedArrayBuffer(4,{maxByteLength:16});b=Buffer.from(shared,1,2);b[0]=42;shared.grow(12);
assert(b.buffer===shared&&b.length===2&&new Uint8Array(shared)[1]===42,'shared growth');
