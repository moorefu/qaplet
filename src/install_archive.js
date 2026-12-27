// SPDX-License-Identifier: MIT
((walk, fs) => {
  const {mkdirSync, rmSync, lstatSync, realpathSync} = fs;
  const {Error, RangeError, TypeError} = globalThis;
  const {hasOwn} = Object;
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
  function limit(value, ceiling) {
    if (value === undefined) return ceiling;
    if (!isSafeInteger(value) || value < 0 || value > ceiling)
      reject('ERR_ARCHIVE_LIMIT', null, 'Invalid archive limit', RangeError);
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
    hostPath(input);
    if ((dest !== null || sha256 !== undefined) &&
        (typeof sha256 !== 'string' || !test(/^[a-f0-9]{64}$/, sha256)))
      reject('ERR_ARCHIVE_DIGEST', null, 'Expected a trusted SHA-256 digest', TypeError);
    if (typeof allowSymlinks !== 'boolean' ||
        (onEntry !== undefined && typeof onEntry !== 'function'))
      throw new TypeError('Invalid archive options');
    const countLimit = limit(maxEntries, 12000);
    const sizeLimit = limit(maxBytes, 256 * 1024 * 1024);
    const fileLimit = limit(maxFileBytes, 64 * 1024 * 1024);
    const paths = new MapClass();
    const links = [];
    const root = {name:'', type:'dir'};
    let sensitive = false;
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
    function accept(name, type, size, target, mode, caseSensitive) {
      sensitive = caseSensitive;
      if (++entries > countLimit || size > fileLimit || (bytes += size) > sizeLimit)
        reject('ERR_ARCHIVE_LIMIT', name, 'Archive quota exceeded', RangeError);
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
          if (count(paths) >= 12000)
            reject('ERR_ARCHIVE_LIMIT', name, 'Archive tree limit exceeded', RangeError);
          node = {__proto__:null, name:path, parent, type:'parent'};
          set(paths, id, node);
        }
        if (index < 0) node.type = type;
        parent = node;
      } while (index >= 0);
      if (type === 'symlink') {
        parent.target = target;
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
        reject('ERR_ARCHIVE_LIMIT', link.name, 'Archive link expansion limit', RangeError);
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
    let owner;
    function verifyOwner(path) {
      const current = lstatSync(path);
      if (!isDirectory(current) || current.dev !== owner.dev || current.ino !== owner.ino)
        reject('ERR_ARCHIVE_DESTINATION', null, 'Archive destination replaced');
    }
    // Opening and authenticating the input first leaves at least its slot
    // available to remove a new, empty directory after a quota refusal.
    let created = false;
    function createDestination(windows) {
      const parent = windows ? /(^|[\\/])\.\.([\\/]|$)/ : /(^|\/)\.\.(\/|$)/;
      if (test(parent, dest))
        reject('ERR_ARCHIVE_DESTINATION', null, 'Archive destination cannot traverse a parent', TypeError);
      try {
        if (extended) checkParents(dest, windows);
        mkdirSync(dest, {__proto__:null, mode:0o700});
        created = true;
        owner = lstatSync(dest);
        const canonical = realpathSync(dest);
        verifyOwner(canonical);
        dest = canonical;
        return canonical;
      } catch (error) {
        if (error.code === 'ERR_QAPLET_LIMIT')
          reject('ERR_ARCHIVE_LIMIT', null, 'Archive destination resource limit');
        throw error;
      }
    }
    try {
      const actual = walk(input, dest === null ? null : createDestination, allowSymlinks,
                          accept, sha256, validateLinks, extended, inspect);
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
      if (extended && inspect) rmSync(dest, {__proto__:null, recursive:true});
      return report;
    } catch (error) {
      if (created) {
        // Before the very first stat there has been no callback.
        if (owner) verifyOwner(dest);
        rmSync(dest, {__proto__:null, recursive:true});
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
