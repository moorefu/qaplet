import EventEmitter from 'node:events';
const e = new EventEmitter();
function check(v) { if (!v) throw new Error('listener removal/query contract'); }
const log = [];
function duplicate(v) { log.push(v); }
e.on('v', function(v) { e.removeListener('v', duplicate); e.addListener('v', () => log.push('new')); });
e.on('v', duplicate); e.addListener('v', duplicate);
check(e.listenerCount('v') === 3 && e.listenerCount('v', duplicate) === 2);
const copy = e.listeners('v');copy.length = 0;
check(e.rawListeners('v').length === 3);
e.emit('v', 7);
check(log.join(',') === '7,7' && e.listenerCount('v') === 3);
check(e.off('v', duplicate) === e && e.listenerCount('v', duplicate) === 0);
check(e.removeAllListeners('v') === e && e.emit('v') === false);
const symbol = Symbol('event');
e.on('10', duplicate); e.on('2', duplicate); e.on('z', duplicate); e.on(symbol, duplicate);
const names = e.eventNames();
check(names.length === 4 && names[0] === '2' && names[1] === '10' && names[2] === 'z' && names[3] === symbol);
e.removeAllListeners();check(e.eventNames().length === 0);
