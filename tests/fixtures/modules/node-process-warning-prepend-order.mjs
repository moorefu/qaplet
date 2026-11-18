import process from 'node:process';import EventEmitter from 'node:events';
const emitter=new EventEmitter();emitter.setMaxListeners(1);const order=[];
process.prependListener('warning',warning=>{if(warning.emitter===emitter)process.emit('warning',new Error('qaplet07 prepended manual'));});
const delivered=new Promise(resolve=>process.on('warning',warning=>{order.push(warning.emitter===emitter ? 'generated' : 'manual');if(warning.emitter===emitter)resolve();}));
emitter.on('event',()=>{});emitter.on('event',()=>{});
await delivered;if(JSON.stringify(order)!=='["manual","generated"]')throw new Error('prepended manual/deferred warning event order');
