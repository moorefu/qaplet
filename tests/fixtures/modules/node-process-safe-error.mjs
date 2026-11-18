import process from 'node:process';
import os from 'node:os';
import {unsafe,observe} from 'host:process07';
if(process.platform==='win32'){
  process.env.USERPROFILE='';let caught=false;
  try{os.homedir();}catch(error){caught=true;if(error.code!=='ERR_SYSTEM_ERROR' || error.info?.errno!==-4058)throw error;}
  if(!caught)throw new Error('empty home ordinary error');
}
// Public native diagnostic must remain NONE/0: this virtual-env error did not
// come from a failing host OS call. Core remains OPEN and reusable.
observe();
const target=new Error('bounded diagnostic');
Object.defineProperty(target,'message',{get(){unsafe();throw new Error('diagnostic getter');}});
const error=new Proxy(target,{get(){unsafe();throw new Error('diagnostic proxy');}});
process.env.PAYLOAD={toString(){throw error;}};
