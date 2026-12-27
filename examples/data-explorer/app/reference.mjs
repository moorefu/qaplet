// SPDX-License-Identifier: MIT
// Keep one transfer per session. A slow socket must not multiply reader
// reservations. The session owns the reader, each response owns its cursor.
export function referenceDownload(reader) {
  let busy = false, sent = 0, completed = 0, stopped = 0;

  function response(signal) {
    if (busy || signal.aborted) return new Response('Try again later', {status: 409});
    // A request can disconnect before the adapter pulls the first chunk.
    const abandon = () => { busy = false; ++stopped; };
    signal.addEventListener('abort', abandon, {once: true});
    busy = true;
    sent = 0;
    async function* chunks() {
      signal.removeEventListener('abort', abandon);
      if (signal.aborted) return;
      let done = false;
      try {
        while (sent < reader.size) {
          const data = await reader.readAt(BigInt(sent), 65536, {signal});
          if (signal.aborted) return;
          if (!data.length) throw Error('Unexpected end of reference');
          sent += data.length;
          yield data;
        }
        done = true;
      } finally {
        busy = false;
        if (done) ++completed;
        else ++stopped;
      }
    }
    return {
      status: 200, body: chunks(),
      headers: {'content-type': 'application/octet-stream', 'content-length': String(reader.size)}
    };
  }

  function stats() {
    return {size: reader.size, busy, sent, completed, stopped, usage: reader.resourceUsage()};
  }

  return {response, stats};
}
