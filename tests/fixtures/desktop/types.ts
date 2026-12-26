// SPDX-License-Identifier: MIT
/// <reference path="../../../types/desktop/qaplet-desktop.d.ts" />
import {createDesktop} from 'qaplet:desktop';

export async function serve(signal: AbortSignal) {
  const session = await createDesktop({
    mode: 'headless', host: '127.0.0.1', port: 0, signal,
    async onClose(reason) {
      if (reason === 'abort') return;
    },
    handle(req, res) {
      res.setHeader('content-type', 'text/plain');
      res.statusCode = req.method === 'GET' && req.url === '/' ? 200 : 404;
      res.end('ready');
    },
  });
  if (session) {
    await session.close();
    await session.done;
  }
}
