import {onEvent} from 'qaplet:events';
onEvent(()=>{function tick(){queueMicrotask(()=>process.nextTick(tick));}process.nextTick(tick);});
