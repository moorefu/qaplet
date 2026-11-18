import {URL,fileURLToPath,pathToFileURL} from 'node:url';
const eq=(a,b)=>{if(a!==b)throw new Error('File URL conversion: '+JSON.stringify([a,b]));};
eq(fileURLToPath('file:///tmp/a%20b',{windows:false}),'/tmp/a b');
eq(fileURLToPath(new URL('file:///C:/a%20b'),{windows:true}),'C:\\a b');
eq(fileURLToPath('file://server/share/a%20b',{windows:true}),'\\\\server\\share\\a b');
eq(fileURLToPath('file:///tmp/a%5Cb',{windows:false}),'/tmp/a\\b');
eq(fileURLToPath('file:///tmp/a%00b',{windows:false}),'/tmp/a\0b');
eq(pathToFileURL('/tmp/a#b?c%😀',{windows:false}).href,'file:///tmp/a%23b%3Fc%25%F0%9F%98%80');
eq(pathToFileURL('C:\\a b\\x#y',{windows:true}).href,'file:///C:/a%20b/x%23y');
eq(pathToFileURL('\\\\server\\share\\a b',{windows:true}).href,'file://server/share/a%20b');
eq(pathToFileURL('C:\\a\\',{windows:true}).href,'file:///C:/a/');
eq(pathToFileURL('/a/\t\n\r',{windows:false}).href,'file:///a/%09%0A%0D');
eq(fileURLToPath('file://[2001:0db8::1]/share/x',{windows:true}),'\\\\[2001:db8::1]\\share\\x');
eq(fileURLToPath('file://bücher.example/share/x',{windows:true}),'\\\\bücher.example\\share\\x');
eq(fileURLToPath('file://xn--/share/x',{windows:true}),'\\\\xn--\\share\\x');
eq(fileURLToPath('file://xn--8i7caa.famitei.net/share/x',{windows:true}),'\\\\xn--8i7caa.famitei.net\\share\\x');
// Fixed Node preserves a cross-style root using the actual host separator.
eq(pathToFileURL('C:\\',{windows:true}).href,process.platform==='win32'?'file:///C:/':'file:///C://');
eq(pathToFileURL('/',{windows:false}).href,process.platform==='win32'?'file:////':'file:///');
