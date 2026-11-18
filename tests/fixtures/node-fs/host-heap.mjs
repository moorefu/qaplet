import fs from 'node:fs';
import {capture} from 'host:files';
const fd=fs.openSync('qaplet-fs-26-heap.tmp','w+');capture(fd);
try{let huge='x'.repeat(100000000);throw new Error(huge.length);}catch(e){}
throw new Error('engine allocation refusal recovered');
