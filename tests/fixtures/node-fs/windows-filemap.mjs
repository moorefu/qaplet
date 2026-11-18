import fs from 'node:fs';
if(process.platform==='win32'){
 const M=0x20000000,T=0x40,p='mapped.tmp';
 function same(a,b){if(a!==b)throw new Error('mapped observable result');}
 function error(fn,code){let seen=false;try{fn();}catch(e){if(e.code!==code)throw e;seen=true;}if(!seen)throw new Error('mapped expected error');}
 fs.writeFileSync(p,'abcdef');
 let n=fs.openSync(p,M|2),b=new Uint8Array(2);
 same(fs.readSync(n,b,0,2,null),2);same(String.fromCharCode(...b),'ab');error(()=>fs.writeSync(n,'Z',-2),'EINVAL');
 same(fs.readSync(n,b,0,2,4),2);same(String.fromCharCode(...b),'ef');
 same(fs.readSync(n,b,0,2,null),2);same(String.fromCharCode(...b),'cd');
 same(fs.writeSync(n,'XY',1),2);same(fs.readFileSync(n,'utf8'),'ef');
 fs.closeSync(n);same(fs.readFileSync(p,'utf8'),'aXYdef');
 n=fs.openSync(p,M|1);error(()=>fs.readSync(n,b,0,1,0),'EBADF');same(fs.writeSync(n,'!',0),1);fs.closeSync(n);
 n=fs.openSync(p,M);error(()=>fs.writeSync(n,'!',0),'EBADF');error(()=>fs.writeSync(n,new Uint8Array(0)),'EBADF');fs.closeSync(n);
 n=fs.openSync(p,M|8);error(()=>fs.writeSync(n,'!',0),'EBADF');fs.closeSync(n);
 n=fs.openSync(p,M|2|8);same(fs.writeSync(n,'Q',0),1);same(fs.writeSync(n,'R',1),1);fs.closeSync(n);same(fs.readFileSync(p,'utf8'),'!XYdefQR');
 n=fs.openSync('growth.tmp',M|0x302);same(fs.writeSync(n,'Z',65537),1);same(fs.readSync(n,b,0,2,65536),2);same(b[0],0);same(b[1],90);fs.closeSync(n);same(fs.readFileSync('growth.tmp').length,65538);
 n=fs.openSync('zero.tmp',M|0x302);same(fs.readSync(n,b,0,2,null),0);same(fs.writeSync(n,'a'),1);same(fs.readSync(n,b,0,2,0),1);same(b[0],97);fs.closeSync(n);
 fs.writeFileSync('temporary.tmp','held');
 const first=fs.openSync('temporary.tmp',T|2),second=fs.openSync('temporary.tmp',M|2);
 fs.closeSync(first);same(fs.readFileSync(second,'utf8'),'held');fs.closeSync(second);
 error(()=>fs.readFileSync('temporary.tmp'),'ENOENT');
 fs.writeFileSync('hints.tmp','safe');error(()=>fs.openSync('hints.tmp',0x30|0x301),'EINVAL');same(fs.readFileSync('hints.tmp','utf8'),'safe');
 fs.writeFileSync('mapped-temp.tmp','seed');n=fs.openSync('mapped-temp.tmp',M|T|2);same(fs.writeSync(n,'X',0),1);fs.closeSync(n);error(()=>fs.readFileSync('mapped-temp.tmp'),'ENOENT');
 for(const mapped of [0,M]){
  fs.writeFileSync('multi-temporary.tmp','shared');
  const a=fs.openSync('multi-temporary.tmp',mapped|T|2),b=fs.openSync('multi-temporary.tmp',mapped|T|2);
  same(fs.readFileSync('multi-temporary.tmp','utf8'),'shared');fs.closeSync(a);
  same(fs.readFileSync(b,'utf8'),'shared');fs.closeSync(b);error(()=>fs.readFileSync('multi-temporary.tmp'),'ENOENT');
 }
}
