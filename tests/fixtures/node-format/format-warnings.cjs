const process=require('node:process');
process.exitCode=1;
const printer=process.listeners('warning')[0];
if(typeof printer!=='function')throw Error('warning printer');
process.removeListener('warning',printer);
let phase=null,common=0,coded=0,resolveWarnings,escaped;
const marker={warningListener:true};
const warnings=new Promise(resolve=>{resolveWarnings=resolve;});
process.on('warning',warning=>{
  if(!(warning instanceof Error)||warning.name!=='Warning')throw Error('format warning brand');
  for(const key of ['name','message',...(warning.code===undefined?[]:['code'])]){
    const d=Object.getOwnPropertyDescriptor(warning,key);
    if(!d||typeof d.value!=='string'||!d.writable||!d.configurable||d.enumerable!==(key!=='message'))throw Error('warning data descriptors');
  }
  if(warning.code===undefined){
    if(phase===null)throw Error('CommonJS warning must be synchronous');
    ++common;
    if(phase==='reenter'){
      const key=Object.keys(require.cache).find(name=>name.replaceAll('\\','/').endsWith('/warning-common/bad.js'));
      const item=require.cache[key];
      if(!item||item.loaded!==false||require('./warning-common/bad.js')!==item.exports)throw Error('warning provisional CommonJS cache');
      escaped=item;
    }
    if(phase==='throw')throw marker;
  }else{
    if(phase!==null||warning.code!=='MODULE_TYPELESS_PACKAGE_JSON'||++coded>2)throw Error('typeless warning scope');
    if(coded===2)resolveWarnings();
  }
});
for(const [name,label,count] of [['./warning-common/bad.js','reenter',1],['./warning-common/bad.js','repeat',2],['./warning-common/bad.cjs','repeat',3],['./warning-common/throw.js','throw',4]]){
  phase=label;let error;try{require(name)}catch(value){error=value}phase=null;
  if(common!==count||(label==='throw'?error!==marker:!(error instanceof SyntaxError)))throw Error('CommonJS syntax warning result');
}
if(!escaped||escaped.loaded!==false||Object.values(require.cache).includes(escaped))throw Error('failed warning cache removal');
(async()=>{
  if((await import('./warning-outside.js')).value!==1)throw Error('absent package');
  if(require('./warning-plain/cached.cjs')!==42||(await import('./warning-plain/a.js')).value!==2)throw Error('typeless package');
  const key=Object.keys(require.cache).find(name=>name.replaceAll('\\','/').endsWith('/warning-plain/cached.cjs'));
  delete require.cache[key];
  if(require('./warning-plain/cached.cjs')!==42||(await import('./warning-plain/b.js')).value!==3)throw Error('fixed warning state');
  if((await import('./warning-quiet/node_modules/quiet/a.js')).value!==4)throw Error('node_modules typeless');
  if((await import('./warning-second/a.js')).value!==5)throw Error('second package');
  await warnings;
  if(common!==4||coded!==2)throw Error('format warning counts');
  process.exitCode=0;
})();
