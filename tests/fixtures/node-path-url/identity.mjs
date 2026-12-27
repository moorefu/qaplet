import path,* as paths from 'node:path';import barePath from 'path';import posix from 'node:path/posix';import barePosix from 'path/posix';import win32 from 'node:path/win32';import bareWin32 from 'path/win32';
import url,* as urls from 'node:url';import bareURL from 'url';
const eq=(a,b)=>{if(a!==b)throw new Error('Path/URL identity and shape');};
eq(path,barePath);eq(posix,path.posix);eq(posix,barePosix);eq(win32,path.win32);eq(win32,bareWin32);
eq(posix.posix,posix);eq(posix.win32,win32);eq(win32.posix,posix);eq(win32.win32,win32);
eq(url,bareURL);eq(url.URL,URL);eq(url.URLSearchParams,URLSearchParams);
for(const name of ['basename','dirname','extname','format','parse','isAbsolute','join','normalize','relative','resolve','toNamespacedPath','sep','delimiter','posix','win32'])eq(paths[name],path[name]);
for(const name of ['URL','URLSearchParams','fileURLToPath','pathToFileURL','parse','format'])eq(urls[name],url[name]);
for(const [name,length] of [['basename',2],['dirname',1],['extname',1],['format',1],['parse',1],['isAbsolute',1],['join',0],['normalize',1],['relative',2],['resolve',0],['toNamespacedPath',1]]){eq(path[name].length,length);eq(path[name].name,name==='format'?'bound _format':name);}
eq(URL.length,1);eq(URLSearchParams.length,0);eq(url.fileURLToPath.length,1);eq(url.pathToFileURL.length,2);
eq(URLSearchParams.prototype[Symbol.iterator],URLSearchParams.prototype.entries);
eq(Object.getOwnPropertyDescriptor(URLSearchParams.prototype,'size').enumerable,true);
for(const name of ['href','origin','protocol','username','password','host','hostname','port','pathname','search','hash','searchParams']){const d=Object.getOwnPropertyDescriptor(URL.prototype,name);eq(d.get.name,'get '+name);eq(d.get.length,0);if(d.set){eq(d.set.name,'set '+name);eq(d.set.length,1);}}
eq(Object.prototype.toString.call(new URL('https://a/')),'[object URL]');eq(Object.prototype.toString.call(new URLSearchParams()),'[object URLSearchParams]');
if(process.release.name==='qaplet')for(const [object,key] of [[url,'resolve'],[URL,'createObjectURL'],[URL,'revokeObjectURL'],[URL,'parse'],[URL,'canParse'],[path,'matchesGlob'],[path,'_makeLong']])eq(object[key],undefined);
eq(typeof urls.format,'function');
eq(typeof urls.parse,'function');
