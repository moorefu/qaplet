import fs from 'node:fs';
for(const fn of [()=>fs.readFileSync('denied'),()=>fs.openSync('readonly/new','w')]){
 try{fn();throw new Error('permission refusal absent');}catch(e){if(e.code!=='EACCES'||e.constructor.name!=='Error'||typeof e.errno!=='number')throw e;}
}
fs.writeFileSync('mode.tmp','x',{mode:0o640});
