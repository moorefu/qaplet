(function(process, setCode, terminate) {
  'use strict';
  const integer=Number.isInteger, number=Number, isNaN=Number.isNaN;
  const define=Object.defineProperty;
  let code, exiting=false;
  function assign(value) {
    if(value===null || value===undefined) value=undefined;
    else {
      if(typeof value==='string' && value.length && !isNaN(number(value))) value=number(value);
      if(typeof value!=='number') {
        const error=new TypeError('The code must be a number or an integer string');
        error.code='ERR_INVALID_ARG_TYPE';throw error;
      }
      if(!integer(value)) {
        const error=new RangeError('The code must be an integer');
        error.code='ERR_OUT_OF_RANGE';throw error;
      }
      value=value>>0;
    }
    setCode(value);code=value;
  }
  define(process,'exitCode',{get(){return code},set:assign,enumerable:true,configurable:true});
  process.exit=function exit(value) {
    if(value!==undefined && value!==null) assign(value);
    if(!exiting) {
      exiting=true;
      try {process.emit('exit',code===undefined?0:code)}
      catch(error) {setCode(code,true);throw error}
    }
    return terminate(code===undefined?0:code);
  };
})
