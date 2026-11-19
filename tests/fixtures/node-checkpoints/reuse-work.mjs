import {mark} from 'host:checkpoints';
import {onEvent} from 'qaplet:events';
import {submit} from 'qaplet:work';
onEvent(event=>{
  const input=new Uint8Array([17]);const task=submit('echo',input);input[0]=99;
  task.promise.then(value=>{
    if(value.length!==1 || value[0]!==42)throw Error('copied input/output');
    mark('work');process.nextTick(()=>{mark('work-tick1');process.nextTick(()=>mark('work-tick2'));});
    queueMicrotask(()=>mark('work-job'));
  });
});
mark('ready');await new Promise(()=>{});
