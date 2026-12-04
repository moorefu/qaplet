import process from 'node:process';
import {observe} from 'host:process07';
function refused(action) {
  try { action();throw new Error('limit accepted'); }
  catch(error) { if(!(error instanceof RangeError) || error.code !== 'ERR_QAPLET_LIMIT') throw error; }
}
process.env.A='one';process.env.B='two';
refused(()=>{process.env.C='three';});
refused(()=>{process.env.A='hello world';});
if(process.env.A!=='one' || process.env.B!=='two' || process.env.C!==undefined) throw new Error('atomic environment refusal');
delete process.env.B;process.env.A='hello world';
if(process.env.A!=='hello world') throw new Error('environment reuse');
delete process.env.A;process.env.C='ok';observe();
