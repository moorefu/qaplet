const assert=(ok,message)=>{if(!ok)throw new Error(message);};
let b=Buffer.alloc(3,9),calls=0,caught;
const value={[Symbol.toPrimitive](hint){assert(hint==='number','number hint');calls++;b[1]=4;return 1n;}};
try{b.fill(value);}catch(e){caught=e;}
assert(caught instanceof TypeError&&caught.code===undefined&&calls===1,'failing conversion once');
assert(b.join(',')==='9,4,9','user write retained without fill writes');
calls=0;b.fill({valueOf(){calls++;b[1]=8;return 258;}});
assert(calls===1&&b.join(',')==='2,2,2','successful conversion precedes fill writes');
const marker={};calls=0;
try{b.fill({valueOf(){calls++;b[2]=7;throw marker;}});}catch(e){caught=e;}
assert(caught===marker&&calls===1&&b.join(',')==='2,2,7','original user exception and side effect');
calls=0;const bound={valueOf(){calls++;return 0;}};
try{b.fill(value,bound);}catch(e){caught=e;}
assert(caught instanceof TypeError&&caught.code==='ERR_INVALID_ARG_TYPE'&&calls===0,'bounds do not coerce');
// Encoding normalization reads length, then converts only a matching label length.
const events=[];const enc={get length(){events.push('length');return 4;},toString(){events.push('string');return 'UTF8';}};
b.fill('a',0,undefined,enc);
assert(events.join(',')==='length,string'&&b.join(',')==='97,97,97','encoding normalization side effects');
let lengthCoercions=0;const odd={length:{valueOf(){lengthCoercions++;return 4;}}};
try{b.fill('x',0,0,odd);}catch(e){caught=e;}
assert(caught instanceof TypeError&&caught.code==='ERR_INVALID_ARG_TYPE'&&lengthCoercions===0,'encoding length is not numerically coerced');
const oldView=ArrayBuffer.isView,oldLower=String.prototype.toLowerCase;
try{
  const bomb=()=>{throw new Error('mutable intrinsic called');};
  ArrayBuffer.isView=bomb;String.prototype.toLowerCase=bomb;
  b.fill(new DataView(Uint8Array.of(6,7).buffer));
  assert(b.join(',')==='6,7,6','captured view intrinsic');
  b.fill('a',0,undefined,enc);assert(b.join(',')==='97,97,97','captured encoding intrinsic');
}finally{ArrayBuffer.isView=oldView;String.prototype.toLowerCase=oldLower;}
