async function rejected(specifier,code,kind) {
  let error;
  try { await import(specifier); } catch(value) { error=value; }
  if(!error || error.code!==code || !(error instanceof kind)) throw new Error('ESM exact resolution error '+code);
  if(code==='ERR_MODULE_NOT_FOUND'||code==='ERR_UNSUPPORTED_DIR_IMPORT') {
    if(error.url!==new URL(specifier,import.meta.url).href) throw new Error('resolver url field');
  }
  if(kind===URIError && (error.input!==new URL(specifier,import.meta.url).href || error.module!==import.meta.url)) throw new Error('URI decoding provenance');
}
await rejected('./support-identity','ERR_MODULE_NOT_FOUND',Error);
await rejected('./type-module/','ERR_UNSUPPORTED_DIR_IMPORT',Error);
await rejected('./missing%2Ffile.mjs','ERR_INVALID_MODULE_SPECIFIER',TypeError);
await rejected('./missing%5Cfile.mjs','ERR_INVALID_MODULE_SPECIFIER',TypeError);
await rejected('https://example.invalid/file.mjs','ERR_UNSUPPORTED_ESM_URL_SCHEME',Error);
await rejected('./missing%00file.mjs','ERR_MODULE_NOT_FOUND',Error);
await rejected('./support-identity.mjs%00extra','ERR_INVALID_ARG_VALUE',TypeError);
await rejected('./type-module%00extra','ERR_UNSUPPORTED_DIR_IMPORT',Error);
await rejected('./missing%ZZfile.mjs',undefined,URIError);
const url=new URL('./support-identity.mjs?absolute#file',import.meta.url);
const absolute=await import(url.pathname+url.search+url.hash);
const same=await import(url.href);
if(absolute!==same || absolute.ordinal!==1) throw new Error('exact absolute file');
