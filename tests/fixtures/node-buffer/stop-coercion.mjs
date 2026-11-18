import { check, stop } from 'host:backing';
globalThis.held=new ArrayBuffer(8,{maxByteLength:16});Buffer.from(held,0,4);check();
held.resize({valueOf(){try{stop();}catch(error){}return 16;}});
throw new Error('continued after stop');
