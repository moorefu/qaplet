const fs=require('node:fs');if(typeof fs.fstatSync==='function')for(const fd of [0,1,2])if(!fs.fstatSync(fd).isFile())throw Error('regular stdio');
for(const [name,value]of[['extension',45],['directory',46],['index',47],['broken',48]])if(require('legacy-'+name)!==value)throw Error('legacy '+name);
