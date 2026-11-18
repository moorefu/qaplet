import path from 'node:path';
const eq=(a,b)=>{if(JSON.stringify(a)!==JSON.stringify(b))throw new Error('Path lexical: '+JSON.stringify([a,b]));};
for(const p of [path.posix,path.win32]){
  eq(p.basename('/a/b.txt','.txt'),'b');eq(p.basename('.env'),'.env');
  eq(p.extname('a.tar.gz'),'.gz');eq(p.extname('..'),'');eq(p.extname('a.'),'.');
  eq(p.normalize(''),'.');eq(p.join(),' .'.trim());
  eq(p.format({dir:'a',name:'b',ext:'txt'}),'a'+p.sep+'b.txt');
  eq(p.format({root:'/',dir:'a',base:'b'}),'a'+p.sep+'b');
  eq(p.isAbsolute('/a'),true);eq(p.isAbsolute('a'),false);
  eq(p.basename('a\0b'),'a\0b');
}
eq(path.posix.dirname('//a/b/'),'//a');
eq(path.posix.parse('/a/b.txt'),{root:'/',dir:'/a',base:'b.txt',ext:'.txt',name:'b'});
eq(path.posix.relative('/a/b','/a/c/d'),'../c/d');eq(path.posix.resolve('/a','b','../c'),'/a/c');
eq(path.posix.toNamespacedPath('/a'),'/a');
eq(path.win32.parse('C:\\a\\b.txt'),{root:'C:\\',dir:'C:\\a',base:'b.txt',ext:'.txt',name:'b'});
eq(path.win32.dirname('\\\\server\\share\\a'),'\\\\server\\share\\');
eq(path.win32.relative('C:\\a\\b','c:\\a\\c'),'..\\c');
eq(path.win32.relative('C:\\a','D:\\b'),'D:\\b');
eq(path.win32.resolve('C:\\a','b','..','c'),'C:\\a\\c');
eq(path.win32.normalize('\\\\server\\share\\a\\..'),'\\\\server\\share\\');
eq(path.win32.toNamespacedPath('C:\\a'),'\\\\?\\C:\\a');
eq(path.win32.toNamespacedPath('\\\\server\\share\\a'),'\\\\?\\UNC\\server\\share\\a');
eq(path.posix.sep,'/');eq(path.posix.delimiter,':');eq(path.win32.sep,'\\');eq(path.win32.delimiter,';');
