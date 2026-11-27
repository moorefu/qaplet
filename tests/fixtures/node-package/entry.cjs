const fs=require('node:fs');if(typeof fs.fstatSync==='function')for(const fd of [0,1,2])if(!fs.fstatSync(fd).isFile())throw Error('regular stdio');
if(require('entry-pkg')!==42)throw Error('package body');
