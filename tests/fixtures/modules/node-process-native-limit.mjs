import process from 'node:process';
import {observe} from 'host:process07';
try {process.env.PAYLOAD='x'.repeat(65536);throw new Error('native limit accepted');}
catch(error) {if(!(error instanceof RangeError) || error.code!=='ERR_QAPLET_LIMIT') throw error;}
if(process.env.PAYLOAD!==undefined) throw new Error('rejected environment entry published');
process.env.RECOVERY='yes';delete process.env.RECOVERY;observe();
