const fs=require('node:fs');if(typeof fs.fstatSync==='function')for(const fd of [0,1,2])if(!fs.fstatSync(fd).isFile())throw Error('regular stdio');
if(require('./search/file')!==43||require('./search/dir')!==44)throw Error('relative search');
