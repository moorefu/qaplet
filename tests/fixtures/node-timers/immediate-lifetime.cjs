// Public handle methods only: Immediate stops being referenced before delivery.
const check=(value,message)=>{if(!value)throw new Error(message);};
const removed=setImmediate(()=>{throw new Error('cleared immediate ran');});
check(removed.hasRef(),'new immediate ref');
clearImmediate(removed);
check(removed.hasRef()===false,'cleared immediate ref');
check(removed.ref()===removed && removed.hasRef()===false,'cleared ref reactivated');
check(removed.unref()===removed && removed.hasRef()===false,'cleared unref');
let calls=0;
const live=setImmediate(function(){
  check(this===live && this.hasRef()===false,'immediate callback ref');
  check(this.ref()===this && this.hasRef()===false,'delivering ref reactivated');
  ++calls;
});
setTimeout(()=>{
  check(calls===1 && live.hasRef()===false,'fired immediate ref');
  check(live.ref()===live && live.hasRef()===false,'fired ref reactivated');
},20);
