import url from 'node:url';
const original=URL;
Object.defineProperty(original.prototype,'href',{configurable:true,get(){throw new Error('mutable public URL getter');}});
url.fileURLToPath=()=>{throw new Error('mutable public helper');};
url.pathToFileURL=()=>{throw new Error('mutable public helper');};
globalThis.URL=function(){throw new Error('mutable global constructor');};
const module=await import('./support-identity.mjs?captured#service');
if(module.ordinal!==1 || !module.meta.url.endsWith('?captured#service')) throw new Error('captured loader URL services');
