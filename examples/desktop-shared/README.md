# Desktop static assets

Copy `http.mjs` and `static.mjs` into the application directory. Repack the
application after changing either file. Use a Network + Installer builder for
M7 resources. The following `app/main.mjs` serves a small embedded page and
a larger resource stored inside the application.

```js
import {createDesktop} from 'qaplet:desktop';
import {openResource} from 'qaplet:fs';
import index from './asset-index.mjs';
import {createStaticHandler} from './static.mjs';

const data = await openResource(index, 'data');
try {
  const site = createStaticHandler({
    files: {
      '/index.html': new TextEncoder().encode('<title>Files</title><a href="./data.bin">Download</a>'),
      '/data.bin': data
    },
    etag: true
  });
  try {
    const session = await createDesktop({...site, required: true});
    await session.done;
  } finally {
    await site.onClose();
  }
} finally {
  await data.close();
}
```

From a fresh directory containing `app/` and the trusted input `data.bin`:

```sh
qaplet.com compile app --store data.bin --entry main.mjs -o files.com
```

For an external resource, use `pack app --store data.bin --entry main.mjs -o files.qjb`
then `run files.qjb` from the directory containing the generated `assets.qap`.
For both sources use `compile app --store data.bin --external extra.bin --entry main.mjs -o files.com`.
Open the second reader with `openResource(index.sidecar, 'data')` and give it
its own public name. Run from the directory containing the matching sidecar.
Keep the pair immutable throughout a session. M7 checks metadata on open and
verifies content windows as requested. A validator or HEAD response alone
cannot establish the integrity of unread content.

## Serving rules

- Mount both `handle` and `onClose` through `createDesktop`. Desktop enforces
  loopback, authority, origin, session and page policy before dispatch. Use
  relative links so the session prefix survives. Never log the launch URL.
  Dispatch private API and SSE paths first, including their own authorization
  and unknown-route handling. Serve only trusted application content.
- The literal, case-sensitive table is the entire public file list. There
  is no filesystem traversal or URL decoding. Start names with one slash.
  Segments allow ASCII letters, digits, dots, underscores and hyphens.
  Empty segments, single-dot segments, consecutive dots, query strings
  and trailing slashes in file names are rejected. On a request, a trailing slash selects
  `index.html` within that directory. Set `spaFallback: true` to send the
  root index for unknown dot-free paths advertising `text/html` as an Accept
  item. This is off by default. MIME follows the served file's extension,
  falling back to `application/octet-stream`.
- Use up to 512 names per table. Values are copied byte views up to 1 MiB
  each (4 MiB total per table) or open M7 STORE readers.
  After construction the handler owns the readers. Use a separate reader per
  session. Call `onClose()` even if launching fails. It cancels active
  transfers, closes all readers and waits for started STORE iterators
  to release their batches. Repeated close is safe. A reader that never
  settles its pending read or cancellation also delays shutdown. The outer
  `finally` above also covers construction failure.
- GET supports one byte range, including open and suffix ranges. Malformed,
  multiple, unsafe-integer or unsatisfiable ranges receive 416. HEAD ignores
  Range. The existing HTTP limit of 256 MiB applies per advertised response,
  including HEAD. Larger representations require bounded GET ranges such
  as `Range: bytes=0-65535`. A response over the limit receives 413.
- `etag: true` enables quoted SHA-256 validators, If-None-Match and exact
  strong If-Range matching. Desktop retains `Cache-Control: no-store`.
- The shared adapter splits writes at 64 KiB, waits for drain and forwards
  cancellation to the resource stream. Each transfer reads at most one
  M7 batch at a time. All paths mapped to one reader share two slots.
  Each slot stays occupied until the transfer finishes or is interrupted,
  including time waiting on a slow peer. After disconnect the slot remains
  reserved until any pending read and iterator cleanup finish. Further GETs receive 503 while
  busy. Retry after a transfer ends. Each slot can hold one 1 MiB batch
  in addition to HTTP buffers and the reader's shared window cache.
- A failed read yields 502 before commitment or interrupts a partial transfer.
  On an integrity error the handler retires that reader, interrupts its other
  transfers and rejects every alias with 502 for the rest of the session.
  Unrelated assets remain available. Reader cleanup failures surface through
  `onClose()`. Restore a verified pair and start a new session to recover.
  Consumers must verify lengths, including when retrying.

Build once on Ubuntu and retain the pristine mixed-layout pair. Run the
loopback regression on each target using a trusted copy of the same supply
and CLI. The test checks SHA-256 for all three inputs before exercising
the app, including a corruption fixture in a disposable copy.

~~~sh
python3 scripts/desktop/check_static.py PATH_TO_CLI --supply out/static
python scripts/desktop/check_static.py PATH_TO_CLI --consume out/static
~~~
