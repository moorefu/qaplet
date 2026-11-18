import process from 'node:process';
import {argv,cwd} from 'qaplet:runtime';
import {observe,role} from 'host:process07';
if(globalThis.qaplet07Marker!==undefined || process.env.QAPLET_07_INITIAL!=='kept') throw new Error('instance state shared');
globalThis.qaplet07Marker=role;
if(!Object.isFrozen(argv) || argv===process.argv || JSON.stringify(argv)!==JSON.stringify(['explicit SDK identity','application argument'])) throw new Error('explicit SDK argv');
if(process.execPath==='descriptive-host-only' || !process.execPath) throw new Error('descriptive host mistaken for executable');
const initialCwd=cwd;
const expectedCwd=process.platform==='win32' ? cwd.replace(/^\/([A-Za-z])(?:\/|$)/,(_,drive)=>drive.toUpperCase()+':\\').replaceAll('/','\\') : cwd;
if(process.cwd()!==expectedCwd)throw new Error('fresh instance cwd shared');
if(process.platform==='win32'){process.chdir(process.cwd().slice(0,2));if(process.cwd()!==expectedCwd)throw new Error('per-drive cwd shared');}
process.env.QAPLET_07_INITIAL='changed-'+role;process.env.QAPLET_07_INSTANCE_ONLY='isolated-'+role;
process.argv[0]='mutated-'+role;process.argv.push('extra');process.chdir(role===0 ? '..' : '../..');
if(argv[0]!=='explicit SDK identity' || argv.length!==2 || cwd!==initialCwd || process.cwd()===initialCwd) throw new Error('initial snapshot changed');
const child=await import('./node-process-isolation-child.mjs');
if(child.value!=='frozen import base') throw new Error('module import base moved');
observe();
