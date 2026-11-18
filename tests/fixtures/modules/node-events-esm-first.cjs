'use strict';
import('node:events').then(namespace => {
  const Events = require('node:events');
  if (namespace.default !== Events || namespace.EventEmitter !== Events || Events.EventEmitter !== Events)
    throw new Error('ESM first builtin identity');
  const emitter = new Events();
  let calls = 0;
  emitter.once('event', function() { if (this !== emitter) throw new Error('receiver'); ++calls; });
  emitter.emit('event');emitter.emit('event');
  if (calls !== 1) throw new Error('real constructor behavior');
});
