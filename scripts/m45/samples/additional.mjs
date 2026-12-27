// SPDX-License-Identifier: MIT
import {Buffer} from 'node:buffer';
import {EventEmitter} from 'node:events';
import {PassThrough} from 'node:stream';
import process from 'node:process';
import load from './load.cjs';

const samples = {
  'fast-string-truncated-width'({default: measure}) {
    const s = '\x1b[31mA中BCD';
    return [4, 10].map(limit => {
      const r = measure(s, {limit, ellipsis:'…'});
      return [r.width, r.index, r.truncated, r.ellipsed];
    });
  },
  'delayed-stream'(DelayedStream) {
    const source = new EventEmitter();
    const stream = DelayedStream.create(source, {pauseStream:false, maxDataSize:3});
    const seen = [];
    stream.on('data', d => seen.push(d.toString()));
    stream.on('error', e => seen.push(e.message));
    source.emit('data', Buffer.from('ab'));
    source.emit('data', Buffer.from('cd'));
    const before = seen.slice();
    stream.release();
    source.emit('data', Buffer.from('ef'));
    return [stream.dataSize, before, seen];
  },
  async 'follow-redirects'(redirects) {
    const http = load('node:http');
    const seen = [];
    const server = http.createServer((req, res) => {
      seen.push([req.method, req.url]);
      if (req.url === '/old') res.writeHead(302, {location:'/new?q=1'});
      res.end('done');
    });
    await new Promise((resolve, reject) => {
      server.once('error', reject);
      server.listen(0, '127.0.0.1', resolve);
    });
    try {
      const response = await new Promise((resolve, reject) => {
        const url = 'http://127.0.0.1:' + server.address().port + '/old';
        redirects.http.get(url, res => {
          let body = '';
          res.on('data', data => { body += data.toString(); });
          res.on('error', reject);
          res.on('end', () => resolve([res.statusCode, body]));
        }).on('error', reject);
      });
      return [response, seen];
    } finally { await new Promise(resolve => server.close(resolve)); }
  },
  'body-parser'(parser) {
    const middleware = parser.json();
    const parse = text => new Promise(resolve => {
      const bytes = load('node:zlib').gzipSync(text);
      const req = new PassThrough();
      req.headers = {'content-type':'application/json', 'content-length':String(bytes.length),
        'content-encoding':'gzip'};
      middleware(req, {}, error => resolve(error ? [error.status, error.type] : req.body.items));
      req.write(bytes.subarray(0, 3));
      req.end(bytes.subarray(3));
    });
    return Promise.all([parse('{"items":[1,"中"]}'), parse('{"items":')]);
  },
  debug(log) {
    log.enable('svc:*,-svc:noise');
    const enabled = ['svc:api', 'svc:noise', 'worker'].map(name => log.enabled(name));
    log.disable();
    return [enabled, log.enabled('svc:api')];
  },
  'ee-first'(first) {
    const a = new EventEmitter(), b = new EventEmitter();
    const events = [];
    first([[a, 'done'], [b, 'done']], (err, emitter, name, args) => {
      events.push([err, emitter === b, name, args]);
    });
    b.emit('done', 'second', 3);
    a.emit('done', 'late');
    return [events, a.listenerCount('done'), b.listenerCount('done')];
  },
  forwarded(get) {
    return get({socket:{remoteAddress:'127.0.0.1'},
      headers:{'x-forwarded-for':' 192.0.2.1,  192.0.2.2 , 192.0.2.3'}});
  },
  'media-typer'(media) {
    const value = media.parse(' Application/Problem+JSON ');
    return [value.type, value.subtype, value.suffix, media.format(value), media.test('bad type')];
  },
  'merge-descriptors'(merge) {
    const dest = {label:'old'};
    const src = Object.defineProperty({label:'new'}, 'count', {get() { return this.label.length; }});
    merge(dest, src, false);
    dest.label += '!';
    return [dest.label, dest.count, Object.keys(dest)];
  },
  negotiator(Negotiator) {
    const n = new Negotiator({headers:{'accept-language':'en;q=0.1, fr, de;q=0',
      'accept-encoding':'br;q=1, gzip;q=0, identity;q=0.5'}});
    return [n.languages(['de','en','fr']), n.encodings(['identity','gzip','br'])];
  },
  'object-inspect'(inspect) {
    const x = {label:'ok'};
    x.self = x;
    return [inspect(x), inspect({outer:{inner:2}}, {depth:1})];
  },
  'on-finished'(onFinished) {
    const msg = new EventEmitter();
    msg.finished = false;
    msg.socket = new EventEmitter();
    msg.socket.writable = true;
    const events = [];
    for (const n of [1, 2]) onFinished(msg, (error, owner) => events.push([n, error, owner === msg]));
    msg.finished = true;
    msg.emit('finish');
    msg.socket.emit('close');
    return [events, msg.socket.listenerCount('close'), msg.listenerCount('finish')];
  },
  once(once) {
    let calls = 0;
    const obj = {offset:4, add:once(function (n) { calls++; return this.offset + n; })};
    return [obj.add(2), obj.add(9), obj.add.called, calls];
  },
  parseurl(parse) {
    const req = {url:'/old?a=1', originalUrl:'/base/old?a=1'};
    const first = parse(req);
    const reused = first === parse(req);
    req.url = '/new?b=2';
    const next = parse(req);
    return [reused, first !== next, next.pathname, next.query, parse.original(req).pathname];
  },
  async 'raw-body'(read) {
    const chunks = Buffer.from('A中');
    const run = async limit => {
      const input = new PassThrough();
      const body = read(input, {encoding:'utf-8', limit});
      input.write(chunks.subarray(0, 2));
      input.end(chunks.subarray(2));
      try { return await body; }
      catch (e) { return [e.status, e.type, e.limit, e.received]; }
      finally { input.destroy(); }
    };
    return [await run(4), await run(3)];
  },
  router(Router) {
    const router = new Router();
    const order = [];
    router.use((req, res, next) => { order.push(req.method); next(); });
    router.get('/item/:id', (req, res, next) => { order.push(req.params.id); next(); });
    return new Promise((resolve, reject) => {
      router({method:'GET', url:'/item/a%20b?q=1'}, {}, error => error ? reject(error) : resolve(order));
    });
  },
  'safer-buffer'({Buffer: Safe}) {
    const bytes = new Uint8Array([10, 20, 30, 40]);
    const view = Safe.from(bytes.buffer, 1, 2);
    const copy = Safe.from(bytes.subarray(1, 3));
    bytes[1] = 99;
    return [view.toString('hex'), copy.toString('hex'), Safe.alloc(2).toString('hex')];
  },
  'side-channel'(channel) {
    const state = channel(), a = {}, b = {};
    state.set(a, 'first');
    state.set(b, 'second');
    state.set(a, 'updated');
    const values = [state.get(a), state.get(b), state.has({})];
    state.delete(a);
    return [...values, state.has(a), state.has(b)];
  },
  unpipe(unpipe) {
    const src = new PassThrough();
    const sinks = [new PassThrough(), new PassThrough()];
    const events = [];
    for (const [i, sink] of sinks.entries()) {
      sink.on('unpipe', owner => events.push([i, owner === src]));
      src.pipe(sink);
    }
    unpipe(src);
    src.destroy();
    for (const sink of sinks) sink.destroy();
    return events;
  },
  vary(vary) {
    const header = vary.append('Accept, Origin', ['accept', 'Accept-Encoding']);
    return [header, vary.append(header, '*'), vary.append('*', 'Cookie')];
  }
};

const [name, mode] = process.argv.slice(2);
let stage = 'load';
try {
  const api = mode === 'esm' ? await import(name) : load(name);
  stage = 'call';
  const value = await samples[name](api);
  console.log(JSON.stringify({name, value}));
} catch (e) {
  console.log(JSON.stringify({name, stage, error:String(e), code:e.code, stack:e.stack}));
}
