import {observe} from 'host:timers';
import {onEvent} from 'qaplet:events';
import {submit} from 'qaplet:work';
const check=(ok,label)=>{if(!ok)throw new Error(label);};
let batch=0,jobs=0,tick=false,parts=0,finish;
const done=new Promise(resolve=>{finish=resolve;});
const part=()=>{if(++parts===6)finish();};
const eligible=()=>{const end=Date.now()+10;while(Date.now()<end){}};
function external(label){
  let immediate=false;
  setImmediate(()=>{immediate=true;observe(label+'-immediate');});
  setTimeout(()=>{check(immediate && batch===40,'external immediate-before-timeout');observe(label+'-timeout');part();},1);
  eligible();
}
onEvent(event=>{check(event.type===1||event.type===2,'event type');observe('event'+event.type);external('event'+event.type);});
for(let i=0;i<40;i++)setImmediate(()=>{
  check(batch===i,'same-batch FIFO');batch++;
  if(i===0){
    process.nextTick(()=>{tick=true;});
    let chain=Promise.resolve();for(let j=0;j<300;j++)chain=chain.then(()=>jobs++);
    setTimeout(()=>{check(batch===40,'timeout split immediate batch');observe('batch-timeout');part();},1);
    setImmediate(()=>{check(batch===40 && jobs===300 && tick,'nested same-check batch');observe('nested');part();});
    eligible();
  }else check(jobs===300 && tick,'checkpoint paused before next immediate');
  if(i===39){observe('batch');part();}
});
const input=new Uint8Array([17]),task=submit('echo',input);input[0]=99;
const value=await task.promise;
check(value.length===1 && value[0]===42,'copied work handoff');observe('work');external('work');
await done;observe('done');
