const assert=(ok,message)=>{if(!ok)throw new Error(message);};
const unchanged=Buffer.from([7,8]);
let error;
try{unchanged.fill(1n);}catch(e){error=e;}
assert(error instanceof TypeError && error.code===undefined,'BigInt fill ordinary TypeError');
assert(unchanged.join(',')==='7,8','rejected fill preserves bytes');
const rejects=fn=>{let caught;try{fn();}catch(e){caught=e;}assert(caught instanceof TypeError&&caught.code===undefined,'ordinary TypeError without code');};
for(const create of [()=>1n,()=>Object(1n),()=>({valueOf(){return 1n;}})]){
  const b=Buffer.from([7,8]);rejects(()=>b.fill(create()));
  assert(b.join(',')==='7,8','BigInt conversion leaves bytes unchanged');
  rejects(()=>Buffer.alloc(2,create()));
}
for(const allocate of [false,true]){
  let calls=0,hint;
  const value={[Symbol.toPrimitive](h){calls++;hint=h;return 1n;}};
  const b=Buffer.from([7,8]);rejects(()=>allocate?Buffer.alloc(2,value):b.fill(value));
  assert(calls===1&&hint==='number','BigInt primitive conversion once');
  assert(b.join(',')==='7,8','custom BigInt conversion leaves bytes unchanged');
  calls=0;
  const numeric={valueOf(){calls++;return 258;}};
  const filled=allocate?Buffer.alloc(2,numeric):b.fill(numeric);
  assert(calls===1&&filled.join(',')==='2,2','numeric object conversion once');
}
for(const [value,want] of [[-1,'255,255'],[258,'2,2'],[NaN,'0,0'],[Infinity,'0,0'],[true,'1,1'],[null,'0,0']]){
  assert(Buffer.alloc(2).fill(value).join(',')===want,'numeric fill unchanged');
  assert(Buffer.alloc(2,value).join(',')===want,'numeric alloc fill unchanged');
}
assert(unchanged.fill(3).join(',')==='3,3','fill recovery');
assert(Buffer.alloc(2,4).join(',')==='4,4','allocation recovery');
