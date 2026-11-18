import process from 'node:process';
const original=process.cwd(),target=process.env.QAPLET_07_UNC;
if(process.platform!=='win32' || typeof target!=='string' || !target.startsWith('\\\\'))throw new Error('actual UNC context required');
process.chdir(target);if(process.cwd()!==target)throw new Error('UNC cwd');
process.chdir('child');if(process.cwd()!==target+'\\child')throw new Error('UNC relative cwd');
process.chdir('..');if(process.cwd()!==target)throw new Error('UNC parent cwd');
const parts=target.split('\\'),root='\\\\'+parts[2]+'\\'+parts[3];
process.chdir('\\');if(process.cwd()!==root)throw new Error('UNC root-relative cwd');
process.chdir(original);if(process.cwd()!==original)throw new Error('restore UNC instance cwd');
