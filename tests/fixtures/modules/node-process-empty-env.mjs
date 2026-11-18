import process from 'node:process';
for(const key of Object.keys(process.env))delete process.env[key];
if(Object.keys(process.env).length!==0 || Reflect.ownKeys(process.env).length!==0)throw new Error('empty native env enumeration');
process.env.ONLY='value';delete process.env.ONLY;
if(Object.keys(process.env).length!==0)throw new Error('empty native env reuse');
