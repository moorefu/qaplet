import {format} from 'node:util';
import {forbidden} from 'host:util';

const unsafe = () => { forbidden(); throw new Error('Unsafe diagnostic coercion'); };
const target = new Error('Thrown by the application formatter');
Object.defineProperty(target, 'message', {get: unsafe});
const thrown = new Proxy(target, {get: unsafe, getOwnPropertyDescriptor: unsafe, getPrototypeOf: unsafe});
format('%s', {toString() { throw thrown; }});
