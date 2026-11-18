import process from 'node:process';
import {tmpdir} from 'node:os';
function check(value){if(!value)throw new Error('tmpdir path budget');}
function refused(action){let caught=false;try{action();}catch(error){caught=error instanceof RangeError && error.code==='ERR_QAPLET_LIMIT';}check(caught);}
export function checkBudget(limit){
  const windows=process.platform==='win32',keys=windows ? ['TEMP','TMP'] : ['TMPDIR','TMP','TEMP'];
  const separator=windows ? '\\' : '/';
  for(const key of ['TMPDIR','TMP','TEMP'])delete process.env[key];
  for(const key of keys){
    const exact='x'.repeat(limit),over=exact+'x';
    process.env[key]=exact;check(tmpdir()===exact);
    process.env[key]=over;refused(()=>tmpdir());check(process.env[key]===over);
    process.env[key]=exact+separator;check(tmpdir()===exact);
    process.env[key]=over+separator;refused(()=>tmpdir());
    const unicode='é'.repeat(limit/2);
    process.env[key]=unicode;check(tmpdir()===unicode);
    process.env[key]=unicode+'x';refused(()=>tmpdir());
    process.env[key]='recovered'+separator;check(tmpdir()==='recovered');
    delete process.env[key];
  }
  // An oversized lower-priority value is still an ordinary environment value.
  process.env[keys[1]]='z'.repeat(limit+1);process.env[keys[0]]='selected';
  check(tmpdir()==='selected');
  process.env[keys[0]]='';refused(()=>tmpdir());
  process.env[keys[1]]='';
  if(!windows){process.env.TEMP='fallback';check(tmpdir()==='fallback');delete process.env.TEMP;check(tmpdir()==='/tmp');}
  process.env[keys[0]]='reused';check(tmpdir()==='reused');
}
