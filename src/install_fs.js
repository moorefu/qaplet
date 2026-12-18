// SPDX-License-Identifier: MIT
((fs, lock, unlock, syncDirectory, replace, chmod, symlink, readlink, mkdtemp) => {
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

  return {lockSync, syncDirectorySync, replaceSync, chmodSync, symlinkSync, readlinkSync,
          mkdtempSync, copyFileSync, cpSync};
})
