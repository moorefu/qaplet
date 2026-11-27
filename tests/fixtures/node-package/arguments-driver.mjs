import {createRequire} from 'node:module';import {act} from 'host:package';
const r=createRequire(import.meta.url);
function rejected(fn,code,type){let e;try{fn()}catch(error){e=error}if(!(e instanceof type)||e.code!==code)throw Error('argument '+code)}
for(const fn of [()=>r(),()=>r.resolve(),()=>r.resolve.paths(),()=>r.resolve('one',{paths:[1]})])rejected(fn,'ERR_INVALID_ARG_TYPE',TypeError);
for(const fn of [()=>createRequire(),()=>createRequire(1),()=>createRequire('relative'),()=>r(''),()=>r.resolve('')])rejected(fn,'ERR_INVALID_ARG_VALUE',TypeError);
for(const fn of [()=>createRequire('/'+'x'.repeat(32768)),()=>createRequire(new URL('./'+'x'.repeat(32768),import.meta.url).href),()=>createRequire(new URL('./'+'é'.repeat(16384),import.meta.url).href),()=>r('x'.repeat(32769)),()=>r.resolve('x'.repeat(32769)),()=>r.resolve.paths('x'.repeat(32769))])rejected(fn,'ERR_QAPLET_LIMIT',RangeError);
for(const fn of [()=>r.resolve('one',{conditions:new Set(['require'])}),()=>r('node:crypto'),()=>r.resolve('node:crypto'),()=>r('./one.node')])rejected(fn,'ERR_QAPLET_UNSUPPORTED',TypeError);
const converted=new URL(import.meta.url);converted.toString=()=>new URL('./'+'x'.repeat(32768),import.meta.url).href;rejected(()=>createRequire(converted),'ERR_QAPLET_LIMIT',RangeError);
if(typeof createRequire(import.meta.url)!=='function')throw Error('valid createRequire after known quota');
if(r('one')!==42||globalThis.deferredBody!==undefined||!r.resolve('./one.node').endsWith('one.node'))throw Error('argument recovery and deferred resolution');act('observe');
