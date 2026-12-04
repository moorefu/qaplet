import path from 'node:path';import {pathToFileURL,fileURLToPath} from 'node:url';
const eq=(a,b)=>{if(a!==b)throw new Error('Actual Windows current path: '+JSON.stringify([a,b]));};
if(process.platform==='win32'){
  const initial=process.cwd();if(initial[1]!==':')throw new Error('This Windows fixture requires its supplied drive cwd');
  const system=process.env.SystemRoot||'C:\\Windows';process.chdir(system);const onSystem=process.cwd(),drive=onSystem.slice(0,2);
  eq(path.win32.resolve(drive),onSystem);eq(path.win32.resolve(drive+'relative'),onSystem+'\\relative');
  process.chdir(initial);eq(path.resolve(),initial);eq(path.win32.resolve(drive+'relative'),onSystem+'\\relative');
  eq(path.win32.resolve('\\root-relative'),initial.slice(0,2)+'\\root-relative');
  const unc='\\\\localhost\\'+initial[0]+'$'+initial.slice(2);process.chdir(unc);const current=process.cwd();
  eq(path.resolve(),current);eq(path.win32.resolve('child'),current+'\\child');eq(path.win32.resolve('\\root-relative'),'\\\\localhost\\'+initial[0]+'$\\root-relative');
  const converted=pathToFileURL(current,{windows:true});eq(converted.hostname,'');
  let rejected=false;try{fileURLToPath(converted,{windows:true});}catch(e){if(e.code!=='ERR_INVALID_FILE_URL_PATH')throw e;rejected=true;}if(!rejected)throw new Error('Localhost UNC is not an unconditional file-URL round trip');
  process.chdir(initial);
}
