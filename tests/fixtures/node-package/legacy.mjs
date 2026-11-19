import fs from 'node:fs';if(typeof fs.fstatSync==='function')for(const fd of [0,1,2])if(!fs.fstatSync(fd).isFile())throw Error('regular stdio');
if((await import('legacy-esm')).value!==49)throw Error('legacy ESM exact main');
