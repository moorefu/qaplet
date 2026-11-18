import path from 'node:path';import {URL,URLSearchParams,fileURLToPath,pathToFileURL} from 'node:url';
const query='x'.repeat(40000);if(new URL('https://a/?q='+query).searchParams.get('q')!==query||new URLSearchParams('q='+query).get('q')!==query||fileURLToPath('file:///a?q='+query,{windows:false})!=='/a')throw new Error('Independent URL/query and file path budgets');
const exact='/'+ 'a'.repeat(32767);if(path.posix.normalize(exact)!==exact||fileURLToPath(pathToFileURL(exact,{windows:false}),{windows:false})!==exact)throw new Error('Exact UTF8 path budget');
if(process.release.name==='qaplet'){
  for(const fn of [()=>path.posix.normalize(exact+'x'),()=>path.win32.join('a'.repeat(17000),'b'.repeat(17000)),()=>fileURLToPath('file://'+exact+'x',{windows:false}),()=>pathToFileURL(exact+'x',{windows:false})]){
    let caught=false;try{fn();}catch(e){if(!(e instanceof RangeError)||e.code!=='ERR_QAPLET_LIMIT')throw e;caught=true;}if(!caught)throw new Error('Missing finite path precheck');
  }
  for(const fn of [()=>path.posix.normalize('\ud800'),()=>pathToFileURL('/a\udc00',{windows:false})]){
    let caught=false;try{fn();}catch(e){if(!(e instanceof TypeError)||e.code!=='ERR_INVALID_ARG_VALUE')throw e;caught=true;}if(!caught)throw new Error('Strict UTF8 path policy');
  }
}
if(path.posix.normalize('/a/../b')!=='/b')throw new Error('Recoverable path refusal');
