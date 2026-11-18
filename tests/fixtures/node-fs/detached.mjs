import fs from 'node:fs';
const p='qaplet-fs-26-detached.tmp';
let ab=new ArrayBuffer(4),view=new Uint8Array(ab);ab.transfer();fs.writeFileSync(p,'before');
fs.writeFileSync(p,view);if(fs.readFileSync(p).length!==0)throw new Error('detached empty view did not truncate');
let n=fs.openSync(p,'r+');if(fs.writeSync(n,view,0,0,null)!==0)throw new Error('detached zero write');fs.closeSync(n);
ab=new ArrayBuffer(4);const dv=new DataView(ab);ab.transfer();fs.writeFileSync(p,'before');
try{fs.writeFileSync(p,dv);throw new Error('detached DataView absent');}catch(e){if(!(e instanceof TypeError))throw e;}
if(fs.readFileSync(p).length!==0)throw new Error('post-open DataView exception rolled back');

ab=new ArrayBuffer(8,{maxByteLength:16});const oob=new DataView(ab,4,4);ab.resize(2);fs.writeFileSync(p,'before');
try{fs.writeFileSync(p,oob);throw new Error('out-of-bounds DataView absent');}catch(e){if(!(e instanceof TypeError))throw e;}
if(fs.readFileSync(p).length!==0)throw new Error('out-of-bounds truncation rollback');
fs.writeFileSync(p,new DataView(new ArrayBuffer(0)));
let getterCalls=0;Object.defineProperty(dv,'byteLength',{get(){getterCalls++;return 0;}});fs.writeFileSync(p,dv);if(getterCalls!==1)throw new Error('DataView override count');
if(fs.readFileSync(p).length!==0)throw new Error('public DataView metadata override skipped');

const descriptor=Object.getOwnPropertyDescriptor(DataView.prototype,'byteLength');
if(descriptor.enumerable||!descriptor.configurable||descriptor.set!==undefined||descriptor.get.name!=='get byteLength'||descriptor.get.length!==0)throw new Error('DataView getter shape');
try{descriptor.get.call({});throw new Error('DataView brand absent');}catch(e){if(!(e instanceof TypeError))throw e;}
