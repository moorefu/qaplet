import fs from 'node:fs';
import {capture} from 'host:files';
fs.writeFileSync('qaplet-fs-26-stop.tmp','safe');
fs.writeFileSync('qaplet-fs-26-stop.tmp','late',{get encoding(){capture(1);return 'utf8';}});
throw new Error('stop continued');
