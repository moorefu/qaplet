const assert=(ok,message)=>{if(!ok)throw new Error(message);};
const originalView=ArrayBuffer.isView,originalReplace=String.prototype.replace,originalTrim=String.prototype.trim;
const bomb=()=>{throw new Error('replacement intrinsic invoked');};
try{
  ArrayBuffer.isView=bomb;String.prototype.replace=bomb;String.prototype.trim=bomb;
  assert(Buffer.byteLength(new Uint8Array([1,2]))===2,'captured view test');
  assert(Buffer.from([251,255]).toString('base64url')==='-_8','captured codec');
  assert(new TextDecoder(' utf-8 ').decode(new Uint8Array([65]))==='A','captured label processing');
}finally{ArrayBuffer.isView=originalView;String.prototype.replace=originalReplace;String.prototype.trim=originalTrim;}
