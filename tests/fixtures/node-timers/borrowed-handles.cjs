// Borrowed public methods; no timer internals or private property assertions.
const check=(value,label)=>{if(!value)throw new Error(label);};
const typeError=fn=>{let error;try{fn();}catch(e){error=e;}check(error instanceof TypeError && error.code===undefined,'receiver TypeError');};
for(const kind of ['timeout','immediate']){
 const handle=kind==='timeout'?setTimeout(()=>{},10000):setImmediate(()=>{});
 const proto=Object.getPrototypeOf(handle);
 try{
  for(const make of [()=>({}),()=>Object.create(proto)]){
   const object=make();
   check(proto.hasRef.call(object)===(kind==='timeout'?undefined:false),'unbranded initial ref');
   check(proto.ref.call(object)===object,'borrowed ref receiver');
   check(proto.hasRef.call(object)===(kind==='timeout'),'borrowed ref state');
   check(proto.unref.call(object)===object && proto.hasRef.call(object)===false,'borrowed unref state');
   if(kind==='timeout')check(proto.refresh.call(object)===object,'borrowed refresh receiver');
  }
  const proxy=new Proxy(handle,{});
  check(proxy.hasRef()===true && proxy.unref()===proxy && handle.hasRef()===false,'proxy unref');
  check(proxy.ref()===proxy && handle.hasRef()===true,'proxy ref');
  if(kind==='timeout')check(proxy.refresh()===proxy,'proxy refresh receiver');
  for(const method of ['ref','unref','hasRef',...(kind==='timeout'?['refresh']:[])])typeError(()=>proto[method].call(null));
  if(kind==='timeout')typeError(()=>proto.ref.call(17));
  else check(proto.ref.call(17)===17,'primitive immediate ref');
  check(proto.unref.call(17)===17,'primitive unref');
  check(proto.hasRef.call(17)===(kind==='timeout'?undefined:false),'primitive hasRef');
  const thrown={tag:'receiver getter'};
  const denied=new Proxy(handle,{get(){throw thrown;}});
  let caught;try{proto.hasRef.call(denied);}catch(e){caught=e;}
  check(caught===thrown,'receiver getter identity');
 }finally{if(kind==='timeout')clearTimeout(handle);else clearImmediate(handle);}
}
