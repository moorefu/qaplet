import fs from 'node:fs';
const eq=(a,b)=>{if(a!==b)throw new Error('expected '+b+' got '+a);};
function error(fn,Kind,code){let e;try{fn();}catch(x){e=x;}if(!(e instanceof Kind)||e.code!==code||e.syscall!==undefined)throw new Error('argument error classification');}
const max=9223372036854775807n, b=new Uint8Array(2);
error(()=>fs.readSync('invalid',b,0,1,max),RangeError,'ERR_OUT_OF_RANGE');
error(()=>fs.readSync('invalid',b,0,2,max-1n),RangeError,'ERR_OUT_OF_RANGE');
error(()=>fs.readSync('invalid',b,0,1,max-1n),TypeError,'ERR_INVALID_ARG_TYPE');
eq(fs.readSync('invalid',b,0,0,max),0);
error(()=>fs.readSync('invalid',b,0,0,max+1n),RangeError,'ERR_OUT_OF_RANGE');
eq(fs.readSync('invalid',b,0,4294967296,max),0);
const trace=[],v=new Uint8Array(2);Object.defineProperty(v,'byteLength',{get(){trace.push('bytes');return 2;}});
error(()=>fs.readSync('invalid',v,{get offset(){trace.push('offset');return 0;},get length(){trace.push('length');return {valueOf(){trace.push('coerce');return 1;}};},get position(){trace.push('position');return max;}}),RangeError,'ERR_OUT_OF_RANGE');
eq(trace.join(','),'offset,length,position,coerce');
const p='extent.tmp';fs.writeFileSync(p,'abc');const n=fs.openSync(p,'r');
try{error(()=>fs.readSync(n,b,0,1,max),RangeError,'ERR_OUT_OF_RANGE');eq(fs.readSync(n,b,0,1,null),1);eq(b[0],97);eq(fs.readSync(n,b,0,1,-1n),1);eq(b[0],98);}finally{fs.closeSync(n);}
eq(fs.readFileSync(p,'utf8'),'abc');
