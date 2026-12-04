import {observe} from 'host:timers';
import {stdout} from 'qaplet:stdio';

const bytes=new Uint8Array(65536).fill(17);
const task=stdout.write(bytes);
bytes.fill(99);
observe('queued');
const result=await task.promise;
if(result.bytesWritten!==65536)throw new Error('logical write result');
observe('io');

let tick=false,job=false,immediate=false;
process.nextTick(()=>{tick=true;});
queueMicrotask(()=>{job=true;});
await new Promise(resolve=>{
  setImmediate(()=>{
    if(!tick || !job)throw new Error('I/O checkpoint split');
    immediate=true;
    observe('immediate');
  });
  setTimeout(()=>{
    if(!immediate)throw new Error('I/O timeout before immediate');
    observe('timeout');
    resolve();
  },1);
  const end=Date.now()+10;
  while(Date.now()<end){}
});
