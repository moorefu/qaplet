import process from 'node:process';import EventEmitter from 'node:events';
const emitter=new EventEmitter();emitter.setMaxListeners(1);const order=[];
const delivered=new Promise(resolve=>process.on('warning',warning=>{order.push(warning.emitter===emitter ? 'generated' : 'manual');if(warning.emitter===emitter)resolve();}));
emitter.on('event',()=>{});emitter.on('event',()=>{});
process.emit('warning',new Error('qaplet07 manual first'));
await delivered;if(JSON.stringify(order)!=='["manual","generated"]')throw new Error('manual/deferred warning event order');
