import {mark} from 'host:checkpoints';
import {stdout} from 'qaplet:stdio';
const bytes=new Uint8Array(65536);bytes.fill(17);
const task=stdout.write(bytes);bytes.fill(99);
const result=await task.promise;
if(result.bytesWritten!==65536)throw Error('logical write result');
mark('io');process.nextTick(()=>mark('io-tick'));queueMicrotask(()=>mark('io-job'));
