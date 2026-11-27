const promises = require('node:timers/promises');

const forbidden = () => { throw new Error('unreferenced timer kept the process alive'); };
setTimeout(forbidden, 60000).unref();
setInterval(forbidden, 60000).unref();
setImmediate(forbidden).unref();
promises.setTimeout(60000, undefined, {ref:false}).then(forbidden);
promises.setImmediate(undefined, {ref:false}).then(forbidden);
