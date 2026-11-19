'use strict';
let called=0;process.on('exit',code=>{if(++called!==1||code!==55)throw Error('exit event')});
process.nextTick(()=>{(async()=>process.exit(55))();throw Error('continued after exit')});
process.nextTick(()=>{throw Error('queued after exit')});
