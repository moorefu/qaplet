// SPDX-License-Identifier: MIT
// Separate route diagnostic. This does not replace the locked res.send test.
import express from 'express';
import depd from 'depd';

const warn = depd('route');
if (!warn._file.endsWith('/route.mjs')) throw Error('missing depd caller');
const app = express();
app.get('/hello/:who', (req, res) => {
  const body = 'hello ' + req.params.who;
  if (process.argv[2] === 'send') res.send(body);
  else res.end(body);
});
app.use((error, req, res, next) => {
  console.log(String(error), error.stack);
  res.statusCode = 500;
  res.end();
});
const server = app.listen(0, '127.0.0.1', async () => {
  try {
    const url = 'http://127.0.0.1:' + server.address().port + '/hello/qaplet';
    const reply = await fetch(url);
    console.log(reply.status, await reply.text());
  } finally {
    server.close();
  }
});
