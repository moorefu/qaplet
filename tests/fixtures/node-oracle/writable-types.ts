/* SPDX-License-Identifier: MIT */
/// <reference path="../../../types/node-stream.d.ts" />
import {Readable, Stream, Writable, type WritableOptions} from 'node:stream';
import {EventEmitter} from 'node:events';

const legacy = new Stream();
const destination = Object.assign(new EventEmitter(), {
  writable: true, write: (_chunk: string) => false, end: () => {},
});
const exact: typeof destination = legacy.pipe(destination);
Stream.prototype.pipe(destination, {end: false});
const modern = Object.assign(new EventEmitter(), {write: (_chunk: string) => true, end: () => {}});
const input = new Readable();
input.pipe(modern);
input.unpipe(modern);
// @ts-expect-error Legacy Stream checks writable before forwarding a chunk.
legacy.pipe(modern);
// @ts-expect-error Legacy Stream observes drain, close and error events.
legacy.pipe({writable: true, write: () => true, end: () => {}});
// @ts-expect-error A legacy sink must support end.
legacy.pipe(Object.assign(new EventEmitter(), {writable: true, write: () => true}));

new Writable({objectMode: true}).write({id: 1});
const objects = new Writable<{id: number}>({objectMode: true});
objects.write({id: 1});
// @ts-expect-error A typed object-mode stream requires a numeric id.
objects.write({id: 'one'});
// @ts-expect-error null is rejected even in object mode.
new Writable({objectMode: true}).write(null);

const text = new Writable<string>({write(chunk, _encoding, done) {
  const delivered: string | ArrayBufferView = chunk;
  void delivered;
  done();
}});
text.write('typed text');
// @ts-expect-error An explicit byte input type can narrow write without narrowing the hook.
text.write(new Uint8Array(1));

const bytes = new Writable();
const noDestination: void = bytes.pipe(destination);
// @ts-expect-error A writable-only source reports ERR_STREAM_CANNOT_PIPE.
const notPiped: typeof destination = bytes.pipe(destination);
const readableDestination: typeof destination = input.pipe(destination);
bytes.write('text');
bytes.write(new DataView(new ArrayBuffer(2)));
// @ts-expect-error Default mode accepts only strings and views.
bytes.write({id: 1});
// @ts-expect-error A generic cannot enable object mode by itself.
new Writable<{id: number}>();
// @ts-expect-error An explicit false option must also reject the object generic.
new Writable<{id: number}>({objectMode: false});

const dynamic: WritableOptions = {objectMode: Math.random() > 0.5};
new Writable(dynamic).write(new Uint8Array(1));
// @ts-expect-error An unresolved boolean mode guarantees byte chunks only.
new Writable(dynamic).write({id: 1});
new Writable({
  write(chunk, _encoding, done) {
    const byte: string | ArrayBufferView = chunk;
    void byte;
    done();
  },
});
