import path from 'node:path';
function throws(fn,code){let caught=false;try{fn();}catch(e){caught=true;if(!(e instanceof TypeError)||e.code!==code)throw e;}if(!caught)throw new Error('Path error missing');}
for(const p of [path.posix,path.win32]){
  for(const method of ['basename','dirname','extname','parse','normalize','isAbsolute'])for(const value of [undefined,null,1,{},new Uint8Array(1),Symbol()])throws(()=>p[method](value),'ERR_INVALID_ARG_TYPE');
  throws(()=>p.basename('a',{}),'ERR_INVALID_ARG_TYPE');throws(()=>p.join('a',false),'ERR_INVALID_ARG_TYPE');
  throws(()=>p.resolve(1),'ERR_INVALID_ARG_TYPE');throws(()=>p.relative('a',null),'ERR_INVALID_ARG_TYPE');
  for(const value of [undefined,null,'a',[],1,()=>{}])throws(()=>p.format(value),'ERR_INVALID_ARG_TYPE');
  const object={};if(p.toNamespacedPath(object)!==object)throw new Error('namespace identity');
  const effects=[];const input={};for(const key of ['dir','base','name','ext','root'])Object.defineProperty(input,key,{get(){effects.push(key);return key==='dir'?'d':key==='name'?'n':key==='ext'?'txt':'';}});
  if(p.format(input)!=='d'+p.sep+'n.txt'||effects.join(',')!=='dir,base,name,ext,root')throw new Error('Path format getter order');
  if(p.format({dir:7,name:8,ext:9})!=='7'+p.sep+'8.9')throw new Error('Path format coercion');
}
