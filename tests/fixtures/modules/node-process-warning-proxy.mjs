import process from 'node:process';
let reads=0,observed=0;
const proxy=new Proxy({},{get(){++reads;throw new Error('unsafe diagnostic getter after observer '+observed);}});
process.prependListener('warning',value=>{if(value!==proxy)throw new Error('warning argument changed');++observed;});
// Original Node throws from its default printer after the real observer ran.
// Qaplet B20 forbids that diagnostic trap and preserves the same listener input.
process.emit('warning',proxy);
if(reads!==0 || observed!==1)throw new Error('safe printer or actual listener delivery');
