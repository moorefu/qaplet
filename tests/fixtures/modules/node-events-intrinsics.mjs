import EventEmitter from 'node:events';
function check(v) { if (!v) throw new Error('EventEmitter own behavior'); }
let reads = 0;
const e = new EventEmitter({get captureRejections() { ++reads;return false; }});
check(reads === 1);
function listener() {}
e.on('event', listener);
e.rawListeners = () => [];
check(e.listeners('event')[0] === listener && e.listenerCount('event') === 1);
e.getMaxListeners = () => { throw new Error('overridden query invoked'); };
e.on('event', listener);
const original = String;
globalThis.String = () => { throw new Error('global coercion invoked'); };
e.on('string', listener);
globalThis.String = original;
check(e.listenerCount('event') === 2);
