(function(process, setCode, terminate) {
  'use strict';
  const integer=Number.isSafeInteger, number=Number, isNaN=Number.isNaN;
  const Type=TypeError, Range=RangeError;
  const define=Object.defineProperty;
  define(globalThis, 'global', {value:globalThis, writable:true, enumerable:true, configurable:true});
  const apply=Reflect.apply, slice=String.prototype.slice;
  class UnhandledPromiseRejection extends Error {
    constructor(reason) {
      super(typeof reason==='string' ? apply(slice,reason,[0,1024]) : 'Unhandled promise rejection');
      define(this,'name',{value:'UnhandledPromiseRejection',configurable:true,writable:true});
      define(this,'code',{value:'ERR_UNHANDLED_REJECTION',enumerable:true,configurable:true,writable:true});
    }
  }
  class PromiseRejectionHandledWarning extends Error {
    constructor(id) {
      super('Promise rejection was handled asynchronously (rejection id: '+id+')');
      define(this,'name',{value:'PromiseRejectionHandledWarning',configurable:true,writable:true});
      define(this,'id',{value:id,enumerable:true,configurable:true,writable:true});
    }
  }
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
  return {
    __proto__: null,
    signal(name, number) {
      process.emit(name,name,number);
    },
    unhandledRejection(reason, promise) {
      return process.emit('unhandledRejection',reason,promise);
    },
    rejectionHandled(promise, id) {
      if(!process.emit('rejectionHandled',promise)) return new PromiseRejectionHandledWarning(id);
    },
    wrapRejection(reason) {
      return new UnhandledPromiseRejection(reason);
    },
    uncaughtException(error, fromPromise) {
      const origin=fromPromise ? 'unhandledRejection' : 'uncaughtException';
      process.emit('uncaughtExceptionMonitor',error,origin);
      if(process.emit('uncaughtException',error,origin)) return;
      if(!exiting) {
        exiting=true;
        try {
          assign(1);
          process.emit('exit',1);
        } catch {}
      }
      return code===undefined ? 1 : code;
    },
    beforeExit() {
      process.emit('beforeExit', code===undefined ? 0 : code);
    },
    finalExit(unsettled) {
      if(unsettled && !code) assign(13);
      const defaultCode=code===undefined ? 0 : code;
      emitExit(defaultCode, true);
      return code===undefined ? defaultCode : code;
    },
  };
})
