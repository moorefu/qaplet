// Product-only finite capacities: Node has no matching 256/1024 hard caps.
const timers=require('node:timers/promises');
const check=(ok,label)=>{if(!ok)throw new Error(label);};
async function checkAbortRegistrationScope(){
  const controller=new AbortController(), unrelated=new AbortController(), reason={};
  const signal=controller.signal, stop=event=>event.stopImmediatePropagation();
  const add=signal.addEventListener;
  signal.addEventListener('abort',stop);
  signal.addEventListener('other',stop);
  unrelated.signal.addEventListener('abort',stop);
  let options,ordinary=0;
  signal.addEventListener=function(type,callback,received){
    options=received;
    add.call(unrelated.signal,type,callback,options);
    add.call(this,'other',callback,options);
    add.call(this,type,()=>++ordinary,options);
    add.call(this,type,callback,options);
  };
  const pending=timers.setTimeout(1000,17,{signal});
  delete signal.addEventListener;
  add.call(signal,'abort',()=>++ordinary,options);
  signal.dispatchEvent(new Event('other'));
  unrelated.abort({});
  controller.abort(reason);
  let error;
  try{await pending;}catch(rejected){error=rejected;}
  check(error?.name==='AbortError' && error.cause===reason && ordinary===0,
        'timer Abort permission escaped its registration');

  const once=new AbortController();
  once.signal.addEventListener('abort',stop);
  once.signal.addEventListener=function(type,callback,received){
    add.call(this,type,callback,received);
    this.removeEventListener(type,callback);
    add.call(this,type,callback,received);
  };
  const repeated=timers.setImmediate(42,{signal:once.signal});
  once.abort(reason);
  check(await repeated===42,'timer Abort permission was reused');
}
module.exports=(async()=>{
  await checkAbortRegistrationScope();
  const controller=new AbortController(),reason={},pending=[],fillers=[];let aborted=0;
  try{
    const signal=controller.signal, prototype=EventTarget.prototype;
    const add=prototype.addEventListener, remove=prototype.removeEventListener, originalError={};
    prototype.addEventListener=function(...args){
      add.apply(this,args);
      throw originalError;
    };
    prototype.removeEventListener=function(){throw new Error('public removal override');};
    let setupFailure;
    try{await timers.setImmediate(17,{signal});}
    catch(error){setupFailure=error;}
    finally{prototype.addEventListener=add;prototype.removeEventListener=remove;}
    check(setupFailure===originalError,'original error after partial listener registration');

    for(let i=0;i<256;i++)pending.push(timers.setTimeout(60000,17,{signal:controller.signal}).then(()=>{throw new Error('pending timer resolved');},error=>{check(error.name==='AbortError' && error.code==='ABORT_ERR' && error.cause===reason,'abort identity');aborted++;}));
    let refused,sync=false,error;
    try{refused=timers.setTimeout(60000,42,{signal:controller.signal});}catch(e){sync=true;}
    check(!sync && refused instanceof Promise,'listener quota rejection channel');
    try{await refused;}catch(e){error=e;}
    check(error instanceof RangeError && error.code==='ERR_QAPLET_LIMIT','listener quota field');
    // Refused listener registration must roll back its newly reserved timer.
    for(let i=0;i<768;i++)fillers.push(setImmediate(()=>{throw new Error('checkpoint interrupted by filler');}));
    error=undefined;try{setTimeout(()=>{},60000);}catch(e){error=e;}
    check(error instanceof RangeError && error.code==='ERR_QAPLET_LIMIT','combined default timer capacity');
    controller.abort(reason);controller.abort({});
    await Promise.all(pending);
    check(aborted===256,'abort settlement count');
    for(const handle of fillers)clearImmediate(handle);fillers.length=0;
    const recovered=await timers.setTimeout(1,99,{signal:new AbortController().signal});
    check(recovered===99,'reservation recovery');
  }finally{
    controller.abort(reason);for(const handle of fillers)clearImmediate(handle);
  }
})();
