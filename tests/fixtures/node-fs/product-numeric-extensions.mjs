import fs from 'node:fs';
if(process.platform==='win32'){
 const p='extensions.tmp';fs.writeFileSync(p,'seed');
 for(const bit of [0x10,0x20,0x40,0x1000,0x02000000,0x04000000,0x08000000,0x10000000,0x20000000])for(const call of [()=>fs.openSync(p,bit|0x301),()=>fs.writeFileSync(p,'X',{flag:bit|0x301}),()=>fs.appendFileSync(p,'X',{flag:bit|0x109}),()=>fs.readFileSync(p,{flag:bit,encoding:'utf8'})]){
  let caught=false;try{call();}catch(e){if(e.code!=='ERR_QAPLET_UNSUPPORTED')throw e;caught=true;}if(!caught)throw new Error('extension admitted');if(fs.readFileSync(p,'utf8')!=='seed')throw new Error('extension side effect');
 }
}
