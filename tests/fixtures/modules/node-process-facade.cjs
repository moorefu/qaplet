if (global !== globalThis || global.process !== process || global.Promise !== Promise)
  throw new Error('CJS global identity');
const original=process,required=require('node:process');
if(required!==original)throw new Error('CJS process identity');
required.env={BEFORE:'first'};required.argv=['facade before'];
(async()=>{
  const namespace=await import('node:process');
  if(namespace.default!==original || namespace.env!==original.env || namespace.argv!==original.argv)throw new Error('CJS first native facade values');
  const env=namespace.env,argv=namespace.argv;
  required.env={AFTER:'second'};required.argv=['facade after'];
  if(require('node:process')!==original || (await import('node:process'))!==namespace || namespace.env!==env || namespace.argv!==argv || env===required.env || argv===required.argv)throw new Error('CJS current object and initialized native facade');
})();
