// SPDX-License-Identifier: MIT
import http from 'node:http';
import {Buffer} from 'node:buffer';

const maxBody = 64 * 1024;
const maxWrite = 64 * 1024;

// M4.3 accepts bytes but not an application-created ReadableStream in Response.
// Associate a producer with this exact response, without changing Web globals.
const producers = new WeakMap();
export function streamResponse(chunks, init) {
  const response = new Response(null, init);
  producers.set(response, chunks);
  return response;
}

function readBody(request) {
  return new Promise((resolve, reject) => {
    let buffer, used = 0;
    request.on('data', chunk => {
      buffer ??= Buffer.alloc(maxBody);
      used += chunk.length;
      if (used <= buffer.length) buffer.set(chunk, used - chunk.length);
    });
    request.once('aborted', () => reject(new Error('Request aborted')));
    // Drain even oversized bodies before replying on a reusable connection.
    request.once('end', () => resolve(used > maxBody ? null : buffer?.subarray(0, used)));
  });
}

function drain(output) {
  return new Promise(resolve => {
    function ready() {
      output.removeListener('drain', ready);
      output.removeListener('close', ready);
      resolve();
    }
    output.once('drain', ready);
    output.once('close', ready);
  });
}

async function send(output, response) {
  output.statusCode = response.status;
  for (const [key, value] of response.headers) {
    // node:http owns framing and connection lifetime.
    if (!['content-length', 'transfer-encoding', 'connection', 'upgrade'].includes(key))
      output.setHeader(key, value);
  }
  for await (const chunk of producers.get(response) ?? response.body ?? []) {
    if (output.closed) return;
    const bytes = typeof chunk === 'string' ? Buffer.from(chunk) : chunk;
    for (let i = 0; i < bytes.length; i += maxWrite) {
      if (!output.write(bytes.subarray(i, i + maxWrite))) await drain(output);
      if (output.closed) return;
    }
  }
  output.end();
}

export function createLocalServer(handler) {
  const server = http.createServer(async (input, output) => {
    try {
      const origin = 'http://127.0.0.1:' + server.address().port;
      const body = await readBody(input);
      const {method, headers} = input;
      if (body === null) {
        output.statusCode = 413;
        return output.end();
      }
      if (body && (method === 'GET' || method === 'HEAD')) {
        output.statusCode = 400;
        return output.end();
      }
      const request = new Request(origin + input.url, {method, headers, body});
      const response = await handler(request);
      if (!output.closed) await send(output, response);
    } catch (error) {
      if (output.closed) return;
      console.error(String(error));
      if (output.headersSent) return output.socket.destroy();
      output.statusCode = 500;
      output.end('Internal Server Error');
    }
  });
  return server;
}
