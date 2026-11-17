import EventEmitter from 'node:events';
const e = new EventEmitter();
function check(v) { if (!v) throw new Error('once/prepend contract'); }
let calls = 0;
function once(value) { ++calls;check(this === e && value === 8); e.emit('once', 8); }
e.once('once', once);
const wrapper = e.rawListeners('once')[0];
check(wrapper !== once && wrapper.listener === once && e.listeners('once')[0] === once);
e.emit('once', 8);wrapper(8);
check(calls === 1 && e.listenerCount('once') === 0);
const order = [];
e.on('v', () => order.push('tail'));
e.prependListener('v', () => order.push('first'));
e.prependOnceListener('v', () => order.push('once'));
e.emit('v'); e.emit('v');
check(order.join(',') === 'once,first,tail,first,tail');
e.once('gone', once);check(e.off('gone', once).listenerCount('gone') === 0);
