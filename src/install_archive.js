// SPDX-License-Identifier: MIT
((walk, fs) => {
  const {mkdirSync, rmSync, lstatSync, realpathSync} = fs;
  const {isSafeInteger} = Number;
  const lower = Function.prototype.call.bind(String.prototype.toLowerCase);
  const MapClass = Map;
  const get = Function.prototype.call.bind(Map.prototype.get);
  const set = Function.prototype.call.bind(Map.prototype.set);
  const count = Function.prototype.call.bind(Object.getOwnPropertyDescriptor(Map.prototype, 'size').get);
  const indexOf = Function.prototype.call.bind(String.prototype.indexOf);
  const lastIndexOf = Function.prototype.call.bind(String.prototype.lastIndexOf);
  const slice = Function.prototype.call.bind(String.prototype.slice);
  const push = Function.prototype.call.bind(Array.prototype.push);
  const test = Function.prototype.call.bind(RegExp.prototype.test);
  const isDirectory = Function.prototype.call.bind(fs.Stats.prototype.isDirectory);
  function limit(value, ceiling) {
    if (value === undefined) return ceiling;
    if (!isSafeInteger(value) || value < 0 || value > ceiling)
      throw new RangeError('Invalid archive limit');
    return value;
  }
  function hostPath(file) {
    if (typeof file !== 'string' || !file || /^(qjb:|qaplet:|file:)/i.test(file) || /^\/zip(?:\/|$)/i.test(file) || file.includes('\0'))
      throw new TypeError('Expected a host file path');
    return file;
  }
  function apply(input, dest, options) {
    const {sha256, allowSymlinks = false, maxEntries, maxBytes, maxFileBytes,
           onEntry, signal} = options;
    hostPath(input);
    if ((dest !== null || sha256 !== undefined) &&
        (typeof sha256 !== 'string' || !/^[a-f0-9]{64}$/.test(sha256)))
      throw new TypeError('Expected a trusted SHA-256 digest');
    if (typeof allowSymlinks !== 'boolean' ||
        (onEntry !== undefined && typeof onEntry !== 'function'))
      throw new TypeError('Invalid archive options');
    const countLimit = limit(maxEntries, 12000);
    const sizeLimit = limit(maxBytes, 256 * 1024 * 1024);
    const fileLimit = limit(maxFileBytes, 64 * 1024 * 1024);
    const paths = new MapClass();
    const links = [];
    let entries = 0, bytes = 0, files = 0, directories = 0;
    function checkSignal() {
      if (signal?.aborted) {
        const error = new Error('Archive cancelled');
        error.name = 'AbortError';
        error.code = 'ABORT_ERR';
        throw error;
      }
    }
    function accept(name, type, size, target, mode) {
      if (++entries > countLimit || size > fileLimit || (bytes += size) > sizeLimit)
        throw new RangeError('Archive quota exceeded');
      let index = -1;
      do {
        index = indexOf(name, '/', index + 1);
        const path = index < 0 ? name : slice(name, 0, index);
        const key = lower(path);
        const prior = get(paths, key);
        if (prior && (prior.name !== path || (index < 0
            ? prior.type !== 'parent' || type !== 'dir'
            : prior.type !== 'dir' && prior.type !== 'parent')))
          throw new Error('Conflicting archive path');
        if (!prior && count(paths) >= 12000) throw new RangeError('Archive tree limit exceeded');
        if (!prior || index < 0) set(paths, key, {name:path, type:index < 0 ? type : 'parent'});
      } while (index >= 0);
      if (type === 'symlink') {
        const entry = get(paths, lower(name));
        entry.to = slice(name, 0, lastIndexOf(name, '/') + 1) + target;
        push(links, entry);
      } else if (type === 'dir') directories++;
      else files++;
      if (onEntry) onEntry({name, type, size, target, mode});
      checkSignal();
    }
    function validateLinks() {
      for (let i = 0; i < links.length; ++i) {
        let link = links[i];
        for (let depth = 0; link.type === 'symlink'; depth++) {
          const next = get(paths, lower(link.to));
          if (depth >= 32 || !next || next.name !== link.to)
            throw new Error('Unresolved archive link');
          link = next;
        }
      }
      checkSignal();
      if (dest !== null) verifyOwner(dest);
    }
    checkSignal();
    let owner;
    function verifyOwner(path) {
      const current = lstatSync(path);
      if (!isDirectory(current) || current.dev !== owner.dev || current.ino !== owner.ino)
        throw new Error('Archive destination replaced');
    }
    if (dest !== null) {
      if (test(/(^|[\\/])\.\.([\\/]|$)/, dest))
        throw new TypeError('Archive destination cannot traverse a parent');
      mkdirSync(dest, {mode:0o700});
    }
    try {
      if (dest !== null) {
        owner = lstatSync(dest);
        const canonical = realpathSync(dest);
        verifyOwner(canonical);
        dest = canonical;
      }
      const actual = walk(input, dest, allowSymlinks, accept, sha256, validateLinks);
      if (sha256 !== undefined && actual !== sha256) throw new Error('Archive SHA-256 mismatch');
      if (dest !== null) verifyOwner(dest);
      return {entries, bytes, files, directories, links:links.length, sha256:actual};
    } catch (error) {
      if (dest !== null) {
        // Before the very first stat there has been no callback.
        if (owner) verifyOwner(dest);
        rmSync(dest, {recursive:true});
      }
      throw error;
    }
  }
  function inspectSync(archive, options = {}) {
    return apply(archive, null, options);
  }
  function extractSync(archive, directory, options = {}) {
    return apply(archive, hostPath(directory), options);
  }
  return {inspectSync, extractSync};
})
