(function(process, fallback, bounded) {
  'use strict';
  const apply=Reflect.apply, slice=String.prototype.slice;
  class SystemError extends Error {}
  function tmpdir() {
    let path=process.env.TEMP || process.env.TMP;
    if(!path) {
      const root=process.env.SystemRoot || process.env.windir;
      path=root ? root+'\\temp' : fallback();
    }
    if(path.length>1 && path[path.length-1]==='\\' && path[path.length-2]!==':')
      path=apply(slice,path,[0,-1]);
    return bounded(path);
  }
  return [tmpdir,SystemError.prototype];
})
