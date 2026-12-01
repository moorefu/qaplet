process.exitCode = 1;
const seen = [];
const esm = typeof require === 'undefined';
function check(expected) { if (seen.join(',') !== expected) throw new Error('checkpoint causal order: ' + seen.join(',')); process.exitCode = 0; }
seen.push('sync');
process.nextTick((a,b) => { if(a !== 7 || b !== 'arg') throw new Error('tick arguments'); seen.push('tick'); process.nextTick(() => seen.push('tick2')); Promise.resolve().then(() => seen.push('tick-job')); },7,'arg');
Promise.resolve().then(() => { seen.push('promise'); process.nextTick(() => seen.push('job-tick')); Promise.resolve().then(() => seen.push('job-job')); });
queueMicrotask(() => seen.push('microtask'));
process.nextTick(() => { Promise.resolve().then(() => { process.nextTick(() => check(esm ? 'sync,promise,microtask,job-job,tick,job-tick,tick2,tick-job' : 'sync,tick,tick2,promise,microtask,tick-job,job-job,job-tick')); }); });
