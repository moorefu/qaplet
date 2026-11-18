import {Buffer as named} from 'node:buffer';
import bare from 'buffer';
const assert=(ok,message)=>{if(!ok)throw new Error(message);};
assert(named===Buffer&&bare.Buffer===Buffer,'module constructor identities');
const expected=[];
for(const operation of ['read','write']){
  for(const kind of ['UInt','Int'])for(const suffix of ['8','16LE','16BE','32LE','32BE','LE','BE'])expected.push(operation+kind+suffix);
  for(const suffix of ['8','16LE','16BE','32LE','32BE','LE','BE']){
    expected.push(operation+'Uint'+suffix);
    assert(Buffer.prototype[operation+'Uint'+suffix]===Buffer.prototype[operation+'UInt'+suffix],'Uint alias '+suffix);
  }
  for(const kind of ['BigInt','BigUInt','BigUint'])for(const suffix of ['64LE','64BE'])expected.push(operation+kind+suffix);
  for(const suffix of ['64LE','64BE'])assert(Buffer.prototype[operation+'BigUint'+suffix]===Buffer.prototype[operation+'BigUInt'+suffix],'BigUint alias '+suffix);
  for(const kind of ['Float','Double'])for(const suffix of ['LE','BE'])expected.push(operation+kind+suffix);
}
const actual=Object.getOwnPropertyNames(Buffer.prototype).filter(n=>/^(read|write)(UInt|Uint|Int|Big|Float|Double)/.test(n)).sort();
assert(JSON.stringify(actual)===JSON.stringify(expected.sort()),'closed numeric method shape');
for(const name of expected)assert(typeof Buffer.prototype[name]==='function','callable '+name);
assert(Buffer.prototype.readUInt64LE===undefined&&Buffer.prototype.writeInt24LE===undefined,'undeclared extensions absent');
const raw=new ArrayBuffer(16),b=Buffer.from(raw),view=b.slice(3,11),alias=b.subarray(3,11);
assert(view.buffer===raw&&alias.buffer===raw,'same physical backing');
assert(view.writeBigUInt64BE(0x0123456789abcdefn)===8&&alias.readBigUInt64LE()===0xefcdab8967452301n,'BigInt aliases');
assert(view.writeDoubleLE(-0)===8&&Object.is(alias.readDoubleLE(),-0),'negative zero aliases');
assert(view.writeFloatBE(1.5,2)===6&&new DataView(raw).getFloat32(5,false)===1.5,'view offset and endian');
assert(new Uint8Array(raw)[0]===0&&new Uint8Array(raw)[15]===0,'view does not overwrite adjacent bytes');
