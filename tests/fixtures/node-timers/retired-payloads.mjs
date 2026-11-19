import {Buffer} from 'node:buffer';
// Each live payload fits the public 8MiB Buffer maximum. Three retained 6MiB
// payloads would exceed the public 16MiB backing budget. Cleared/fired handles
// remain reachable, but no longer own callbacks/arguments they cannot deliver.
const held=[],size=6*1024*1024;
function clearedArgument(){
  const bytes=Buffer.alloc(size,17);
  const handle=setTimeout(()=>{throw new Error('cleared argument callback');},10000,bytes);
  clearTimeout(handle);held.push(handle);
  if(handle.refresh()!==handle)throw new Error('cleared refresh receiver');
}
function clearedCallback(){
  const bytes=Buffer.alloc(size,42);
  const handle=setInterval(()=>{if(bytes[0]!==42)throw new Error('callback payload');},10000);
  clearInterval(handle);held.push(handle);
}
for(let i=0;i<3;i++)clearedArgument();
for(let i=0;i<3;i++)clearedCallback();
for(let i=0;i<3;i++){
  await new Promise(resolve=>{
    const bytes=Buffer.alloc(size,99);
    held.push(setImmediate(value=>{if(value[0]!==99)throw new Error('immediate payload');resolve();},bytes));
  });
}
if(held.length!==9)throw new Error('retained public handles');
