import fs from 'node:fs';
import {capture} from 'host:files';
const n=fs.openSync('windows-owned.tmp',0x20000142);fs.writeSync(n,'owned');capture(n);await new Promise(()=>{});
