import { Readable, Writable, pipeline, finished } from 'node:stream';
import { exhaustDispatches, sample } from 'host:composition';

sample(0);
const source = new Readable({ read() {} });
const destination = new Writable({ write(chunk, encoding, done) { sample(99); done(); } });
finished(destination, () => sample(99));
pipeline(source, destination, () => sample(99));
sample(8);
if (exhaustDispatches) {
  const exhaust = () => setImmediate(exhaust);
  setImmediate(exhaust);
}
setTimeout(() => { source.destroy(new Error('late')); sample(99); }, 1000);
await new Promise(() => {});
