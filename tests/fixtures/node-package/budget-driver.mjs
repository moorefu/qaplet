import {createRequire} from 'node:module';import {act} from 'host:package';
const r=createRequire(import.meta.url),mode=act('mode');let error,selected;if(mode==='esm-held'){selected=r.resolve('esm');if((await import('esm')).value!==42)throw Error('ESM body')}
if(mode==='count'||mode==='resolver-count')r('one');
try{if(mode==='resolver-count'||mode==='esm-held')r.resolve('two');else r(mode==='count'?'two':'large')}catch(e){error=e}
if(!(error instanceof RangeError)||error.code!=='ERR_QAPLET_LIMIT'||globalThis.largeBody!==undefined)throw Error('bounded package precheck '+mode);
if(mode==='json'||mode==='native'){act('small');if(r('large')!==42)throw Error('configuration retry')}
else if(mode==='esm-held'){if(r.resolve('esm')!==selected||(await import('esm')).ordinal!==1)throw Error('ESM identity protected')}
else if(mode==='resolver-count'){if(r('one')!==42)throw Error('resolver recovery')}
else if((await import('./plain.mjs')).value!==42)throw Error('budget recovery');
act('observe');
