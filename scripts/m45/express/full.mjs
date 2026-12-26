// SPDX-License-Identifier: MIT
import express from 'express';

const app = express();
app.use((req, res, next) => {
  res.set('X-Request-Method', req.method);
  next();
});
app.use(express.json({limit: '1kb'}));

app.get('/items/:id', (req, res) => {
  res.json({id: req.params.id, label: req.query.label, tags: req.query.tag});
});
app.post('/items/:id', (req, res) => {
  res.status(201).json({id: req.params.id, name: req.body.name, count: req.body.count});
});

const conflict = new Error('item conflict');
app.get('/conflict', () => { throw conflict; });
app.use((req, res) => res.status(404).json({error: 'not found'}));
app.use((err, req, res, next) => {
  if (err === conflict) return res.status(409).json({error: err.message});
  if (err.type === 'entity.parse.failed') return res.status(err.status).json({error: err.type});
  console.error(err.code, String(err), err.stack);
  res.status(500).json({error: 'unexpected'});
});

const server = app.listen(0, '127.0.0.1', async () => {
  const origin = 'http://127.0.0.1:' + server.address().port;
  async function request(path, body) {
    const options = body === undefined ? {} : {
      method: 'POST', headers: {'Content-Type': 'application/json'}, body
    };
    const reply = await fetch(origin + path, {...options, redirect: 'error'});
    console.log(reply.status, reply.headers.get('x-request-method'),
                reply.headers.get('content-type'), await reply.text());
  }

  try {
    await request('/items/red%20pen?label=blue+ink&tag=a&tag=b');
    await request('/items/42', JSON.stringify({name: 'pencil', count: 3}));
    await request('/items/42', '{"name":');
    await request('/conflict');
    await request('/missing');
  } catch (err) {
    console.error(err.code, String(err), err.stack);
    throw err;
  } finally {
    server.close(err => {
      if (err) throw err;
      console.log('closed');
    });
  }
});
