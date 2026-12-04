const assert=(ok,message)=>{if(!ok)throw new Error(message);};
function error(fn,kind,code){let caught;try{fn();}catch(e){caught=e;}assert(caught instanceof kind&&caught.code===code,'error class/code');}
function filled(value,rest,expected){const b=Buffer.alloc(3,0xaa);assert(b.fill(value,...rest)===b&&b.join(',')===expected,'fill bytes and return');}
filled('ab',['utf8',-1,'bogus'],'97,98,97');
filled('ab',[undefined,-1,'bogus'],'97,98,97');
filled('ab',[0,'utf8','bogus'],'97,98,97');
filled('é',[0,undefined,null],'195,169,195');
filled('',[], '0,0,0');
filled(258,[undefined,-1,'bogus'],'2,2,2');
filled(null,[],'0,0,0');
filled({valueOf(){return 257;}},[],'1,1,1');
filled(Buffer.from([6,7]),[0,undefined,'bogus'],'6,7,6');
for(const value of [1,1n,Buffer.from([6]),new Uint8Array([6])]){
  error(()=>Buffer.alloc(0).fill(value,'utf8'),TypeError,'ERR_INVALID_ARG_TYPE');
  error(()=>Buffer.alloc(0).fill(value,0,'utf8'),TypeError,'ERR_INVALID_ARG_TYPE');
}
for(const value of [1n,{valueOf(){throw new Error('must not convert');}}]){
  error(()=>Buffer.alloc(3).fill(value,-1),RangeError,'ERR_OUT_OF_RANGE');
  error(()=>Buffer.alloc(3).fill(value,0,-1),RangeError,'ERR_OUT_OF_RANGE');
  error(()=>Buffer.alloc(3).fill(value,0,4),RangeError,'ERR_OUT_OF_RANGE');
  error(()=>Buffer.alloc(3).fill(value,null),TypeError,'ERR_INVALID_ARG_TYPE');
}
for(const rest of [[0,0,'bogus'],[-1,0,'bogus']])error(()=>Buffer.alloc(0).fill('x',...rest),TypeError,'ERR_UNKNOWN_ENCODING');
error(()=>Buffer.alloc(0).fill('x',0,0,12),TypeError,'ERR_INVALID_ARG_TYPE');
error(()=>Buffer.alloc(0).fill('x',0,1,'utf8'),RangeError,'ERR_OUT_OF_RANGE');
for(const v of ['', 'zz',Buffer.alloc(0),new Uint8Array(0)]){
  assert(Buffer.alloc(0).fill(v,undefined,0,'hex').length===0,'default empty pattern');
  assert(Buffer.alloc(3,9).fill(v,0,0,'hex').join(',')==='9,9,9','explicit empty skips pattern');
}
for(const v of ['zz',Buffer.alloc(0),new Uint8Array(0)])error(()=>Buffer.alloc(3).fill(v,0,3,'hex'),TypeError,'ERR_INVALID_ARG_VALUE');
const raw=Uint8Array.of(1,2,3,4).buffer;
filled(new Uint16Array(raw),[],'1,2,3');
filled(new DataView(raw,1,2),[],'2,3,2');
filled(new Int8Array(raw,2,2),[],'3,4,3');
filled(new BigInt64Array(Uint8Array.of(5,6,7,8,9,10,11,12).buffer),[],'5,6,7');
const overlap=Buffer.from([1,2,3,4]);overlap.fill(new DataView(overlap.buffer,overlap.byteOffset+1,2));
assert(overlap.join(',')==='2,3,2,3','overlapping view pattern is stable');
assert(Buffer.alloc(3).fill(1,Number.MAX_SAFE_INTEGER).join(',')==='0,0,0','large valid offset short circuits');
error(()=>Buffer.alloc(0).fill(1,Number.MAX_SAFE_INTEGER+1),RangeError,'ERR_OUT_OF_RANGE');
