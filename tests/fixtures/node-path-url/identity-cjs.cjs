const path=require('node:path'),url=require('node:url');
const equal=(a,b)=>{if(a!==b)throw new Error('CJS Path/URL identity');};
equal(path,require('path'));equal(path.posix,require('path/posix'));equal(path.posix,require('node:path/posix'));equal(path.win32,require('path/win32'));equal(path.win32,require('node:path/win32'));
equal(url,require('url'));equal(url.URL,URL);equal(url.URLSearchParams,URLSearchParams);
process.exitCode = 1;
Promise.all([import('node:path'), import('node:url')]).then(([paths, urls]) => {
  equal(paths.default, path);
  equal(paths.normalize, path.normalize);
  equal(urls.default, url);
  equal(urls.URL, URL);
  equal(urls.fileURLToPath, url.fileURLToPath);
  process.exitCode = 0;
});
