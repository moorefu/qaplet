process.exitCode = 1;
module.exports = Promise.reject(new TypeError('handled export'));
process.nextTick(() => module.exports.catch(() => { process.exitCode = 0; }));
