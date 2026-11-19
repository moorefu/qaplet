module.exports = Promise.reject(new TypeError('handled export'));
process.nextTick(() => module.exports.catch(() => {}));
