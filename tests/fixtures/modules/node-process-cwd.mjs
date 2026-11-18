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
const first=process.env.QAPLET_07_CWD_ONE,second=process.env.QAPLET_07_CWD_TWO;
check(typeof first === 'string' && typeof second === 'string');
chdir(first);check(cwd() === first);
chdir('child');check(cwd() === process.env.QAPLET_07_CWD_CHILD);
chdir('..');check(cwd() === first);
chdir(second);check(cwd() === second);
if(process.platform === 'win32') {
  chdir(first[0]+':');check(cwd() === first);
  chdir('\\');check(cwd() === first.slice(0,3));
  chdir(second[0]+':');check(cwd() === second);
  chdir(first);chdir(second);
  chdir(first[0]+':child');check(cwd() === process.env.QAPLET_07_CWD_CHILD);
}
chdir(original);check(cwd() === original);
