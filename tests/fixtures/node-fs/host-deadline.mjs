import fs from 'node:fs';
import {arm,READ_DELAY} from 'host:faults';
const fd=fs.openSync('qaplet-fs-26-deadline.tmp','w+');fs.writeSync(fd,'data');
arm(READ_DELAY);fs.readSync(fd,Buffer.alloc(1),0,1,0);
throw new Error('native active overrun continued');
