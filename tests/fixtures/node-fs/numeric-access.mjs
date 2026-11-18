import fs from 'node:fs';
const eq=(a,b)=>{if(a!==b)throw new Error('expected '+b+' got '+a);};
const err=(fn,code)=>{try{fn();}catch(e){eq(e.code,code);return;}throw new Error('missing '+code);};
const w=process.platform==='win32',create=w?256:64,append=w?8:1024;
fs.writeFileSync('readonly.tmp','seed');
let fd=fs.openSync('readonly.tmp',create|512,0o600);eq(fs.readSync(fd,Buffer.alloc(1),0,1,0),0);err(()=>fs.writeSync(fd,'X'), 'EBADF');err(()=>fs.writeSync(fd,'X',0),'EBADF');fs.closeSync(fd);eq(fs.readFileSync('readonly.tmp','utf8'),'');
fs.writeFileSync('append.tmp','seed');fd=fs.openSync('append.tmp',append);
const b=Buffer.alloc(4);eq(fs.readSync(fd,b,0,4,0),4);eq(b.toString(),'seed');
if(w){eq(fs.writeSync(fd,'X',0),1);eq(fs.readFileSync('append.tmp','utf8'),'seedX');}
else err(()=>fs.writeSync(fd,'X',0),'EBADF');
fs.closeSync(fd);
for(const flags of [-2147483648,0x40000000]){fd=fs.openSync('append.tmp',flags);fs.closeSync(fd);}
if(!w){
 fd=fs.openSync('linux-unknown-create.tmp',0x10000000|64|128|1,0o600);eq(fs.writeSync(fd,'kept'),4);fs.closeSync(fd);eq(fs.readFileSync('linux-unknown-create.tmp','utf8'),'kept');
}
