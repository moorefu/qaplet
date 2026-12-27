// SPDX-License-Identifier: MIT
/// <reference path="../../../types/desktop/qaplet-desktop.d.ts" />
import desktop, {createDesktop, type DesktopOptions, type DesktopSession} from 'qaplet:desktop';

export async function serve(signal: AbortSignal) {
  const session = await createDesktop({
    mode: 'headless', host: '127.0.0.1', port: 0, signal,
    async onClose(reason) {
      if (reason === 'abort') return;
      // @ts-expect-error The runtime reports the first close reason, not an arbitrary string.
      const invalid: 'timeout' = reason;
    },
    handle(req, res) {
      const host: string = req.headers.host;
      req.on('data', chunk => chunk.byteLength).once('aborted', () => req.aborted);
      res.setHeader('content-type', 'text/plain').once('finish', () => res.writableEnded);
      const type: string | undefined = res.getHeader('content-type');
      res.statusCode = req.method === 'GET' && req.url === '/' ? 200 : 404;
      if (res.write('ready')) res.end();
      else res.once('drain', () => res.end());
    },
  });
  const manual: 'headless' = session.mode;
  const noOwner: undefined = session.browser;
  await session.close();
  await session.done;
}

export async function launch(options: DesktopOptions) {
  const cli: null = await desktop.createDesktop({mode: 'cli'});
  const manual = await createDesktop({open: false});
  const noWindow: undefined = manual.browser;
  const required = await createDesktop({required: true});
  const pid: number = required.browser.pid;
  // @ts-expect-error Browser metadata is immutable.
  required.browser.profile = 'other';
  const automatic = await createDesktop();
  if (automatic.mode === 'headless') {
    // @ts-expect-error Fallback has no managed process.
    automatic.browser.pid;
  } else {
    const executable: string = automatic.browser.file;
  }
  const dynamic: DesktopSession | null = await createDesktop(options);
  if (dynamic) await dynamic.done;
}

// @ts-expect-error CLI mode cannot launch a browser.
createDesktop({mode: 'cli', open: true});
// @ts-expect-error Headless mode cannot require a browser.
createDesktop({mode: 'headless', required: true});
// @ts-expect-error A disabled window cannot be mandatory.
createDesktop({open: false, required: true});
// @ts-expect-error Desktop binds to IPv4 loopback only.
createDesktop({host: 'localhost'});
// @ts-expect-error A static port cannot be requested.
createDesktop({port: 8080});
