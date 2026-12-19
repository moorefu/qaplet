// SPDX-License-Identifier: MIT
import WebSocket from 'ws';
import process from 'node:process';

const url = 'ws://127.0.0.1:' + process.argv[2] + '/';
const socket = new WebSocket(url);
const data = [];
socket.on('message', message => {
  data.push(message.toString());
  if (data.length === 4) socket.close(1000, 'ok');
});
socket.on('close', code => console.log(code, data.join(',')));
