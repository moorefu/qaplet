import {mark} from 'host:checkpoints';
let accepted=0,called=0,refused;
const argument={value:42};
function tick(value){if(value!==argument || value.value!==42)throw Error('argument root');if(++called===accepted){mark('quota-drained');process.nextTick(()=>mark('recovered'));}}
try{for(;;){process.nextTick(tick,argument);++accepted;}}catch(e){refused=e;}
if(!(refused instanceof RangeError) || refused.code!=='ERR_QAPLET_LIMIT' || accepted===0)throw Error('native admission');

