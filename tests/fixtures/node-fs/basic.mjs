import fs, {openSync, readSync, writeSync, closeSync, readFileSync, writeFileSync, appendFileSync} from 'node:fs';
function eq(a,b){if(a!==b)throw new Error('expected '+b+' got '+a);}
const name='qaplet-fs-26-basic.tmp';
eq(fs.openSync,openSync);
writeFileSync(name,'abcdef');
const fd=openSync(name,'r+');
const b=Buffer.alloc(3);
eq(readSync(fd,b,0,2,null),2);eq(b.toString('utf8',0,2),'ab');
eq(writeSync(fd,'XY',0,'utf8'),2);
eq(readSync(fd,b,0,2,null),2);eq(b.toString('utf8',0,2),'cd');
writeFileSync(fd,'Z');appendFileSync(fd,'!');
eq(readFileSync(fd,'utf8'),'');
closeSync(fd);eq(readFileSync(name,'utf8'),'XYcdZ!');
