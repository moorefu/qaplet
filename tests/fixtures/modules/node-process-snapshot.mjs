import process from 'node:process';
import {cwd as initialCwd} from 'qaplet:runtime';
import {spawn} from 'qaplet:process';
import {self,launcher,observe} from 'host:process07';
// The Host explicitly supplies a launcher that supports this fixture. execPath
// alone does not promise an arbitrary embedding application accepts JS entries.
const executable=launcher || self;
function args(cwd,value) {return [executable,...(launcher ? [self] : []),'--snapshot-child',cwd,value];}
process.env.QAPLET_07_INITIAL='current snapshot';process.chdir('..');
const acceptedCwd=process.cwd(),acceptedEnv={...process.env};
const child=spawn(executable,{argv:args(acceptedCwd,'current snapshot'),env:acceptedEnv,cwd:acceptedCwd,stdio:['ignore','ignore','ignore']});
acceptedEnv.QAPLET_07_INITIAL='caller mutation';process.env.QAPLET_07_INITIAL='later view';process.chdir('..');
let result=await child.exited;await child.closed;
if(!result.exited || !result.reaped || result.exitCode!==37) throw new Error('accepted current snapshot changed');
const original=spawn(executable,{argv:args(initialCwd,'kept'),stdio:['ignore','ignore','ignore']});
result=await original.exited;await original.closed;
if(!result.exited || !result.reaped || result.exitCode!==37) throw new Error('legacy default initial snapshot changed');
observe();
