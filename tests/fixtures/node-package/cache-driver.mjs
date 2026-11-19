import {createRequire} from 'node:module';
const {act}=await import(process.env.QAPLET_PACKAGE_HOST||'host:package');
const r=createRequire(import.meta.url);
function check(v,label){if(!v)throw Error(label)}
function rejected(fn,code){let e;try{fn()}catch(error){e=error}check(e instanceof Error&&e.code===code,'failure '+code);return e}
check(r('fixed')===10,'first metadata');const fixedESM=await import('fixed-esm');check(fixedESM.value===10&&fixedESM.ordinal===1,'first ESM metadata');check(r('absent')===20,'first absent metadata');
rejected(()=>r('syntax'),'ERR_INVALID_PACKAGE_CONFIG');rejected(()=>r('semantic'),'ERR_INVALID_PACKAGE_TARGET');rejected(()=>r('mixed'),'ERR_INVALID_PACKAGE_CONFIG');rejected(()=>r('late'),'MODULE_NOT_FOUND');
let failed;try{await import('job')}catch(e){failed=e}check(failed===globalThis.jobMarker&&globalThis.jobEffects===1,'first evaluation failure');
const key=r.resolve('fixed');act('change');delete r.cache[key];
check(r('fixed/fresh')===11&&r.resolve('fixed')===key,'delete retains package metadata');check((await import('fixed-esm/fresh'))===fixedESM&&fixedESM.ordinal===1,'ESM metadata and namespace fixed');check(r('absent/new')===21,'absence fixed');check(r('syntax')===30,'syntax failure repair');rejected(()=>r('semantic'),'ERR_INVALID_PACKAGE_TARGET');rejected(()=>r('mixed'),'ERR_INVALID_PACKAGE_CONFIG');check(r('late')===40,'ordinary missing file retry');
let again;try{await import('job')}catch(e){again=e}check(again===failed&&globalThis.jobEffects===1,'failed job retained');check((await import('./node_modules/job/a.mjs?repair')).value===50,'new URL identity');act('observe');
