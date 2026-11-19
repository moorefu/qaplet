const fs=require('node:fs');if(typeof fs.fstatSync==='function')for(const fd of [0,1,2])if(!fs.fstatSync(fd).isFile())throw Error('regular stdio');
const check=require('./assert.cjs');
function rejected(name,code,type=Error){let e;try{require(name)}catch(error){e=error}check(e instanceof type&&e.code===code,'error '+name);for(const k of ['errno','syscall','dest'])check(e[k]===undefined,'absent '+k);if(name==='cjs-array-missing')check(e.path.replaceAll('\\','/')===__dirname.replaceAll('\\','/')+'/node_modules/cjs-array-missing'&&e.requireStack===undefined,'exports missing path');else check(e.path===undefined,'absent path')}
rejected("cjs-array-missing","MODULE_NOT_FOUND");
rejected("cjs-array-empty","ERR_PACKAGE_PATH_NOT_EXPORTED");
rejected("cjs-numeric","ERR_INVALID_PACKAGE_CONFIG");
rejected("cjs-mixed","ERR_INVALID_PACKAGE_CONFIG");
rejected("cjs-escape","ERR_INVALID_PACKAGE_TARGET");
rejected("cjs-bare","ERR_INVALID_PACKAGE_TARGET");
rejected("cjs-absolute","ERR_INVALID_PACKAGE_TARGET");
rejected("cjs-modules","ERR_INVALID_PACKAGE_TARGET");
rejected("cjs-dot","ERR_INVALID_PACKAGE_TARGET");
rejected("cjs-encoded-dot","ERR_INVALID_PACKAGE_TARGET");
rejected("cjs-encoded-separator","ERR_INVALID_MODULE_SPECIFIER",TypeError);
rejected("cjs-null","ERR_PACKAGE_PATH_NOT_EXPORTED");
rejected("cjs-patterns/private/a","ERR_PACKAGE_PATH_NOT_EXPORTED");
rejected('#blocked','ERR_PACKAGE_IMPORT_NOT_DEFINED',TypeError);rejected('#missing','ERR_PACKAGE_IMPORT_NOT_DEFINED',TypeError);rejected('#','ERR_INVALID_MODULE_SPECIFIER',TypeError);rejected('fixture-self/private','ERR_PACKAGE_PATH_NOT_EXPORTED');
rejected("cjs-condition-null","ERR_PACKAGE_PATH_NOT_EXPORTED");
rejected("cjs-invalid-unmatched","ERR_INVALID_PACKAGE_TARGET");
rejected("cjs-invalid-null","ERR_PACKAGE_PATH_NOT_EXPORTED");
if(require('cjs-deep')!=='deep')throw Error('nested target');
const path=require('node:path');
for(const [name,code,type,expectedPath]of [
 ['#missing-file','MODULE_NOT_FOUND',Error,path.toNamespacedPath(path.join(__dirname,'package.json'))],
 ['#external-missing','MODULE_NOT_FOUND',Error,undefined],['#hash','MODULE_NOT_FOUND',Error,undefined],
 ['#external-exact','MODULE_NOT_FOUND',Error,path.toNamespacedPath(path.join(__dirname,'package.json'))],
 ['#builtin','ERR_INVALID_URL_SCHEME',TypeError,undefined],['#scheme','ERR_INVALID_PACKAGE_TARGET',Error,undefined],['#dot','ERR_INVALID_MODULE_SPECIFIER',TypeError,undefined],
 ['fixture-self/missing','MODULE_NOT_FOUND',Error,path.toNamespacedPath(__dirname)],
 ['cjs-exact','MODULE_NOT_FOUND',Error,path.join(__dirname,'node_modules/cjs-exact')],
 ['cjs-directory','MODULE_NOT_FOUND',Error,path.join(__dirname,'node_modules/cjs-directory')]]){
 let e;try{require(name)}catch(error){e=error}check(e instanceof type&&e.code===code&&e.path===expectedPath&&e.requireStack===undefined,'target fields '+name);for(const key of ['errno','syscall','dest'])check(e[key]===undefined,'target field '+key)
}
check(globalThis.externalExtensionBody===undefined,'external imports target is exact');
