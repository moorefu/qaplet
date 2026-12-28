// SPDX-License-Identifier: MIT
// The Desktop adapter checks EOF before writing the final fixed-size chunk.
// Keep the reader reserved until the adapter reports finish or cancellation.
export function referenceDownload(reader) {
  let busy = false, sent = 0, completed = 0, stopped = 0;

  function response(signal) {
    if (busy || signal.aborted) return new Response('Try again later', {status: 409});
    let reading = false, eof = false, cancelled = false, released = false;

    function releaseLock() {
      if (released || reading) return;
      released = true;
      busy = false;
      if (eof && !cancelled && !signal.aborted) ++completed;
      else ++stopped;
    }

    // The adapter calls cancel even when header setup fails before read().
    // An interrupted native read still owns its slot until it settles.
    function cancel() {
      cancelled = true;
      releaseLock();
    }

    async function read() {
      if (released || cancelled || signal.aborted) return {done: true};
      if (sent === reader.size) {
        eof = true;
        return {done: true};
      }
      reading = true;
      try {
        const value = await reader.readAt(BigInt(sent), 65536, {signal});
        if (cancelled || signal.aborted) return {done: true};
        if (!value.length) throw Error('Unexpected end of reference');
        sent += value.length;
        return {value, done: false};
      } finally {
        reading = false;
        if (cancelled) releaseLock();
      }
    }

    const stream = {read, cancel, releaseLock};
    const result = {
      status: 200, body: {getReader: () => stream},
      headers: {'content-type': 'application/octet-stream', 'content-length': String(reader.size)}
    };
    busy = true;
    sent = 0;
    return result;
  }

  function stats() {
    return {size: reader.size, busy, sent, completed, stopped, usage: reader.resourceUsage()};
  }

  return {response, stats};
}
