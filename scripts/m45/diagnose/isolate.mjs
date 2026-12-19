// SPDX-License-Identifier: MIT
import load from './load.cjs';

for (const [mode, spec] of [['esm','http2'], ['cjs','http2'], ['esm','axios/lib/adapters/http.js']]) {
  try {
    if (mode === 'esm') await import(spec);
    else load(spec);
    console.log(JSON.stringify({mode, spec, loaded:true}));
  } catch (e) {
    console.log(JSON.stringify({mode, spec, loaded:false, error:String(e), code:e.code, stack:e.stack}));
  }
}
