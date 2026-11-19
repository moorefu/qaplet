const check=(ok,label)=>{if(!ok)throw new Error(label);};
const warningNames=new Set();
process.removeAllListeners('warning');
process.on('warning', warning=>{check(warning instanceof Error,'warning Error');warningNames.add(warning.name);});
let forbidden=0;
for(const make of [setTimeout,setInterval,setImmediate])for(const callback of [undefined,null,17,'code',{}]){
  let error;try{make(callback);}catch(e){error=e;}
  check(error instanceof TypeError && error.code==='ERR_INVALID_ARG_TYPE','callback validation');
}
const seen=[];
const duration={valueOf(){seen.push('valueOf');return '1.8';},toString(){throw new Error('unexpected toString');}};
const h=setTimeout(()=>forbidden++,duration);clearInterval(h);
check(seen.join(',')==='valueOf','one delay conversion');
for(const ms of [undefined,null,false,0,-1,NaN,Infinity,2147483648,0.8,1.9,'2',{}]){
  const h=setTimeout(()=>forbidden++,ms);clearTimeout(h);clearTimeout(h);
}
for(const ms of [1n,Symbol('delay')]){
  let error;try{setTimeout(()=>forbidden++,ms);}catch(e){error=e;}
  check(error instanceof TypeError && !('code' in error),'multiplicative coercion');
}
const thrown={};let error;
try{setInterval(()=>{}, {valueOf(){throw thrown;}});}catch(e){error=e;}
check(error===thrown,'coercion exception identity');
for(const clear of [clearTimeout,clearInterval,clearImmediate])for(const value of [undefined,null,0,'missing',{}])check(clear(value)===undefined,'clear unknown');
setTimeout(()=>{
  check(!forbidden,'cancelled callback');
  for(const name of ['TimeoutNegativeWarning','TimeoutNaNWarning','TimeoutOverflowWarning'])check(warningNames.has(name),'warning '+name);
},10);
