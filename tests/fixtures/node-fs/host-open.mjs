import {openSync} from 'node:fs';
import {capture} from 'host:files';
import path from 'node:path';
const initial=process.cwd();process.chdir('..');
capture(openSync(path.basename(initial)+'/qaplet-fs-26-host.tmp','w+'));
await new Promise(()=>{});
