(async function*(){await 0;(async()=>process.exit(50))();throw Error('generator tail')})().next();
