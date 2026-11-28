/* SPDX-License-Identifier: MIT */
import stream, {Readable} from 'node:stream';

const raw = new stream.Readable({read(size) {
  this.push(new Uint8Array(size));
  this.push(null);
}});
const bytes: Uint8Array | null = raw.read();
const hex: string | undefined = raw.read()?.toString('hex');
const text: string | null = raw.setEncoding('utf8').read();
// @ts-expect-error Byte streams only accept strings, ArrayBuffer views and the EOF sentinel.
raw.push({value: 0});

const objects = new Readable<{value: number}>({objectMode: true});
objects.push({value: 1});
// @ts-expect-error The selected object payload type still applies.
objects.push({value: 'one'});
const items = objects.iterator({destroyOnReturn: false});
const identity: typeof objects = items.stream;
const called = Readable<{value: number}>({objectMode: true});
const calledItem: {value: number} | null = called.read();

async function consume() {
  const stream = Readable({encoding: 'utf8', signal: new AbortController().signal});
  for await (const value of stream) {
    const text: string = value;
    void text;
  }
}

void [bytes, hex, text, identity, calledItem, consume];
