import process from 'node:process';
import {tmpdir} from 'node:os';
function check(value){if(!value)throw new Error('tmpdir precedence and normalization');}
const windows=process.platform==='win32';
for(const key of ['TMPDIR','TMP','TEMP'])delete process.env[key];
if(windows){
  process.env.SystemRoot='C:\\qaplet07';process.env.windir='D:\\ignored';
  check(tmpdir()==='C:\\qaplet07\\temp');
  process.env.TMP='D:\\second\\';check(tmpdir()==='D:\\second');
  process.env.TEMP='C:\\first\\';check(tmpdir()==='C:\\first');
  process.env.TEMP='';check(tmpdir()==='D:\\second');
  process.env.TEMP='C:\\';check(tmpdir()==='C:\\');
  process.env.TEMP='C:\\tail\\\\';check(tmpdir()==='C:\\tail\\');
}else{
  check(tmpdir()==='/tmp');
  process.env.TEMP='/third/';check(tmpdir()==='/third');
  process.env.TMP='/second/';check(tmpdir()==='/second');
  process.env.TMPDIR='/first/';check(tmpdir()==='/first');
  process.env.TMPDIR='';check(tmpdir()==='/second');
  process.env.TMP='';check(tmpdir()==='/third');
  process.env.TEMP='';check(tmpdir()==='/tmp');
  process.env.TMPDIR='/';check(tmpdir()==='/');
  process.env.TMPDIR='//';check(tmpdir()==='/');
  process.env.TMPDIR='/tail//';check(tmpdir()==='/tail/');
}
