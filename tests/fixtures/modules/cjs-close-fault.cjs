import('host:cjs-close').then(({arm,count,report})=>{
  arm();
  for(let i=0;i<count;i++) {
    let error;try{require('./cjs-cache-child.cjs')}catch(e){error=e;}
    if(!error || error.code!=='EINTR' || error.syscall!=='close')throw Error('controlled close must fail');
  }
  let final;try{require('./cjs-cache-child.cjs')}catch(e){final=e;}
  report(final instanceof RangeError && final.code==='ERR_QAPLET_LIMIT');
});
