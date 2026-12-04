Object.defineProperty(Object.prototype,'type',{configurable:true,get(){globalThis.metadataGetterReads=(globalThis.metadataGetterReads||0)+1;throw new Error('package metadata inherited getter');}});
if(require('./no-type/child.js')!==42 || globalThis.metadataGetterReads!==undefined) throw new Error('package own metadata fields');
