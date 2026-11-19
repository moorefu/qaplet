import {mark,turn} from 'host:checkpoints';
import {onEvent} from 'qaplet:events';
let finish;
onEvent(event => {
  mark('event'+event.type);
  process.nextTick(()=>mark('event-tick'+event.type));
  Promise.resolve().then(()=>mark('event-job'+event.type));
  queueMicrotask(()=>mark('event-micro'+event.type));
  if(event.type===2)finish();
});
mark('root');
process.nextTick(()=>{mark('tick');process.nextTick(()=>mark('tick2'));Promise.resolve().then(()=>mark('tick-job'));});
turn();mark('host-return');
Promise.resolve().then(()=>{mark('job');process.nextTick(()=>mark('job-tick'));Promise.resolve().then(()=>mark('job-job'));});
queueMicrotask(()=>mark('microtask'));
await new Promise(resolve=>{finish=resolve});mark('root-end');
