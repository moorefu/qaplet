const descriptor = Object.getOwnPropertyDescriptor(globalThis, 'global');
if (global !== globalThis || descriptor.value !== globalThis || !descriptor.enumerable ||
    !descriptor.writable || !descriptor.configurable) throw new Error('Node global alias');
const replacement = {};
try {
  globalThis.global = replacement;
  if (global !== replacement || globalThis === replacement) throw new Error('Node global assignment');
} finally { Object.defineProperty(globalThis, 'global', descriptor); }
const original=process;
process.env={BEFORE:'first'};process.argv=['facade before'];
const namespace=await import('node:process');
if(namespace.default!==original || namespace.env!==original.env || namespace.argv!==original.argv)throw new Error('first native facade current values');
const env=namespace.env,argv=namespace.argv;
process.env={AFTER:'second'};process.argv=['facade after'];
const again=await import('node:process');
if(again!==namespace || namespace.default!==process || namespace.env!==env || namespace.argv!==argv || env===process.env || argv===process.argv)throw new Error('initialized facade values changed');
