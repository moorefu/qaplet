import process from 'node:process';
import {observe} from 'host:process07';
function refused(action){try{action();throw new Error('budget accepted');}catch(error){if(!(error instanceof RangeError) || error.code!=='ERR_QAPLET_LIMIT')throw error;}}
for(let i=0;i<1024;++i)process.env['KEY_'+i]='v';
refused(()=>{process.env.EXTRA='v';});
for(let i=0;i<1024;++i)delete process.env['KEY_'+i];
process.env.K='x'.repeat(1048573);refused(()=>{process.env.K+='x';});
if(process.env.K.length!==1048573)throw new Error('byte refusal changed value');
delete process.env.K;process.env.REUSE='yes';delete process.env.REUSE;
const before=process.cwd();refused(()=>process.chdir('x'.repeat(32769)));
if(process.cwd()!==before)throw new Error('path refusal changed cwd');
observe();
