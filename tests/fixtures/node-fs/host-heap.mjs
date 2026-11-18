import fs from 'node:fs';
const fd=fs.openSync('qaplet-fs-26-heap.tmp','w+');
try{let huge='x'.repeat(100000000);throw new Error(huge.length);}catch(e){}
throw new Error('engine allocation refusal recovered');
