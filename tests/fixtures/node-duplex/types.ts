import stream, {Duplex, PassThrough, Readable, Transform, Writable} from 'node:stream';

const duplex = new Duplex({
  writableObjectMode: true,
  readableHighWaterMark: 3,
  writableHighWaterMark: 2,
  write(chunk: {name: string}, encoding, done) {
    this.push(chunk.name);
    this.allowHalfOpen = false;
    done();
  },
});
duplex.write({name: 'sample'});
const readable: Readable = duplex;
const writable = new Writable({write(chunk, encoding, done) { done(); }});
const sameDestination: typeof writable = readable.pipe(writable, {end: false});
readable.unpipe(sameDestination);
const writableSide: Writable<{name: string}> = duplex;
duplex.end().read();
duplex.setDefaultEncoding('utf8').read();
duplex.setEncoding('utf8').write({name: 'text'});
new Transform<string, Uint8Array, Uint8Array>({
  transform(chunk, encoding, done) { done(null, String(chunk.length)); },
  flush(done) { done(null, 'end'); },
});
const objects = PassThrough<{id: number}>({objectMode: true});
objects.write({id: 9});
const value: {id: number} | null = objects.read();
const bytes = new stream.PassThrough();
bytes.write(new Uint8Array(1));
// @ts-expect-error byte mode requires a byte chunk
bytes.write({id: 1});
// @ts-expect-error the Web Stream bridge remains outside the declared subset
Duplex.toWeb(bytes);
