(function(process, setCode, terminate) {
  'use strict';
  const integer=Number.isSafeInteger, number=Number, isNaN=Number.isNaN;
  const Type=TypeError, Range=RangeError;
  const define=Object.defineProperty;
  let code, exiting=false;
  function assign(value) {
    if(value===null || value===undefined) value=undefined;
    else {
      if(typeof value==='string' && value.length && !isNaN(number(value))) value=number(value);
      if(typeof value!=='number') {
        const error=new Type('The code must be a number or an integer string');
        error.code='ERR_INVALID_ARG_TYPE';throw error;
      }
      if(!integer(value)) {
        const error=new Range('The code must be an integer');
        error.code='ERR_OUT_OF_RANGE';throw error;
      }
      value=value>>0;
    }
    setCode(value);code=value;
  }
  define(process,'exitCode',{get(){return code},set:assign,enumerable:true,configurable:false});
  function emitExit(defaultCode, natural) {
    if(!exiting) {
      exiting=true;
      try {process.emit('exit',defaultCode)}
      catch(error) {
        // Natural exit keeps an assigned code, including an explicit zero.
        if(!natural || code!==undefined) setCode(code,true);
        throw error;
      }
    }
  }
  process.exit=function exit(value) {
    if(arguments.length) assign(value);
    emitExit(code===undefined?0:code, false);
    return terminate(code===undefined?0:code);
  };
  return function(finished, unsettled) {
    if(!finished) {
      process.emit('beforeExit', code===undefined ? 0 : code);
      return;
    }
    if(unsettled && !code) assign(13);
    const defaultCode=code===undefined ? 0 : code;
    emitExit(defaultCode, true);
    return code===undefined ? defaultCode : code;
  };
})
