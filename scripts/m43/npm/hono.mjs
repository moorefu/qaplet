// SPDX-License-Identifier: MIT
import {Hono} from 'hono';

const app = new Hono();
app.get('/hello/:who', c => c.text('hello ' + c.req.param('who')));
const reply = await app.request('/hello/qaplet');
console.log(reply.status, await reply.text());
