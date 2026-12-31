// SPDX-License-Identifier: MIT
((walk, budget, cleanup, fs, resources) => {
  const {mkdirSync, lstatSync, realpathSync} = fs;
  const {Error, RangeError, TypeError} = globalThis;
  const {hasOwn, defineProperty} = Object;
  const {isSafeInteger} = Number;
  const lower = Function.prototype.call.bind(String.prototype.toLowerCase);
  const MapClass = Map;
  const get = Function.prototype.call.bind(Map.prototype.get);
  const set = Function.prototype.call.bind(Map.prototype.set);
  const count = Function.prototype.call.bind(Object.getOwnPropertyDescriptor(Map.prototype, 'size').get);
  const indexOf = Function.prototype.call.bind(String.prototype.indexOf);
  const each = Function.prototype.call.bind(Map.prototype.forEach);
  const slice = Function.prototype.call.bind(String.prototype.slice);
  const push = Function.prototype.call.bind(Array.prototype.push);
  const test = Function.prototype.call.bind(RegExp.prototype.exec);
  const isDirectory = Function.prototype.call.bind(fs.Stats.prototype.isDirectory);
  const isFile = Function.prototype.call.bind(fs.Stats.prototype.isFile);
  const isLink = Function.prototype.call.bind(fs.Stats.prototype.isSymbolicLink);
  function reject(code, entry, message, Kind = Error) {
    const error = new Kind(message);
    error.code = code;
    error.entry = entry;
    throw error;
  }
  const {keys, freeze} = Object;
  // Match native errors without invoking inherited setters on Error.prototype.
  function quota(reason, message, Kind = Error, limitName = null, limit = null, actual = null,
                 measurement = null, entry = null, entryIndex = null, format = null) {
    const error = new Kind(message);
    const fields = {__proto__:null, code:'ERR_ARCHIVE_LIMIT', reason, entry, entryIndex, format,
                    limitName, limit, actual, measurement};
    const names = keys(fields);
    for (let i = 0; i < names.length; ++i) {
      const key = names[i];
      defineProperty(error, key, {__proto__:null, value:fields[key],
                                 configurable:true, writable:true, enumerable:true});
    }
    throw error;
  }
  const {borrow} = resources;
  const build = budget(true), defaults = budget(false);
  let instance = defaults;
  let sealed = false;
  function configureLimits(options) {
    if (sealed) quota('CONFIG_SEALED', 'Archive configuration is sealed');
    // Seal before accessing any getters. A reentrant operation must not run
    // under the old budget and leave a pending increase behind it.
    sealed = true;
    configuring = true;
    try {
      if (!options || typeof options !== 'object' || Array.isArray(options))
        throw new TypeError('Expected archive limits');
      const next = {__proto__: null, ...instance};
      const names = keys(options);
      for (let i = 0; i < names.length; i++) {
        const name = names[i];
        if (!hasOwn(next, name)) throw new TypeError('Unknown archive limit');
        const value = options[name];
        if (value === undefined) throw new TypeError('Expected an explicit limit');
        next[name] = limit(value, build[name], name);
      }
      instance = freeze(next);
      return instance;
    } finally { configuring = false; }
  }
  let configuring = false;
  function start() {
    if (configuring) quota('CONFIGURING', 'Archive configuration in progress');
    sealed = true;
  }
  function limit(value, ceiling, name) {
    if (value === undefined) return ceiling;
    if (!isSafeInteger(value) || value < 0 || value > ceiling)
      quota('INVALID_LIMIT', 'Invalid archive limit', RangeError, name, ceiling,
            isSafeInteger(value) ? value : null, 'requestedLimit');
    return value;
  }
  function hostPath(file) {
    if (typeof file !== 'string' || !file || test(/^(qjb:|qaplet:|file:)/i, file) ||
        test(/^\/zip(?:\/|$)/i, file) || indexOf(file, '\0') >= 0)
      throw new TypeError('Expected a host file path');
    return file;
  }
  function checkParents(dest, windows) {
    function separator(c) { return c === '/' || (windows && c === '\\'); }
    for (let i = 1; i < dest.length; i++) {
      if (!separator(dest[i]) || separator(dest[i-1])) continue;
      if (windows && i === 2 && test(/^[a-z]:/i, dest)) continue;
      if (!isDirectory(lstatSync(slice(dest, 0, i))))
        reject('ERR_ARCHIVE_DESTINATION', null, 'Expected real destination parents');
    }
  }
  function apply(input, dest, options) {
    const inspect = dest === null;
    const policy = hasOwn(options, 'policy') ? options.policy : 'portable';
    if (policy !== 'portable' && policy !== 'target')
      reject('ERR_ARCHIVE_POLICY', null, 'Unknown archive policy', TypeError);
    const extended = policy === 'target';
    if (extended && inspect) dest = hostPath(options.destination);
    const {sha256, maxEntries, maxBytes, maxFileBytes, onEntry, signal} = options;
    const linksOption = hasOwn(options, 'allowSymlinks') ? options.allowSymlinks : undefined;
    const allowSymlinks = linksOption === undefined ? false : linksOption;
    if (typeof input === 'string') hostPath(input);
    if ((dest !== null || sha256 !== undefined) &&
        (typeof sha256 !== 'string' || !test(/^[a-f0-9]{64}$/, sha256)))
      reject('ERR_ARCHIVE_DIGEST', null, 'Expected a trusted SHA-256 digest', TypeError);
    if (typeof allowSymlinks !== 'boolean' ||
        (onEntry !== undefined && typeof onEntry !== 'function'))
      throw new TypeError('Invalid archive options');
    // Keep validation order observable to option getters. Native preflight
    // uses instance ceilings; the visitor applies narrower per-entry quotas.
    const maxInputBytes = limit(options.maxInputBytes, instance.maxInputBytes, 'maxInputBytes');
    const maxDecodedBytes = limit(options.maxDecodedBytes, instance.maxDecodedBytes, 'maxDecodedBytes');
    const fileLimit = limit(maxFileBytes, instance.maxFileBytes, 'maxFileBytes');
    const countLimit = limit(maxEntries, instance.maxEntries, 'maxEntries');
    const limits = {__proto__: null,
      maxInputBytes,
      maxDecodedBytes,
      maxFileBytes: instance.maxFileBytes,
      maxEntries: instance.maxEntries,
      maxDepth: limit(options.maxDepth, instance.maxDepth, 'maxDepth'),
      maxXzMemoryBytes: limit(options.maxXzMemoryBytes, instance.maxXzMemoryBytes, 'maxXzMemoryBytes')
    };
    const sizeLimit = limit(maxBytes, instance.maxDecodedBytes, 'maxBytes');
    // Keep the legacy record quota independent of implicit parent directories.
    limits.maxNodes = limit(options.maxNodes, instance.maxEntries, 'maxNodes');
    const paths = new MapClass();
    const links = [];
    const root = {name:'', type:'dir'};
    let sensitive = false, format = null;
    function key(path) { return sensitive ? path : lower(path); }
    let entries = 0, bytes = 0, files = 0, directories = 0;
    function checkSignal(entry = null) {
      if (signal?.aborted) {
        const error = new Error('Archive cancelled');
        error.name = 'AbortError';
        error.code = 'ABORT_ERR';
        error.entry = entry;
        throw error;
      }
    }
    function accept(name, type, size, target, mode, caseSensitive, firstFormat) {
      sensitive = caseSensitive;
      if (!entries) format = firstFormat;
      if (++entries > countLimit)
        quota('MAX_ENTRIES', 'Archive quota exceeded', RangeError, 'maxEntries',
              countLimit, entries, 'entries', name, entries, format);
      if (size > fileLimit)
        quota('MAX_FILE_BYTES', 'Archive quota exceeded', RangeError, 'maxFileBytes',
              fileLimit, size, 'declaredBytes', name, entries, format);
      bytes += size;
      if (bytes > sizeLimit)
        quota('MAX_BYTES', 'Archive quota exceeded', RangeError, 'maxBytes',
              sizeLimit, bytes, 'declaredTotal', name, entries, format);
      let index = -1, parent = root;
      do {
        index = indexOf(name, '/', index + 1);
        const path = index < 0 ? name : slice(name, 0, index);
        const id = key(path);
        let node = get(paths, id);
        if (node && node.name !== path)
          reject('ERR_ARCHIVE_CASE_CONFLICT', name, 'Case collision with ' + node.name);
        if (node && (index < 0 ? node.type !== 'parent' || type !== 'dir'
                                : node.type !== 'dir' && node.type !== 'parent'))
          reject('ERR_ARCHIVE_CONFLICT', name, 'Duplicate or conflicting archive path');
        if (!node) {
          if (count(paths) >= limits.maxNodes)
            quota('MAX_NODES', 'Archive tree limit exceeded', RangeError, 'maxNodes',
                  limits.maxNodes, count(paths) + 1, 'nodes', name, entries, format);
          node = {__proto__:null, name:path, parent, type:'parent'};
          set(paths, id, node);
        }
        if (index < 0) node.type = type;
        parent = node;
      } while (index >= 0);
      if (type === 'symlink') {
        parent.target = target;
        parent.entryIndex = entries;
        push(links, parent);
      } else if (type === 'dir') directories++;
      else files++;
      if (onEntry) onEntry({name, type, size, target, mode});
      checkSignal(name);
    }

    // Resolve every prefix before interpreting the following '..'. In
    // particular, a directory link can change the effective parent.
    function follow(link, budget) {
      if (link.visiting)
        reject('ERR_ARCHIVE_LINK_CYCLE', link.name, 'Cyclic archive link');
      if (++budget.used > 32)
        quota('MAX_SYMLINK_EXPANSIONS', 'Archive link expansion limit', RangeError,
              'maxSymlinkExpansions', 32, budget.used, 'symlinkExpansions',
              link.name, link.entryIndex, format);
      link.visiting = true;
      let node = link.parent, offset = 0;
      for (;;) {
        if (node.type === 'file')
          reject('ERR_ARCHIVE_LINK_TARGET', link.name, 'Non-directory in archive link');
        const end = indexOf(link.target, '/', offset);
        const part = end < 0 ? slice(link.target, offset) : slice(link.target, offset, end);
        if (part === '..') {
          if (node === root)
            reject('ERR_ARCHIVE_LINK_ESCAPE', link.name, 'Archive link escapes the root');
          node = node.parent;
        } else if (part !== '.') {
          const path = node === root ? part : node.name + '/' + part;
          node = get(paths, key(path));
          if (!node || node.name !== path)
            reject('ERR_ARCHIVE_LINK_MISSING', link.name, 'Missing archive link target');
          if (node.type === 'symlink') node = follow(node, budget);
        }
        if (end < 0) break;
        offset = end + 1;
      }
      if (node === root)
        reject('ERR_ARCHIVE_LINK_TARGET', link.name, 'Archive root is not an entry');
      link.visiting = false;
      return node;
    }
    function validateLinks() {
      for (let i = 0; i < links.length; ++i) follow(links[i], {used:0});
      checkSignal();
      if (dest !== null) verifyOwner(dest);
    }
    checkSignal();
    let owner, removeOwned;
    function verifyOwner(path, expected = owner) {
      const current = lstatSync(path);
      if (!isDirectory(current) || current.dev !== expected.dev || current.ino !== expected.ino)
        reject('ERR_ARCHIVE_DESTINATION', null, 'Archive destination replaced');
    }
    function destinationFailure(error) {
      if (error.code === 'ERR_QAPLET_LIMIT')
        quota('DESTINATION_LIMIT', 'Archive destination resource limit');
      throw error;
    }
    function createDestination(windows) {
      const parent = windows ? /(^|[\\/])\.\.([\\/]|$)/ : /(^|\/)\.\.(\/|$)/;
      if (test(parent, dest))
        reject('ERR_ARCHIVE_DESTINATION', null, 'Archive destination cannot traverse a parent', TypeError);
      try {
        if (extended) checkParents(dest, windows);
        mkdirSync(dest, {__proto__:null, mode:0o700});
      } catch (error) { destinationFailure(error); }
      // mkdir alone does not establish an identity for recursive cleanup.
      // Leave the path untouched if the first stat fails.
      const original = lstatSync(dest);
      if (!isDirectory(original))
        reject('ERR_ARCHIVE_DESTINATION', null, 'Archive destination replaced');
      try {
        const canonical = realpathSync(dest);
        verifyOwner(canonical, original);
        // Bind the full native identity before any entry callback. A failed
        // lookup or canonicalization never authorizes even partial cleanup.
        removeOwned = cleanup(canonical, original.dev, original.ino);
        owner = original;
        dest = canonical;
        return canonical;
      } catch (error) { destinationFailure(error); }
    }
    function consume(source, size, recorded) {
      if (recorded !== undefined && sha256 !== undefined && sha256 !== recorded)
        reject('ERR_ARCHIVE_DIGEST', null, 'Archive SHA-256 mismatch');
      return walk(source, dest === null ? null : createDestination, allowSymlinks,
                  accept, sha256 ?? recorded, validateLinks, extended, inspect, size, limits,
                  signal === undefined ? null : checkSignal);
    }
    try {
      const actual = typeof input === 'string' ? consume(input, 0) : borrow(input, consume);
      if (sha256 !== undefined && actual !== sha256)
        reject('ERR_ARCHIVE_DIGEST', null, 'Archive SHA-256 mismatch');
      if (dest !== null) verifyOwner(dest);
      if (extended && !inspect) {
        // Parent nodes were inserted first. Check them before looking up a
        // child, so a callback cannot substitute a link for a declared node.
        each(paths, node => {
          const st = lstatSync(dest + '/' + node.name, {__proto__:null, throwIfNoEntry:false});
          if (!st || !(node.type === 'file' ? isFile(st) :
                       node.type === 'symlink' ? isLink(st) : isDirectory(st)))
            reject('ERR_ARCHIVE_OUTPUT', node.name, 'Archive output replaced');
        });
      }
      const report = {entries, bytes, files, directories, links:links.length, sha256:actual};
      if (extended) report.caseSensitive = sensitive;
      if (extended && inspect) {
        // A probe owns no children. Do not retry a failed empty-directory
        // removal through the extraction rollback path.
        owner = undefined;
        removeOwned(0);
      }
      return report;
    } catch (error) {
      if (owner) {
        try {
          verifyOwner(dest);
          removeOwned(inspect ? 0 : limits.maxNodes);
        } catch (cleanupError) {
          try {
            defineProperty(error, 'cleanupError', {__proto__:null, value:cleanupError, configurable:true});
          } catch {
            // Frozen objects and primitives can also be thrown by callbacks.
            const failure = new Error('Archive operation and cleanup failed', {cause:error});
            failure.cleanupError = cleanupError;
            throw failure;
          }
        }
      }
      throw error;
    }
  }
  function inspectSync(archive, options = {}) {
    start();
    return apply(archive, null, options);
  }
  function extractSync(archive, directory, options = {}) {
    start();
    return apply(archive, hostPath(directory), options);
  }
  return {inspectSync, extractSync, configureLimits};
})
