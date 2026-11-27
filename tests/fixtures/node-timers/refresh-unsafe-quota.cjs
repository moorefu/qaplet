// Qaplet finite-budget contract only: original Node has no 1024 timer cap.
const held=[];
const target=setTimeout(()=>{
  let accepted,error;
  try{
    target.refresh();
    clearTimeout(target);
    try{accepted=setImmediate(()=>{throw new Error('early-refund callback');});}catch(e){error=e;}
    if(accepted)clearImmediate(accepted);
    if(!(error instanceof RangeError) || error.code!=='ERR_QAPLET_LIMIT')throw new Error('refresh/cancel refunded an executing timer');
  }finally{for(const timer of held)clearTimeout(timer);}
  // Retirement happens after the native callback frame returns, before ticks.
  process.nextTick(()=>{const recovered=setImmediate(()=>{});clearImmediate(recovered);});
},1);
for(let i=0;i<1023;i++)held.push(setTimeout(()=>{throw new Error('quota holder fired');},10000));
