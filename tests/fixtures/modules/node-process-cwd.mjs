import process, {cwd,chdir} from 'node:process';
function check(value) { if (!value) throw new Error('instance cwd'); }
check(cwd === process.cwd && chdir === process.chdir);
const original=cwd();let reads=0;
for (const invalid of [null,undefined,17,{get toString(){++reads;throw new Error('getter');}}]) {
  try { chdir(invalid);throw new Error('invalid cwd accepted'); }
  catch(error) { check(error instanceof TypeError && error.code === 'ERR_INVALID_ARG_TYPE'); }
}
check(reads === 0 && cwd() === original);
try { chdir('qaplet-07-owned-missing');throw new Error('missing directory accepted'); }
catch(error) {
  check(error instanceof Error && error.code === 'ENOENT' && error.syscall === 'chdir');
  check(error.errno === (process.platform === 'win32' ? -4058 : -2) && error.path === original && error.dest === 'qaplet-07-owned-missing');
}
const separator=process.platform==='win32' ? '\\' : '/';
const entry=process.argv[1],base=entry.slice(0,entry.lastIndexOf(separator));
const first=process.env.QAPLET_07_CWD_ONE || base+separator+'07-cwd-one';
const second=process.env.QAPLET_07_CWD_TWO || base+separator+'07-cwd-two';
const childDirectory=process.env.QAPLET_07_CWD_CHILD || first+separator+'child';
check(typeof first === 'string' && typeof second === 'string');
chdir(first);check(cwd() === first);
chdir('child');check(cwd() === childDirectory);
chdir('..');check(cwd() === first);
chdir(second);check(cwd() === second);
if(process.platform === 'win32') {
  if(first[0].toLowerCase()!==second[0].toLowerCase()){chdir(first[0]+':');check(cwd() === first);}
  chdir(first);chdir('\\');check(cwd() === first.slice(0,3));
  if(first[0].toLowerCase()!==second[0].toLowerCase()){chdir(second[0]+':');check(cwd() === second);}
  chdir(first);chdir(second);
  if(first[0].toLowerCase()===second[0].toLowerCase())chdir(first);
  chdir(first[0]+':child');check(cwd() === childDirectory);
}
chdir(original);check(cwd() === original);
