import path from 'node:path';
const eq=(a,b)=>{if(a!==b)throw new Error('Path current view: '+JSON.stringify([a,b]));};
const initial=process.cwd();
eq(path.resolve(),initial);eq(path.resolve(''),initial);eq(path.resolve('.'),initial);
process.chdir('..');const current=process.cwd();
eq(path.resolve(),current);eq(path.resolve('child'),current+path.sep+'child');
const posixCwd=process.platform==='win32'?current.replaceAll('\\','/').slice(current.replaceAll('\\','/').indexOf('/')):current;
eq(path.posix.resolve('child'),posixCwd+'/child');
eq(path.win32.resolve('child'),current.replaceAll('/','\\')+'\\child');
process.cwd=()=>{throw new Error('public cwd must not be read by private Path view');};
if(process.release.name==='qaplet')eq(path.resolve(),current);
// Restore the ordinary public method by reimporting its stable ESM binding.
// Subsequent chdir uses the captured native method, and affects this instance.
process.chdir(initial);
