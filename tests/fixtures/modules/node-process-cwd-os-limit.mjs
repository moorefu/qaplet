import process from 'node:process';
const before=process.cwd(),destination='q'.repeat(300);let caught=false;
try{process.chdir(destination);}catch(error){
  caught=true;if(!(error instanceof Error) || error.code!=='ENAMETOOLONG' || error.errno!==(process.platform==='win32' ? -4064 : -36) || error.syscall!=='chdir' || error.path!==before || error.dest!==destination)throw new Error('actual OS path limit fields');
}
if(!caught || process.cwd()!==before)throw new Error('actual OS path refusal or reuse');
