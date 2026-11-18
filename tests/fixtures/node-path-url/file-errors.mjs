import path from 'node:path';import {URL,fileURLToPath,pathToFileURL} from 'node:url';import {Buffer} from 'node:buffer';
const eq=(a,b)=>{if(JSON.stringify(a)!==JSON.stringify(b))throw new Error('File URL errors: '+JSON.stringify([a,b]));};
function fails(fn,name,code){let caught;try{fn();}catch(e){caught=e;}if(!caught)throw new Error('Missing file URL error');eq([caught.name,caught.code??null],[name,code]);}
for(const input of [null,undefined,1,{},Symbol(),Buffer.from('/a')])fails(()=>fileURLToPath(input),'TypeError','ERR_INVALID_ARG_TYPE');
fails(()=>fileURLToPath('https://a/'),'TypeError','ERR_INVALID_URL_SCHEME');
fails(()=>fileURLToPath('file://server/share',{windows:false}),'TypeError','ERR_INVALID_FILE_URL_HOST');
for(const input of ['file:///a%','file:///a%GG','file:///a%FF','file:///a%ED%A0%80','file:///a%C0%80'])fails(()=>fileURLToPath(input,{windows:false}),'URIError',null);
for(const suffix of ['a%2fb','a%2Fb','a%5cb','a%5Cb'])fails(()=>fileURLToPath('file:///C:/'+suffix,{windows:true}),'TypeError','ERR_INVALID_FILE_URL_PATH');
fails(()=>fileURLToPath('file:///relative',{windows:true}),'TypeError','ERR_INVALID_FILE_URL_PATH');
fails(()=>pathToFileURL(1,{windows:false}),'TypeError','ERR_INVALID_ARG_TYPE');fails(()=>pathToFileURL(null,{windows:true}),'TypeError','ERR_INVALID_ARG_TYPE');
for(const input of ['\\\\server','\\\\\\share\\x'])fails(()=>pathToFileURL(input,{windows:true}),'TypeError','ERR_INVALID_ARG_VALUE');
const effects=[],like={};
for(const key of ['href','protocol','auth','path','hostname','pathname'])Object.defineProperty(like,key,{get(){effects.push(key);return key==='href'?'file:///a':key==='protocol'?'file:':key==='hostname'?'':key==='pathname'?'/a':undefined;}});
eq(fileURLToPath(like,{get windows(){effects.push('windows');return false;}}),'/a');eq(effects,['windows','href','protocol','auth','path','protocol','hostname','pathname']);
const remote={href:'file://remote/a',protocol:'file:',hostname:'remote',get pathname(){throw new Error('Host rejection must precede pathname getter');}};
fails(()=>fileURLToPath(remote,{windows:false}),'TypeError','ERR_INVALID_FILE_URL_HOST');
const sentinel=new RangeError('user getter');let caught;try{pathToFileURL('a',{get windows(){throw sentinel;}});}catch(e){caught=e;}if(caught!==sentinel)throw new Error('User option failure identity');
const initial=process.cwd();const converted=pathToFileURL('child',{get windows(){process.chdir('..');return null;}});eq(fileURLToPath(converted),process.cwd()+path.sep+'child');process.chdir(initial);
