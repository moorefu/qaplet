// SPDX-License-Identifier: MIT
((fs, lock, unlock, syncDirectory, replace, chmod, symlink, readlink, mkdtemp, Buffer, process, resources) => {
  const {openSync, closeSync, readSync, writeSync, lstatSync, mkdirSync,
         readdirSync, realpathSync, unlinkSync, rmSync} = fs;
  const {Error, RangeError, TypeError} = globalThis;
  const {isInteger} = Number;
  const Bytes = Uint8Array;
  const includes = Function.prototype.call.bind(String.prototype.includes);
  const startsWith = Function.prototype.call.bind(String.prototype.startsWith);
  const lower = Function.prototype.call.bind(String.prototype.toLowerCase);
  const slice = Function.prototype.call.bind(String.prototype.slice);
  const min = Math.min;
  const isFile = Function.prototype.call.bind(fs.Stats.prototype.isFile);
  const isDirectory = Function.prototype.call.bind(fs.Stats.prototype.isDirectory);
  const isLink = Function.prototype.call.bind(fs.Stats.prototype.isSymbolicLink);
  const maxBytes = 512 * 1024 * 1024;

  function fail(code, message, Kind = Error) {
    const error = new Kind(message);
    error.code = code;
    throw error;
  }
  function path(value) {
    if (typeof value !== 'string') fail('ERR_INVALID_ARG_TYPE', 'Expected a string path', TypeError);
    if (!value || includes(value, '\0')) fail('ERR_INVALID_ARG_VALUE', 'Invalid path', TypeError);
    const prefix = lower(slice(value, 0, 7));
    if (startsWith(prefix, 'qjb:') || prefix === 'qaplet:') fail('EROFS', 'Host path required');
    return value;
  }
  // Never remove the lock file. Replacing its inode would split the lock.
  function lockSync(name) {
    let token;
    const handle = {close() {
      if (token !== undefined) {
        const held = token;
        token = undefined;
        unlock(held);
      }
    }};
    token = lock(path(name));
    return handle;
  }
  function syncDirectorySync(name) { syncDirectory(path(name)); }
  function replaceSync(source, dest) { replace(path(source), path(dest)); }
  function chmodSync(name, mode) {
    path(name);
    if (!isInteger(mode) || mode < 0 || mode > 0o777)
      fail('ERR_OUT_OF_RANGE', 'Expected permission bits 0 to 0777', RangeError);
    chmod(name, mode);
  }
  function symlinkSync(target, name) { symlink(path(target), path(name)); }
  function readlinkSync(name) { return readlink(path(name)); }
  function mkdtempSync(prefix) { return mkdtemp(path(prefix)); }

  function limit() { fail('ERR_QAPLET_LIMIT', 'Copy limit exceeded', RangeError); }
  // Only regular files in a stable local tree. Never open an existing
  // destination for truncation. Close both descriptors even on short I/O.
  function copyNew(source, dest, info, budget) {
    if (!isFile(info)) fail('EINVAL', 'Expected a regular file');
    if (info.size > budget.bytes) limit();
    const input = openSync(source, 'r');
    let created = false;
    try {
      try {
        const output = openSync(dest, 'wx', 0o600);
        created = true;
        try {
          const block = budget.block ??= new Bytes(65536);
          for (;;) {
            const count = readSync(input, block, 0, min(65536, budget.bytes + 1), null);
            if (!count) break;
            if (count > budget.bytes) limit();
            budget.bytes -= count;
            let offset = 0;
            while (offset < count) {
              const n = writeSync(output, block, offset, count - offset, null);
              if (!n) fail('EIO', 'File write made no progress');
              offset += n;
            }
          }
        } finally { closeSync(output); }
      } finally { closeSync(input); }
      chmodSync(dest, info.mode & 0o777);
    } catch (error) {
      if (created) unlinkSync(dest);
      throw error;
    }
  }

  function copyFileSync(source, dest) {
    path(source);
    path(dest);
    const info = lstatSync(source);
    const prior = lstatSync(dest, {throwIfNoEntry: false});
    const budget = {__proto__: null, bytes: maxBytes};
    if (!prior) return copyNew(source, dest, info, budget);
    if (!isFile(prior) || (prior.dev === info.dev && prior.ino === info.ino))
      fail('EINVAL', 'Expected a distinct regular file');
    const staging = mkdtempSync(dest + '.');
    try {
      const file = staging + '/data';
      copyNew(source, file, info, budget);
      replaceSync(file, dest);
    } finally { rmSync(staging, {recursive: true, force: true}); }
  }

  // cpSync accepts only the recursive option and requires a fresh destination. On failure the caller owns the
  // partial tree. Links are copied literally and never traversed.
  function cpSync(source, dest, options = undefined) {
    path(source);
    path(dest);
    if (options !== undefined && (!options || typeof options !== 'object'))
      fail('ERR_INVALID_ARG_TYPE', 'Expected copy options', TypeError);
    const recursive = options?.recursive ?? false;
    if (typeof recursive !== 'boolean')
      fail('ERR_INVALID_ARG_TYPE', 'Expected boolean recursive option', TypeError);
    const budget = {__proto__: null, bytes: maxBytes, entries: 12000};
    function visit(from, to, depth) {
      if (depth > 64 || --budget.entries < 0) limit();
      const info = lstatSync(from);
      if (isLink(info)) return symlinkSync(readlinkSync(from), to);
      if (!isDirectory(info)) return copyNew(from, to, info, budget);
      if (!recursive) fail('EISDIR', 'Directory copy requires recursive: true');
      mkdirSync(to, 0o700);
      if (depth === 0) {
        const root = realpathSync(from);
        const output = realpathSync(to);
        const separator = root[0] === '/' ? '/' : '\\';
        const prefix = root[root.length - 1] === separator ? root : root + separator;
        if (startsWith(output, prefix)) {
          rmSync(to, {recursive: true});
          fail('EINVAL', 'Destination lies inside the source');
        }
      }
      const names = readdirSync(from);
      if (names.length > budget.entries) limit();
      for (let i = 0; i < names.length; ++i) {
        const child = '/' + names[i];
        visit(from + child, to + child, depth + 1);
      }
      chmodSync(to, info.mode & 0o777);
    }
    visit(source, dest, 0);
  }

  // Trusted build-time STORE index. Never accept an archive path or open
  // arbitrary ZIP entries. Metadata is copied before the first asynchronous I/O.
  const {open} = fs.promises;
  const Wait = Promise;
  const floor = Math.floor;
  const copyBytes = Function.prototype.call.bind(Uint8Array.prototype.set);
  const sliceBytes = Function.prototype.call.bind(Uint8Array.prototype.subarray);
  const clearWindows = Function.prototype.call.bind(Map.prototype.clear);
  const {createHash} = resources.crypto;
  const sources = new WeakMap();
  const register = Function.prototype.call.bind(WeakMap.prototype.set);
  const lookup = Function.prototype.call.bind(WeakMap.prototype.get);
  resources.borrow = (reader, consume) => {
    const take = lookup(sources, reader);
    if (!take) throw new TypeError('Expected an open Installer resource');
    return take(consume);
  };
  const allocate = Buffer.alloc.bind(Buffer);
  const block = 256 * 1024;
  const maxReaders = 2;
  const batch = block * 4;
  const maxPosition = 0x7fffffffffffffffn;
  const digest = bytes => createHash('sha256').update(bytes).digest('hex');
  const isDigest = value => typeof value === 'string' && /^[0-9a-f]{64}$/.test(value);
  const decimal = value => typeof value === 'string' && /^\d{16}$/.test(value);

  function range(value, limit) {
    if (typeof value === 'bigint' && value >= 0n && value <= BigInt(limit)) return Number(value);
    if (!Number.isSafeInteger(value) || value < 0 || value > limit)
      fail('ERR_OUT_OF_RANGE', 'Invalid resource range', RangeError);
    return value;
  }

  function invalidIndex() { fail('ERR_QAPLET_RESOURCE_INDEX', 'Invalid resource index'); }

  function selectEntry(index, name) {
    if (!index || index.version !== 1 || typeof name !== 'string' ||
        !/^[a-zA-Z0-9_.-]{1,128}$/.test(name)) invalidIndex();
    const {external, entries, length, trailerBytes, trailer} = index;
    if (typeof external !== 'boolean' || !Array.isArray(entries) || entries.length > 256 ||
        !decimal(length) || !isDigest(trailer) || !isInteger(trailerBytes) ||
        trailerBytes < 22 || trailerBytes > 65536) invalidIndex();
    let entry;
    for (const item of entries) {
      if (item?.name !== name) continue;
      if (entry) invalidIndex();
      entry = item;
    }
    if (!entry) fail('ENOENT', 'Resource unavailable on this platform');
    const {size, offset, hashes, sha256, header, headerBytes} = entry;
    if (!isInteger(size) || size <= 0 || size > 8 * 1024 ** 3 || !decimal(offset) ||
        !isDigest(header) || !isDigest(sha256) || headerBytes !== 37 + name.length + (external ? 20 : 0) ||
        !Array.isArray(hashes) || hashes.length !== Math.ceil(size / block)) invalidIndex();
    const base = BigInt(offset);
    const total = BigInt(length);
    if (total > BigInt(Number.MAX_SAFE_INTEGER) || base < 65536n || base % 65536n ||
        base + BigInt(size) > total - BigInt(trailerBytes) || (!external && total >= 2147483648n))
      invalidIndex();
    const expected = [];
    for (let i = 0; i < Math.ceil(size / block); ++i) {
      const hash = hashes[i];
      if (!isDigest(hash)) invalidIndex();
      expected.push(hash);
    }
    return {external, total, trailerBytes, trailer, size, base, hashes: expected, sha256, header, headerBytes};
  }

  // Keep physical positions as BigInt through FileHandle.read. A mapped view is
  // copied and released by the existing file owner before read() settles.
  async function exact(handle, position, length, transfer, signal) {
    if (position < 0n || position > maxPosition - BigInt(length))
      throw new RangeError('Invalid file position');
    const bytes = allocate(length);
    for (let done = 0; done < length;) {
      const {bytesRead} = await handle.read(bytes, done, length - done, position + BigInt(done));
      if (!bytesRead) fail('ERR_QAPLET_RESOURCE_INTEGRITY', 'Truncated resource');
      done += bytesRead;
      transfer.bytes += bytesRead;
      transfer.calls++;
      checkSignal(signal);
    }
    return bytes;
  }

  function isStored(bytes, name, size, external) {
    const view = new DataView(bytes.buffer, bytes.byteOffset, bytes.length);
    const word = at => view.getUint16(at, true);
    const dword = at => view.getUint32(at, true);
    const member = 'assets/' + name;
    if (dword(0) !== 0x04034b50 || word(6) !== 0 || word(8) !== 0 ||
        word(26) !== member.length || word(28) !== (external ? 20 : 0)) return false;
    for (let i = 0; i < member.length; ++i)
      if (bytes[30+i] !== member.charCodeAt(i)) return false;
    if (!external) return dword(18) === size && dword(22) === size;
    const at = 30 + member.length;
    return dword(18) === 0xffffffff && dword(22) === 0xffffffff &&
      word(at) === 1 && word(at + 2) === 16 &&
      view.getBigUint64(at + 4, true) === BigInt(size) &&
      view.getBigUint64(at + 12, true) === BigInt(size);
  }

  async function releaseFile(file) {
    try {
      await file.close();
    } catch (error) {
      // This handle is private and drained. FileHandle keeps the descriptor
      // when submission fails, before native close takes ownership. Only then
      // can we retire it without another work slot. Never retry an OS close.
      if (file.fd >= 0) {
        try { closeSync(file.fd); }
        catch (cleanup) { error.cause = cleanup; }
      }
      throw error;
    }
  }

  function checkSignal(signal) {
    if (signal === undefined) return;
    const aborted = signal?.aborted;
    if (typeof aborted !== 'boolean')
      fail('ERR_INVALID_ARG_TYPE', 'Expected AbortSignal', TypeError);
    if (aborted) {
      const error = new Error('Resource operation aborted');
      error.name = 'AbortError';
      error.code = 'ABORT_ERR';
      error.cause = signal.reason;
      throw error;
    }
  }

  function operationSignal(options, opening = false) {
    if (!options || typeof options !== 'object' || Array.isArray(options) ||
        Object.keys(options).some(k => k !== 'signal' && !(opening && k === 'positional')))
      fail('ERR_INVALID_ARG_TYPE', opening ? 'Expected positional or signal' : 'Expected signal', TypeError);
    const {signal} = options;
    checkSignal(signal);
    return signal;
  }

  async function openResource(index, name, options = {}) {
    const signal = operationSignal(options, true);
    const {positional = false} = options;
    if (typeof positional !== 'boolean')
      fail('ERR_INVALID_ARG_VALUE', 'Expected only a boolean positional option', TypeError);
    const {external, total, trailerBytes, trailer, size, base, hashes, sha256, header, headerBytes} =
      selectEntry(index, name);
    const path = external ? 'assets.qap' : process.execPath;
    // FILEMAP is the existing Windows numeric open flag. Mapping failures and
    // quota errors must propagate. POSIX uses positional reads on the same fd.
    const windows = process.platform === 'win32';
    const mapped = windows && !positional;
    const transfer = {bytes: 0, calls: 0};
    const file = await open(path, mapped ? 0x20000000 : 'r');
    try {
      checkSignal(signal);
      const stat = await file.stat();
      checkSignal(signal);
      if (!stat.isFile() || !Number.isSafeInteger(stat.size) ||
          BigInt(stat.size) !== total)
        fail('ERR_QAPLET_RESOURCE_INTEGRITY', 'Resource file identity mismatch');
      const local = await exact(file, base - BigInt(headerBytes), headerBytes, transfer, signal);
      checkSignal(signal);
      if (!isStored(local, name, size, external) || digest(local) !== header ||
          digest(await exact(file, total - BigInt(trailerBytes), trailerBytes, transfer, signal)) !== trailer)
        fail('ERR_QAPLET_RESOURCE_INTEGRITY', 'Resource framing mismatch');

      checkSignal(signal);
      let active = 0, peak = 0, closing, drained, loaded = 0, borrowed = false;
      let inFlightBytes = 0, peakInFlightBytes = 0, returnedBytes = 0;
      const cache = new Map();
      function verifyBlock(bytes, start) {
        if (digest(bytes) !== hashes[start / block])
          fail('ERR_QAPLET_RESOURCE_INTEGRITY', 'Resource integrity mismatch at ' + start);
        loaded += bytes.length;
      }
      async function windowAt(i, signal) {
        if (cache.has(i)) return cache.get(i);
        const start = i * block;
        const bytes = await exact(file, base + BigInt(start), Math.min(block, size - start), transfer, signal);
        verifyBlock(bytes, start);
        if (cache.size === maxReaders) cache.delete(cache.keys().next().value);
        cache.set(i, bytes);
        return bytes;
      }
      async function read(start, length, options = {}, mode = 'read') {
        const signal = operationSignal(options);
        if (closing) fail('ERR_QAPLET_RESOURCE_CLOSED', 'Resource closed');
        start = range(start, size);
        const limit = mode === 'batch' ? batch : block;
        length = mode === 'readAt' ? Math.min(range(length, limit), size - start)
                         : range(length, Math.min(limit, size - start));
        if (borrowed || active >= maxReaders) fail('ERR_QAPLET_LIMIT', 'Resource window budget exhausted', RangeError);
        active++;
        inFlightBytes += length;
        try {
          peakInFlightBytes = Math.max(peakInFlightBytes, inFlightBytes);
          peak = Math.max(peak, active);
          // Sequential reads need no cache. Batch four adjacent verification
          // windows in one private result to bound work and Promise dispatches.
          if (mode === 'batch') {
            const bytes = await exact(file, base + BigInt(start), length, transfer, signal);
            checkSignal(signal);
            for (let pos = 0; pos < length; pos += block)
              verifyBlock(bytes.subarray(pos, pos + block), start + pos);
            return bytes;
          }
          const result = allocate(length);
          for (let done = 0; done < length;) {
            const pos = start + done;
            const bytes = await windowAt(Math.floor(pos / block), signal);
            checkSignal(signal);
            const offset = pos % block;
            const take = Math.min(length - done, bytes.length - offset);
            copyBytes(result, sliceBytes(bytes, offset, offset + take), done);
            done += take;
          }
          if (mode !== 'stream') returnedBytes += length;
          return result;
        } finally {
          inFlightBytes -= length;
          if (!--active) drained?.();
        }
      }
      async function* stream(start = 0, length, options = {}) {
        const signal = operationSignal(options);
        if (closing) fail('ERR_QAPLET_RESOURCE_CLOSED', 'Resource closed');
        start = range(start, size);
        length = length === undefined ? size - start : range(length, size - start);
        for (let pos = start; pos < start + length;) {
          const remaining = start + length - pos;
          const full = Math.min(batch, start + length === size
            ? remaining : Math.floor(remaining / block) * block);
          const bytes = pos % block === 0 && full
            ? await read(pos, full, {signal}, 'batch')
            : await read(pos, Math.min(block - pos % block, remaining), {signal}, 'stream');
          checkSignal(signal);
          pos += bytes.length;
          returnedBytes += bytes.length;
          yield bytes;
        }
      }
      function close() {
        return closing ??= (async () => {
          // Publish closing before invoking any replaceable JS method.
          await 0;
          if (active) await new Wait(resolve => { drained = resolve; });
          try { clearWindows(cache); }
          finally { await releaseFile(file); }
        })();
      }
      const info = Object.freeze({name, size, sha256, offset: base, fileSize: stat.size, method: 'STORE',
        block, maxReaders, external, backend: mapped ? 'FILEMAP' : windows ? 'ReadFile-at' : 'pread'});
      function stats() {
        return {loaded, active, peak, windows: cache.size, readBytes: transfer.bytes, reads: transfer.calls};
      }
      function resourceUsage() {
        let cachedBytes = 0;
        for (const bytes of cache.values()) cachedBytes += bytes.length;
        return Object.freeze({...stats(), cachedBytes, cacheBudget: maxReaders * block, inFlightBytes,
          peakInFlightBytes, returnedBytes, closing: !!closing});
      }
      // Archive inspection and extraction are synchronous. Retain the same
      // opened file, two verified windows and one active reservation for the
      // entire walk. Never suspend a FileHandle with pending asynchronous I/O.
      function archiveRead(position, length) {
        if (!borrowed || length > block || position < 0 || length > size - position)
          fail('ERR_OUT_OF_RANGE', 'Invalid archive read', RangeError);
        inFlightBytes = length;
        try {
          peakInFlightBytes = Math.max(peakInFlightBytes, length);
          const result = new Bytes(length);
          for (let done = 0; done < length;) {
            const pos = position + done;
            const i = floor(pos / block);
            const start = i * block;
            let bytes = cache.get(i);
            if (!bytes) {
              bytes = allocate(min(block, size - start));
              for (let at = 0; at < bytes.length;) {
                const n = readSync(file.fd, bytes, at, bytes.length - at, base + BigInt(start + at));
                if (!n) fail('ERR_QAPLET_RESOURCE_INTEGRITY', 'Truncated resource');
                transfer.calls++;
                transfer.bytes += n;
                at += n;
              }
              verifyBlock(bytes, start);
              if (cache.size === maxReaders) cache.delete(cache.keys().next().value);
              cache.set(i, bytes);
            }
            const offset = pos - start;
            const take = min(length - done, bytes.length - offset);
            copyBytes(result, sliceBytes(bytes, offset, offset + take), done);
            done += take;
          }
          returnedBytes += length;
          return result.buffer;
        } finally { inFlightBytes = 0; }
      }
      const reader = Object.freeze({info, size, stat: () => info, resourceUsage, stream, close, stats,
        read: (start, length, options) => read(start, length, options),
        readAt: (start, length, options) => read(start, length, options, 'readAt')});
      register(sources, reader, consume => {
        if (closing) fail('ERR_QAPLET_RESOURCE_CLOSED', 'Resource closed');
        if (active) fail('ERR_QAPLET_LIMIT', 'Resource busy', RangeError);
        borrowed = true;
        active++;
        try {
          peak = Math.max(peak, active);
          clearWindows(cache);
          return consume(archiveRead, size, sha256);
        } finally {
          borrowed = false;
          if (!--active) drained?.();
        }
      });
      return reader;
    } catch (error) {
      try { await releaseFile(file); }
      catch (cleanup) {
        // An abort already owns its cause, even when the reason is undefined.
        if (error.code === 'ABORT_ERR') error.cleanupError = cleanup;
        else error.cause = cleanup;
      }
      throw error;
    }
  }

  return {lockSync, syncDirectorySync, replaceSync, chmodSync, symlinkSync, readlinkSync,
          mkdtempSync, copyFileSync, cpSync, openResource};
})
