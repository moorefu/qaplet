// SPDX-License-Identifier: MIT
import express from 'express';

const app = express();
app.get('/hello/:who', (req, res) => res.send('hello ' + req.params.who));
const server = app.listen(0, '127.0.0.1', async () => {
  try {
    const reply = await fetch('http://127.0.0.1:' + server.address().port + '/hello/qaplet');
    console.log(reply.status, await reply.text());
  } finally {
    server.close();
  }
});
