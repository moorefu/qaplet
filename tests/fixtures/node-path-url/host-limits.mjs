import path from 'node:path';
import {URL,URLSearchParams,fileURLToPath,pathToFileURL} from 'node:url';
import {pathBytes,observe} from 'host:path08';
if(pathBytes!==512)throw new Error('Configured path limit');
const exact='/'+ 'a'.repeat(511);
if(path.posix.normalize(exact)!==exact||fileURLToPath(pathToFileURL(exact,{windows:false}),{windows:false})!==exact)throw new Error('Exact path limit');
let refused=0;for(const fn of [()=>path.posix.normalize(exact+'a'),()=>path.posix.join('a'.repeat(300),'b'.repeat(300)),()=>path.posix.format({dir:'a'.repeat(300),base:'b'.repeat(300)}),()=>path.win32.normalize('😀'.repeat(129)),()=>pathToFileURL(exact+'a',{windows:false}),()=>fileURLToPath('file://'+exact+'a',{windows:false})]){
  try{fn();}catch(e){if(!(e instanceof RangeError)||e.code!=='ERR_QAPLET_LIMIT')throw e;refused++;}
}
if(refused!==6||path.posix.join('a','b')!=='a/b')throw new Error('Recoverable path limits');
const query='x'.repeat(40000);if(new URL('https://a/?q='+query).searchParams.get('q')!==query||new URLSearchParams('q='+query).get('q')!==query)throw new Error('Path limit must not cap URL query');
observe();
