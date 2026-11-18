import process from 'node:process';
import {tmpdir} from 'node:os';
function check(value){if(!value)throw new Error('tmpdir path budget');}
const key=process.platform==='win32' ? 'TEMP' : 'TMPDIR';
process.env[key]='x'.repeat(32769);
let caught=false;
try{tmpdir();}catch(error){caught=error instanceof RangeError && error.code==='ERR_QAPLET_LIMIT';}
check(caught && process.env[key].length===32769);
process.env[key]='/reuse/';check(tmpdir()==='/reuse');
