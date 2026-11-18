import EventEmitter, * as events from 'node:events';
function check(value) { if (!value) throw new Error('actual events shape'); }
for (const name of ['captureRejections','EventEmitterAsyncResource','on']) check(events[name] === undefined);
check(EventEmitter.captureRejections === undefined);
for (const name of ['on','addListener','once','off','removeListener','removeAllListeners','emit','prependListener','prependOnceListener','listeners','rawListeners','listenerCount','eventNames','setMaxListeners','getMaxListeners']) check(typeof EventEmitter.prototype[name] === 'function');
try { new EventEmitter({captureRejections:true});throw new Error('unsupported capture accepted'); }
catch (error) { check(error instanceof Error && error.code === 'ERR_QAPLET_UNSUPPORTED'); }
try { events.on();throw new Error('missing method succeeded'); }
catch (error) { check(error instanceof TypeError && error.code === undefined); }
