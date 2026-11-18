const assert=(ok,message)=>{if(!ok)throw new Error(message);};
const b=Buffer.alloc(8),saved={DataView,BigInt,Number,floor:Math.floor,apply:Reflect.apply,get:DataView.prototype.getFloat32,set:DataView.prototype.setFloat32};
const bomb=()=>{throw new Error('mutable intrinsic called');};
try{
  globalThis.DataView=globalThis.BigInt=globalThis.Number=bomb;Math.floor=bomb;Reflect.apply=bomb;
  saved.DataView.prototype.getFloat32=saved.DataView.prototype.setFloat32=bomb;
  Object.defineProperties(b,{buffer:{value:null},byteOffset:{value:200},byteLength:{value:0}});
  assert(b.writeFloatLE(1.5)===4&&b.readFloatLE()===1.5,'captured float operations and backing getters');
  assert(b.writeBigUInt64BE(0x123456789abcdef0n)===8&&b.readBigUInt64BE()===0x123456789abcdef0n,'captured BigInt/Number');
  assert(b.writeIntLE(-3.5,0,6)===6&&b.readIntLE(0,6)===-3,'captured integer operations');
  const indexed={0:0,1:0,2:0,3:0,4:0,5:0,6:0,7:0,length:8};
  assert(Buffer.prototype.writeDoubleLE.call(indexed,1.5)===8&&Buffer.prototype.readDoubleLE.call(indexed)===1.5,'private scalar conversion unaffected by mutable globals');
}finally{
  globalThis.DataView=saved.DataView;globalThis.BigInt=saved.BigInt;globalThis.Number=saved.Number;Math.floor=saved.floor;Reflect.apply=saved.apply;
  saved.DataView.prototype.getFloat32=saved.get;saved.DataView.prototype.setFloat32=saved.set;
}
