const path=require('node:path'),url=require('node:url');
const equal=(a,b)=>{if(a!==b)throw new Error('CJS Path/URL identity');};
equal(path,require('path'));equal(path.posix,require('path/posix'));equal(path.posix,require('node:path/posix'));equal(path.win32,require('path/win32'));equal(path.win32,require('node:path/win32'));
equal(url,require('url'));equal(url.URL,URL);equal(url.URLSearchParams,URLSearchParams);
import('node:path').then(namespace=>{equal(namespace.default,path);equal(namespace.normalize,path.normalize);});
import('node:url').then(namespace=>{equal(namespace.default,url);equal(namespace.URL,URL);equal(namespace.fileURLToPath,url.fileURLToPath);});
