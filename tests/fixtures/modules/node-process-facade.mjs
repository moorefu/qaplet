const original=process;
process.env={BEFORE:'first'};process.argv=['facade before'];
const namespace=await import('node:process');
if(namespace.default!==original || namespace.env!==original.env || namespace.argv!==original.argv)throw new Error('first native facade current values');
const env=namespace.env,argv=namespace.argv;
process.env={AFTER:'second'};process.argv=['facade after'];
const again=await import('node:process');
if(again!==namespace || namespace.default!==process || namespace.env!==env || namespace.argv!==argv || env===process.env || argv===process.argv)throw new Error('initialized facade values changed');
