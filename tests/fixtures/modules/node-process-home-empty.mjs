import process from 'node:process';import os from 'node:os';
const key=process.platform==='win32' ? 'USERPROFILE' : 'HOME';process.env[key]='';
if(process.platform==='win32'){
  let caught=false;try{os.homedir();}catch(error){caught=true;if(!(error instanceof Error) || error.name!=='SystemError' || error.constructor.name!=='SystemError' || error.code!=='ERR_SYSTEM_ERROR' || error.info?.errno!==-4058 || error.info?.code!=='ENOENT' || error.info?.syscall!=='uv_os_homedir')throw new Error('empty home error fields');}
  if(!caught || process.env[key]!=='')throw new Error('empty home override');
}else if(os.homedir()!=='')throw new Error('POSIX empty home override');
delete process.env[key];if(typeof os.homedir()!=='string' || !os.homedir())throw new Error('OS home fallback after ordinary error');
