import Events, {EventEmitter} from 'node:events';
import Bare from 'events';
if (Events !== Bare || Events !== EventEmitter || Events.EventEmitter !== Events) throw new Error('events identity');
const emitter = new EventEmitter();
const output = [];
emitter.on('value', function(value) { if (this !== emitter) throw new Error('receiver'); output.push(value); });
emitter.on('value', function(value) { output.push(value + 1); });
if (emitter.emit('value', 7) !== true || emitter.emit('absent') !== false || output.join(',') !== '7,8') throw new Error('synchronous order');
