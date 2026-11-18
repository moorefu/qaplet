import fs from 'node:fs';
const failures=[];
for(const [name,bit] of [['FILEMAP',0x20000000],['TEMPORARY',0x40],['SHORT_LIVED',0x1000],['SEQUENTIAL',0x20],['RANDOM',0x10]]){
 for(const op of ['open','readFile','writeFile','appendFile']){
  const p=name+'-'+op+'.tmp';
  fs.writeFileSync(p,'seed');
  try {
   if(op==='open'){const n=fs.openSync(p,bit|2);fs.closeSync(n);}
   if(op==='readFile'&&fs.readFileSync(p,{flag:bit,encoding:'utf8'})!=='seed')throw new Error('read contents');
   if(op==='writeFile')fs.writeFileSync(p,'ok',{flag:bit|0x301});
   if(op==='appendFile')fs.appendFileSync(p,'!',{flag:bit|0x109});
   if(name==='TEMPORARY'){
    let removed=false;try{fs.readFileSync(p);}catch(e){if(e.code!=='ENOENT')throw e;removed=true;}
    if(!removed)throw new Error('temporary retained');
   }else{
    const expected=op==='writeFile'?'ok':op==='appendFile'?'seed!':'seed';
    if(fs.readFileSync(p,'utf8')!==expected)throw new Error('contents');
   }
  }catch(e){failures.push(name+'/'+op+':'+e.code);}
 }
}
if(failures.length)throw new Error(failures.join(','));
