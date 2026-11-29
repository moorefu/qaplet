import stream, { pipeline, finished, Readable, Writable, PassThrough } from 'node:stream';
import { pipeline as promised, finished as waitForFinish } from 'node:stream/promises';
import alias from 'stream/promises';

const source = new Readable({ read() { this.push(null); } });
const transform = new PassThrough();
const destination = Object.assign(new Writable({ write(chunk, encoding, done) { done(); } }), { key: 1 });
const signal = new AbortController().signal;
const returned: typeof destination = pipeline(source, transform, destination, error => {
  const failure: Error | null | undefined = error;
});
const cleanup: () => void = finished(returned, { signal, writable: true }, () => {});
cleanup();
const closed: Promise<void> = waitForFinish(destination, { cleanup: true });
const piped: Promise<void> = promised([source, transform, destination], { signal, end: false });
const separate: Promise<void> = alias.pipeline(source, transform, destination, { end: true });
stream.promises.pipeline(source, destination);
// @ts-expect-error a Readable without a writable side is not a destination
pipeline(source, source, () => {});
// @ts-expect-error iterable sources are outside the Stream subset
promised(['x'], destination);
// @ts-expect-error callback finished returns a cleanup function
const wrong: Promise<void> = finished(destination, () => {});
