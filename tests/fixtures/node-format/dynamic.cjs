const process = require('node:process');
process.exitCode = 1;
import('./support-identity.mjs?from-cjs#dynamic').then(module=>{
  if(module.ordinal!==1 || module.meta.main!==false)throw new Error('CJS dynamic import metadata');
  process.exitCode = 0;
});
