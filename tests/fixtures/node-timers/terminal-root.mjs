// Public C storage observer supplies only the scenario name and controls.
import {Buffer} from 'node:buffer';
import {onEvent} from 'qaplet:events';
import {mark,stop,mode} from 'host:timer-terminal';
const stopping=mode==='active-stop'||mode==='owned-stop';
const immediate=mode==='immediate-exit';
if(mode==='owned-exit'||mode==='owned-stop')globalThis.userOwned=Buffer.alloc(2*1024*1024,31);
function terminate(){
  mark('before');
  try{if(stopping)stop();else process.exit(23);}
  catch{globalThis.forbidden=new Uint8Array(8*1024*1024);}
  finally{globalThis.forbidden=new Uint8Array(8*1024*1024);}
  globalThis.forbidden=new Uint8Array(8*1024*1024);
}
function install(){
  const bytes=Buffer.alloc(3*1024*1024,17);let calls=0;
  function callback(value){
    if(value.length!==3*1024*1024||value[0]!==17||this!==globalThis.held)throw new Error('timer payload/receiver');
    if(immediate && this.hasRef()!==false)throw new Error('immediate ref during delivery');
    mark('fired');
    if(stopping||immediate)terminate();
    else if(++calls===1)setImmediate(()=>globalThis.held.refresh());
  }
  globalThis.held=immediate?setImmediate(callback,bytes):setTimeout(callback,1,bytes);
}
if(!stopping&&!immediate)onEvent(()=>terminate());
install();
try{await new Promise(()=>{});}
finally{globalThis.forbidden=new Uint8Array(8*1024*1024);}
