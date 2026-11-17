import EventEmitter from 'node:events';
const e = new EventEmitter();
function check(v) { if (!v) throw new Error('meta notification contract'); }
const notices = [];
function value() {}
e.on('newListener', (event, listener) => { if (event === 'x') notices.push('new:' + (listener === value) + ':' + e.listenerCount('x')); });
e.on('removeListener', (event, listener) => { if (event === 'x') notices.push('remove:' + (listener === value) + ':' + e.listenerCount('x')); });
e.once('x', value);e.emit('x');e.on('x', value);e.on('x', value);e.removeAllListeners('x');
check(notices.join(',') === 'new:true:0,remove:true:0,new:true:0,new:true:1,remove:true:1,remove:true:0');
e.removeAllListeners();check(e.eventNames().length === 0);
const before = [];
function late() { before.push('late'); }
e.once('newListener', (name) => { if (name === 'event') e.on('event', late); });
e.on('event', () => before.push('original'));e.emit('event');
check(before.join(',') === 'late,original');
