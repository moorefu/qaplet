// SPDX-License-Identifier: MIT
import {Buffer} from 'node:buffer';
const server = WebSocket.createServer(peer => {
  peer.onmessage = ({data}) => peer.send(data);
});
await new Promise(resolve => server.listen(0,'127.0.0.1',resolve));
try {
  await new Promise((resolve,reject) => {
    const socket = new WebSocket('ws://127.0.0.1:'+server.address().port+'/');
    const text = '你好'.repeat(500);
    const binary = Buffer.from([0,255,1,2,3]);
    let count = 0;
    socket.onopen = () => { socket.send(text); socket.send(binary); };
    socket.onmessage = ({data}) => {
      if (++count === 1 && data !== text) reject(new Error('text mismatch'));
      if (count === 2) {
        if (data.toString('hex') !== binary.toString('hex')) reject(new Error('binary mismatch'));
        socket.close(1000,'ok');
      }
    };
    socket.onerror = e => reject(e.error);
    socket.onclose = e => {
      if (count !== 2 || e.code !== 1000 || !e.wasClean || e.reason !== 'ok') reject(new Error('close'));
      else resolve();
    };
  });
} finally { await new Promise(resolve => server.close(resolve)); }
console.log('WebSocket text, binary, masked frames and close passed');
