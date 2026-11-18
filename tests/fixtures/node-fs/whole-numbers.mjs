import fs from 'node:fs';
const eq=(a,b)=>{if(a!==b)throw new Error('expected '+b+' got '+a);};
function error(fn,Kind,code,syscall){let e;try{fn();}catch(x){e=x;}if(!(e instanceof Kind)||e.code!==code||e.syscall!==syscall)throw new Error('numeric operand classification');}
for(const n of [1.5,NaN,Infinity,-Infinity,2147483648,-2147483649]) {
 for(const opts of [undefined,'utf8','hex'])error(()=>fs.readFileSync(n,opts),TypeError,'ERR_INVALID_ARG_TYPE');
 for(const data of ['x',new Uint8Array([120])])for(const opts of [undefined,'hex']){
  error(()=>fs.writeFileSync(n,data,opts),TypeError,'ERR_INVALID_ARG_TYPE');
  error(()=>fs.appendFileSync(n,data,opts),TypeError,'ERR_INVALID_ARG_TYPE');
 }
}
error(()=>fs.readFileSync(2147483647),Error,'EBADF','fstat');
error(()=>fs.readFileSync(2147483647,'utf8'),Error,'EBADF','read');
for(const n of [-2147483648,-1,2147483647]){
 error(()=>fs.readFileSync(n),n<0?RangeError:Error,n<0?'ERR_OUT_OF_RANGE':'EBADF',n<0?undefined:'fstat');
 error(()=>fs.readFileSync(n,'utf8'),Error,'EBADF','read');
 error(()=>fs.writeFileSync(n,'x'),Error,'EBADF','write');
 error(()=>fs.appendFileSync(n,'x'),Error,'EBADF','write');
 fs.writeFileSync(n,'');fs.appendFileSync(n,new Uint8Array());
}
const trace=[],opts={get encoding(){trace.push('encoding');return 'utf8';},get flag(){trace.push('flag');return 'bogus';},get mode(){trace.push('mode');return 438;}};
error(()=>fs.writeFileSync(1.5,'x',opts),TypeError,'ERR_INVALID_ARG_TYPE');eq(trace.join(','),'encoding,encoding,flag,encoding');
trace.length=0;error(()=>fs.readFileSync(1.5,opts),TypeError,'ERR_INVALID_ARG_TYPE');eq(trace.join(','),'encoding,encoding,encoding');
const p='borrowed.tmp';fs.writeFileSync(p,'abc');const n=fs.openSync(p,'r+');
try{const b=new Uint8Array(1);eq(fs.readSync(n,b,0,1,null),1);fs.writeFileSync(n,'X');fs.appendFileSync(n,'Y');eq(fs.readSync(n,b,0,1,0),1);eq(b[0],97);}finally{fs.closeSync(n);}
eq(fs.readFileSync(p,'utf8'),'aXY');
