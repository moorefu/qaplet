import process from 'node:process';
import {homedir,tmpdir} from 'node:os';
function check(value) { if(!value) throw new Error('public environment replacement'); }
const original=process.env,home=homedir(),temp=tmpdir(),root=original.SystemRoot || original.windir;
let reads=0;
try {
  const replacement={USERPROFILE:'X:\\qaplet07\\profile',HOME:'X:\\qaplet07\\home',
    get TEMP(){++reads;return 'X:\\qaplet07\\tmp\\';},get TMPDIR(){++reads;return '/qaplet07/tmp/';}};
  process.env=replacement;check(process.env===replacement && homedir()===home);
  if(process.platform==='win32')check(tmpdir()==='X:\\qaplet07\\tmp' && reads===1);
  else check(tmpdir()===temp && reads===0);
  process.env={TEMP:7};
  if(process.platform==='win32')check(tmpdir()===7);else check(tmpdir()===temp);
  process.env={};
  if(process.platform==='win32') {
    if(process.versions.qaplet)check(typeof tmpdir()==='string' && tmpdir().endsWith('\\temp') && tmpdir()!=='undefined\\temp');
    else check(tmpdir()==='undefined\\temp');
  } else check(tmpdir()===temp);
} finally {process.env=original;}
