const original = require('node:module');
import('node:module').then(({builtinModules,isBuiltin}) => {
  if(original.builtinModules !== builtinModules || original.isBuiltin !== isBuiltin) throw Error('shared provider identity');
  require.cache.module = {exports:{isBuiltin:()=>false}, loaded:true};
  if(require('module') === original || require('node:module') !== original || !isBuiltin('node:module')) throw Error('cache isolation');
  return import('node:module').then(bound => {
    if(bound.isBuiltin !== isBuiltin || bound.builtinModules !== builtinModules) throw Error('ESM binding changed');
  });
});
