import {observe} from 'host:timers';
// Package-external C sets the public combined timer capacity to one.
const target=setTimeout(()=>{
  observe('entered');
  target.refresh();clearTimeout(target);
  observe('cancelled');
  let error;try{setImmediate(()=>{throw new Error('refused immediate ran');});}catch(e){error=e;}
  if(!(error instanceof RangeError) || error.code!=='ERR_QAPLET_LIMIT')throw new Error('unsafe timer quota');
  observe('limited');
  process.nextTick(()=>{
    observe('returned');
    const next=setImmediate(()=>{throw new Error('cleared recovery immediate ran');});
    observe('recovered');clearImmediate(next);observe('cleared');
  });
},1);
