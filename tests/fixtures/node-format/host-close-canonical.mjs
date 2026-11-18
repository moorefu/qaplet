import {arm,report,count} from 'host:format-close';
let limited=false;
for(let i=0;i<count+1;i++) {
  arm();
  try { await import('./canonical-link/fault-target.mjs?held='+i); }
  catch(error) { if(error.code==='ERR_QAPLET_LIMIT') limited=true; }
}
report(limited);
