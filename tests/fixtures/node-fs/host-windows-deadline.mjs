import fs from 'node:fs';import {arm} from 'host:faults';
fs.writeFileSync('mapped-deadline.tmp','seed');const n=fs.openSync('mapped-deadline.tmp',0x20000002);arm(14);fs.readSync(n,new Uint8Array(4),0,4,null);throw new Error('mapped deadline swallowed');
