import process from 'node:process';
const prefix='QAPLET_07_Order_';
function keys(){return Reflect.ownKeys(process.env).filter(key=>typeof key==='string' && key.toUpperCase().startsWith(prefix.toUpperCase())).map(key=>key.slice(prefix.length));}
function check(expected){if(JSON.stringify(keys())!==JSON.stringify(expected))throw new Error('native environment key order');}
for(const key of keys())delete process.env[prefix+key];
process.env[prefix+'z']='z';process.env[prefix+'a']='a';process.env[prefix+'M']='M';
check(process.platform==='win32' ? ['a','M','z'] : ['z','a','M']);
delete process.env[prefix+'a'];check(process.platform==='win32' ? ['M','z'] : ['z','M']);
process.env[prefix+'a']='again';process.env[prefix+'Z']='alias';
check(process.platform==='win32' ? ['a','M','z'] : ['z','M','a','Z']);
process.env={};for(const key of ['z','a','M'])process.env[prefix+key]=key;
check(['z','a','M']);
