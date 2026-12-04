const process=require('node:process');
process.exitCode=1;
process.removeAllListeners('warning');
globalThis.warningOrder=['before'];let importing=false;
process.on('warning',warning=>{
  if(importing||warning.code!=='MODULE_TYPELESS_PACKAGE_JSON')throw Error('deferred format warning');
  warningOrder.push('warning');
});
(async()=>{
  importing=true;const pending=import('./warning-order/a.js');importing=false;
  await pending;warningOrder.push('after');
  if(JSON.stringify(warningOrder)!=='["before","warning","body","after"]')throw Error('warning before module body');
  process.exitCode=0;
})();
