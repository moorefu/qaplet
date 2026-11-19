await(async()=>{await 0;(async()=>process.exit(48))();throw Error('outer')})();throw Error('root tail');
