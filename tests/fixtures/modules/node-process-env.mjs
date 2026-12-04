import process, {env} from 'node:process';
import os, {homedir,tmpdir} from 'node:os';
function check(value) { if (!value) throw new Error('instance environment'); }
check(env === process.env && os.homedir === homedir && os.tmpdir === tmpdir);
const name = 'QAPLET_07_Environment';
for (const [value, expected] of [[undefined,'undefined'],[null,'null'],[17,'17'],[true,'true'],[19n,'19'],[{toString(){return 'coerced';}},'coerced']]) {
  env[name] = value;check(env[name] === expected && Object.keys(env).includes(name));
}
let caught = false;
try { env[name] = Symbol('rejected'); } catch (error) { caught = error instanceof TypeError; }
check(caught && env[name] === 'coerced');
Object.defineProperty(env,name,{value:'defined',writable:true,enumerable:true,configurable:true});
check(env[name] === 'defined');
let reads = 0;
try { Object.defineProperty(env,name,{get(){++reads;return 'bad';}});throw new Error('accessor accepted'); }
catch (error) { check(error instanceof TypeError && error.code === 'ERR_INVALID_OBJECT_DEFINE_PROPERTY' && reads === 0); }
env[name.toLowerCase()] = 'lower';
if (process.platform === 'win32') {
  check(env[name] === 'lower' && Object.keys(env).includes(name) && !Object.keys(env).includes(name.toLowerCase()));
  delete env[name.toLowerCase()];check(env[name] === undefined);
} else {
  check(env[name] === 'defined' && env[name.toLowerCase()] === 'lower');
  delete env[name.toLowerCase()];check(env[name] === 'defined');
}
delete env[name];check(env[name] === undefined && !(name in env));
const home = process.platform === 'win32' ? 'USERPROFILE' : 'HOME';
const temp = process.platform === 'win32' ? 'TEMP' : 'TMPDIR';
env[home] = 'qaplet-home-07';check(homedir() === 'qaplet-home-07');
env[temp] = process.platform === 'win32' ? 'D:\\qaplet-temp-07\\' : '/qaplet-temp-07/';
check(tmpdir() === (process.platform === 'win32' ? 'D:\\qaplet-temp-07' : '/qaplet-temp-07'));
delete env[home];check(typeof homedir() === 'string' && homedir().length > 0);
delete env.TMPDIR;delete env.TMP;delete env.TEMP;
check(typeof tmpdir() === 'string' && tmpdir().length > 0);
