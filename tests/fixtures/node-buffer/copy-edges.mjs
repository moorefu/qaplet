const assert=(ok,message)=>{if(!ok)throw new Error(message);};
for(const targetStart of [Infinity,-Infinity,NaN,'no-number']){
  const target=Buffer.alloc(2);assert(Buffer.from([7]).copy(target,targetStart)===1&&target[0]===7,'copy nonfinite target offset');
}
for(const sourceStart of [Infinity,-Infinity,NaN])assert(Buffer.from([7]).copy(Buffer.alloc(2),0,sourceStart)===1,'copy nonfinite source offset');
assert(Buffer.from([7]).copy(Buffer.alloc(2),0,0,Infinity)===0,'copy nonfinite end');
let error;try{Buffer.from([7]).copy(Buffer.alloc(2),-0.5);}catch(e){error=e;}assert(error instanceof RangeError&&error.code==='ERR_OUT_OF_RANGE','negative fractional copy offset');
const storage=new ArrayBuffer(4),view=new DataView(storage);
assert(Buffer.from([1,2,3]).copy(view,1)===3&&new Uint8Array(storage).join(',')==='0,1,2,3','DataView copy target');
const words=new Uint16Array(2);assert(Buffer.from([1,2,3,4]).copy(words)===4&&new Uint8Array(words.buffer).join(',')==='1,2,3,4','typed copy uses byte length');
const detached=Buffer.from(new ArrayBuffer(1));detached[0]=7;detached.buffer.transfer(0);assert(detached.copy(Buffer.alloc(2))===0,'detached empty source');
