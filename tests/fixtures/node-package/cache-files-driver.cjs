Promise.resolve().then(()=>{
const fs=require('node:fs'),path=require('node:path');
const first=require('cached'),legacy=require('./priority'),cachedName=require.resolve('cached'),legacyName=require.resolve('./priority');
function check(value,label){if(!value)throw Error(label)}
function wait(name){for(let i=0;i<100000;i++){try{if(fs.readFileSync(__dirname+'/'+name,'utf8')==='done')return}catch(e){if(e.code!=='ENOENT')throw e}}throw Error('external mutation did not complete')}
fs.writeFileSync(__dirname+'/ready','ready');wait('done');
check(require('cached')===first,'loaded exports survive removed file');check(require('./priority')===legacy,'loaded extension selection fixed');
delete require.cache[legacyName];const reloaded=require('./priority');check(reloaded!==legacy&&reloaded.value===61&&reloaded.ordinal===2,'legacy positive resolution survives higher priority file');
delete require.cache[cachedName];let missing;try{require('cached')}catch(e){missing=e}check(missing?.code==='MODULE_NOT_FOUND'&&missing.path===path.join(__dirname,'node_modules/cached')&&missing.requireStack===undefined,'exports target refinalizes after deletion');
fs.writeFileSync(__dirname+'/ready2','ready');wait('done2');check(require('./priority')===reloaded,'loaded legacy survives removed file');check(require.resolve('./priority')===legacyName,'legacy positive path resolution retained');
delete require.cache[legacyName];let opened;try{require('./priority')}catch(e){opened=e}check(opened instanceof Error&&opened.code==='ENOENT'&&opened.errno===(process.platform==='win32'?-4058:-2)&&opened.syscall==='open'&&opened.path===legacyName&&opened.dest===undefined,'legacy cached canonical path open error');

});
