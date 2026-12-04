import fs from 'node:fs';import {arm,MAPPED_COPY_DELAY} from 'host:faults';
fs.writeFileSync('mapped-deadline.tmp','seed');const n=fs.openSync('mapped-deadline.tmp',0x20000002);arm(MAPPED_COPY_DELAY);fs.readSync(n,new Uint8Array(4),0,4,null);throw new Error('mapped deadline swallowed');
