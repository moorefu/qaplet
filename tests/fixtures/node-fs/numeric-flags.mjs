import fs from 'node:fs';
const eq=(a,b)=>{if(a!==b)throw new Error('expected '+b+' got '+a);};
const err=(fn,code)=>{try{fn();}catch(e){eq(e.code,code);return e;}throw new Error('missing '+code);};
// Fixed Node v24.21.0 public fs.constants, independently observed on each OS.
const windows=process.platform==='win32';
const c=windows?{read:0,write:1,both:2,create:256,exclusive:1024,truncate:512,append:8}:{read:0,write:1,both:2,create:64,exclusive:128,truncate:512,append:1024};
let seq=0;
for(const access of [c.read,c.write,c.both])for(const extra of [0,c.create,c.exclusive,c.truncate,c.append,c.create|c.exclusive,c.create|c.truncate,c.create|c.append,c.create|c.truncate|c.exclusive,c.create|c.append|c.exclusive]){
 // Basic public open modes: read, read/write, create, exclusive create, truncate/create, append.
 if((access===c.read&&(extra&(c.truncate|c.append)))||((extra&c.truncate)&&!(extra&c.create)))continue;
 const p='numeric-'+seq+++'.tmp',flag=access|extra;
 fs.writeFileSync(p,'seed');
 if((extra&c.create)&&(extra&c.exclusive))err(()=>fs.openSync(p,flag,0o600),'EEXIST');
 else {
  const fd=fs.openSync(p,flag,0o600);
  if(access!==c.read)fs.writeSync(fd,'X');
  fs.closeSync(fd);
  eq(fs.readFileSync(p,'utf8'),extra&c.truncate?(access===c.read?'':'X'):access===c.read?'seed':extra&c.append?'seedX':'Xeed');
 }
 if(extra&c.create){
  const absent='new-'+p;const fd=fs.openSync(absent,flag,0o600);
  if(access!==c.read)fs.writeSync(fd,'ok');fs.closeSync(fd);
  eq(fs.readFileSync(absent,'utf8'),access===c.read?'':'ok');
 }
}
const p='numeric-whole.tmp';
for(const data of ['abc',Buffer.from('abc')]){
 fs.writeFileSync(p,data,{flag:c.write|c.create|c.truncate});
 fs.appendFileSync(p,'!',{flag:c.write|c.create|c.append});
 for(const encoding of [undefined,'utf8','hex']){
  const actual=fs.readFileSync(p,{flag:c.read,encoding});eq(encoding===undefined?actual.toString():actual,encoding==='hex'?'61626321':'abc!');
 }
 fs.writeFileSync(p,'X',{flag:c.write});eq(fs.readFileSync(p,'utf8'),'Xbc!');
 fs.appendFileSync(p,Buffer.from('Y'),{flag:c.write});eq(fs.readFileSync(p,'utf8'),'Ybc!');
 err(()=>fs.writeFileSync(p,'x',{flag:c.write|c.create|c.exclusive}),'EEXIST');eq(fs.readFileSync(p,'utf8'),'Ybc!');
}
// Flag validation precedes mode coercion and OS effects. No object coercion.
let touched=0;const poison={valueOf(){touched++;throw new Error('coerced');}};
for(const flag of [NaN,Infinity,-Infinity,0.5,-2147483649,2147483648]){
 err(()=>fs.openSync(p,flag,poison),'ERR_OUT_OF_RANGE');eq(touched,0);eq(fs.readFileSync(p,'utf8'),'Ybc!');
}
err(()=>fs.openSync(p,poison,poison),'ERR_INVALID_ARG_VALUE');eq(touched,0);
// Signed boundary flags with invalid access remain native open errors.
if(windows)for(const flag of [-1,2147483647,3]){eq(err(()=>fs.openSync(p,flag),'EINVAL').syscall,'open');eq(fs.readFileSync(p,'utf8'),'Ybc!');}
const zero=fs.openSync(p,-0);fs.closeSync(zero);
// Numeric flag options retain public getter order relative to mode.
let trace=[];const opts={encoding:'utf8',get flag(){trace.push('flag');return c.read;}};
eq(fs.readFileSync(p,opts),'Ybc!');eq(trace.join(','),'flag');
trace=[];fs.writeFileSync(p,'Z',{encoding:'utf8',get flag(){trace.push('flag');return c.write;},get mode(){trace.push('mode');return 0o600;}});eq(trace.join(','),'flag,mode');eq(fs.readFileSync(p,'utf8'),'Zbc!');
