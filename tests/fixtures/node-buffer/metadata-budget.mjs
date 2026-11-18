import { check } from 'host:backing';
let held=[],refusal;
try{for(let i=0;i<100000;i++)held.push(Buffer.alloc(8));}catch(error){refusal=error;}
if(!(refusal instanceof RangeError)||refusal.code!=='ERR_QAPLET_LIMIT')throw new Error('metadata quota must be a reusable precheck');
const charged=check();if(!held.length||charged<=0)throw new Error('accepted backing remains held');
let alias=held[0].subarray(0,1);if(check()!==charged)throw new Error('existing backing alias required fresh metadata');
held=null;const retained=check();if(retained<=0||retained>charged)throw new Error('live alias retired too soon');
alias=null;if(check()!==0)throw new Error('last storage did not retire');
let recovered=Buffer.alloc(8);if(check()<=0)throw new Error('metadata capacity did not recover');
recovered=null;if(check()!==0)throw new Error('recovered backing did not retire');
