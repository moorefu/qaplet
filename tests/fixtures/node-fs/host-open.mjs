import {openSync} from 'node:fs';
import {capture} from 'host:files';
capture(openSync('qaplet-fs-26-host.tmp','w+'));
await new Promise(()=>{});
