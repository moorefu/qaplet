const {EventEmitter}=require('node:events');
process.removeAllListeners('warning');
process.on('warning',()=>process.exit(54));
const emitter=new EventEmitter();
emitter.setMaxListeners(1);
emitter.on('x',()=>{});
emitter.on('x',()=>{});
