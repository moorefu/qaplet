import processDefault, {nextTick} from 'node:process';
if (processDefault !== process || nextTick !== process.nextTick) throw Error('nextTick identity');
for (const value of [undefined,null,0,'text',{},[]]) {
  for (const schedule of [nextTick,queueMicrotask]) {
    let error;try { schedule(value); } catch(e) { error=e; }
    if (!(error instanceof TypeError) || error.code !== 'ERR_INVALID_ARG_TYPE' || error.errno !== undefined || error.syscall !== undefined) throw Error('invalid callback fields');
  }
}
let roots={value:42}, original=roots;
nextTick(function(a,b){ 'use strict'; if (this!==undefined || a!==original || b!==7 || a.value!==42) throw Error('retained arguments/receiver'); },roots,7);
roots=null;
queueMicrotask(function(){ 'use strict';if(this!==undefined || arguments.length) throw Error('microtask receiver/arguments'); },123);
for (const key of ['NODE_OPTIONS','NODE_PATH','NODE_EXTRA_CA_CERTS','NODE_ICU_DATA']) if (process.env[key]!==undefined) throw Error('ambient Node environment leaked');
