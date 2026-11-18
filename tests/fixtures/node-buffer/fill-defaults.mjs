const assert=(ok,message)=>{if(!ok)throw new Error(message);};
function error(fn,kind,code){let caught;try{fn();}catch(e){caught=e;}assert(caught instanceof kind&&caught.code===code,'error class/code');}
// The omitted/undefined offset selects conversion even for an empty receiver.
for(const make of [()=>1n,()=>Object(1n),()=>({valueOf(){return 1n;}})]){
  for(const rest of [[],[undefined],[undefined,0],[undefined,-1],[undefined,0,'invalid']]){
    const b=Buffer.alloc(0);error(()=>b.fill(make(),...rest),TypeError,undefined);
  }
  for(const rest of [[0],[0,undefined],[0,0],[0,0,'invalid'],[1],[Number.MAX_SAFE_INTEGER]]){
    const b=Buffer.alloc(0);assert(b.fill(make(),...rest)===b,'explicit empty offset returns receiver');
  }
  assert(Buffer.alloc(0,make()).length===0,'empty allocation skips conversion');
}
for(const rest of [[],[undefined],[undefined,0],[undefined,-1]]){
  let calls=0;const b=Buffer.alloc(0),v={[Symbol.toPrimitive](hint){assert(hint==='number','numeric hint');calls++;return 7;}};
  assert(b.fill(v,...rest)===b&&calls===1,'empty default converts once');
}
for(const rest of [[0],[0,undefined],[0,0],[2,1]]){
  let calls=0;const b=Buffer.alloc(rest[0]===2?3:0),v={valueOf(){calls++;throw new Error('must skip');}};
  assert(b.fill(v,...rest)===b&&calls===0,'empty explicit path does not coerce');
}
const b=Buffer.alloc(3,9);assert(b.fill(7,undefined,0)===b&&b.join(',')==='7,7,7','undefined offset ignores end');
error(()=>Buffer.alloc(0).fill(Symbol()),TypeError,undefined);
assert(Buffer.alloc(0).fill(Symbol(),0).length===0,'explicit empty symbol skips conversion');
