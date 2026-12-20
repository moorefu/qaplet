// SPDX-License-Identifier: MIT
// Probe the public operations separately when res.send stops at the first one.
import express from 'express';
import http from 'node:http';

const app = express();
const body = 'hello qaplet';
try {
  console.log('etag', app.get('etag fn')(body, 'utf8'));
} catch (error) {
  console.log('etag', String(error), error.stack);
}
const server = http.createServer((req, res) => {
  console.log('headers', typeof res.getHeader, typeof res.removeHeader);
  try {
    res.setHeader('Content-Length', String(body.length));
  } catch (error) {
    console.log('length', String(error), error.stack);
  }
  res.end(body);
});
server.listen(0, '127.0.0.1', async () => {
  try {
    const reply = await fetch('http://127.0.0.1:' + server.address().port + '/');
    console.log(reply.status, await reply.text());
  } finally {
    server.close();
  }
});
