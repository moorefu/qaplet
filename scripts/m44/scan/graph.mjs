// SPDX-License-Identifier: MIT
// Use only the pinned oracle's parser and resolver. Never evaluate package code here.
import {createRequire, isBuiltin} from 'node:module';
import {readFileSync, statSync} from 'node:fs';
import {relative, resolve, sep} from 'node:path';
import {fileURLToPath, pathToFileURL} from 'node:url';
const {parse, version} = createRequire(import.meta.url)('internal/deps/acorn/acorn/dist/acorn');
const globals = new Set(('process Buffer fetch Request Response Headers FormData Blob File URL URLSearchParams ' +
  'Event EventTarget MessageEvent ErrorEvent AbortSignal AbortController WebSocket TextEncoder TextDecoder ' +
  'ReadableStream WritableStream TransformStream queueMicrotask setImmediate clearImmediate structuredClone ' +
  'performance crypto navigator atob btoa').split(' '));
const root = process.cwd();
const queue = new Set(['main.mjs']);
const files = {};
const read = path => readFileSync(path, 'utf8');

function target(file, spec, mode) {
  if (isBuiltin(spec)) return {builtin: spec.startsWith('node:') ? spec : 'node:' + spec};
  if (spec.endsWith('.node')) return {native: spec};
  try {
    const parent = pathToFileURL(resolve(file));
    const path = mode === 'cjs' ? createRequire(parent).resolve(spec)
      : fileURLToPath(import.meta.resolve(spec, parent.href));
    const local = relative(root, path).split(sep).join('/');
    if (!local.startsWith('node_modules/') && local !== 'main.mjs') return {unknown: 'outside closure'};
    if (local.endsWith('.node')) return {native: local};
    if (!statSync(path).isFile()) return {unknown: 'non-file'};
    return {file: local};
  } catch (e) {
    return {unknown: e.code || String(e)};
  }
}

function walk(node, visit, parent) {
  if (!node?.type) return;
  visit(node, parent);
  for (const part of Object.values(node)) {
    if (Array.isArray(part)) part.forEach(child => walk(child, visit, node));
    else if (part?.type) walk(part, visit, node);
  }
}

function analyze(file) {
  if (file.endsWith('.json')) return {format: 'json'};
  if (!/\.[cm]?js$/.test(file)) return {unknown: 'unparsed file type'};
  const text = read(file);
  let tree;
  for (const sourceType of ['module', 'script']) {
    try {
      tree = parse(text, {sourceType, ecmaVersion: 'latest', locations: true,
        allowReturnOutsideFunction: sourceType === 'script'});
      break;
    } catch (e) {
      if (sourceType === 'script') return {unknown: String(e)};
    }
  }
  const imports = [], uses = [], unknown = [];
  const bindings = new Map(), seen = new Set();
  const line = node => node.loc.start.line;
  const field = node => (node.computed ? node.property.value : node.property.name);
  function use(ref, node) {
    if (!ref) return;
    const [id, mode, ...path] = ref;
    const key = JSON.stringify(ref);
    if (!seen.has(key)) uses.push({id, mode, path, line: line(node)});
    seen.add(key);
    return ref;
  }
  function edge(node, source, mode, dynamic = false) {
    const spec = source?.value;
    const entry = {line: line(node), mode, spec, dynamic};
    if (typeof spec !== 'string') {
      imports.push({...entry, unknown: 'computed request', expression: text.slice(node.start, Math.min(node.end, node.start + 100))});
      return;
    }
    const dest = target(file, spec, mode);
    imports.push({...entry, ...dest});
    if (dest.file) queue.add(dest.file);
    if (dest.builtin) return use([spec, mode], node);
  }
  const refs = new Map(), local = new Set();
  // Bindings are file-wide. A shadowed name cannot reliably identify a builtin.
  const ambiguous = new Map(), collisions = new Map();
  // Only top-level declarations can establish aliases in the file-wide map.
  const isGlobalName = name => globals.has(name) || name === 'globalThis';
  const top = new Set(tree.body.flatMap(statement => {
    const declaration = statement.declaration ?? statement;
    return declaration.type === 'VariableDeclaration' ? declaration.declarations : [];
  }));
  function declare(pattern, uncertain = false) {
    if (pattern?.type === 'Identifier') {
      if (uncertain || local.has(pattern.name)) ambiguous.set(pattern.name, line(pattern));
      if (isGlobalName(pattern.name))
        collisions.set(pattern.name, line(pattern));
      local.add(pattern.name);
    }
    if (pattern?.type === 'RestElement') declare(pattern.argument, uncertain);
    if (pattern?.type === 'ObjectPattern') pattern.properties.forEach(p => declare(p.value ?? p, uncertain));
    if (pattern?.type === 'ArrayPattern') pattern.elements.forEach(p => declare(p, uncertain));
    if (pattern?.type === 'AssignmentPattern') declare(pattern.left, uncertain);
  }
  function lookup(node) {
    if (refs.has(node)) return refs.get(node);
    if (node?.type === 'Identifier') {
      if (ambiguous.has(node.name)) return;
      if (bindings.has(node.name)) return bindings.get(node.name);
      if (local.has(node.name)) return;
      if (node.name === 'globalThis') return ['globalThis', 'global'];
      if (globals.has(node.name)) return ['globalThis', 'global', node.name];
    }
    if (node?.type === 'MemberExpression') {
      const base = lookup(node.object), name = field(node);
      if (base && typeof name === 'string') return [...base, name];
    }
    if (['ChainExpression', 'AwaitExpression'].includes(node?.type))
      return lookup(node.expression ?? node.argument);
  }
  walk(tree, node => {
    declare(node.id, node.type === 'VariableDeclarator' && !top.has(node));
    if (node.type === 'AssignmentExpression') declare(node.left, true);
    if (node.type === 'UpdateExpression') declare(node.argument, true);
    if (node.type === 'ForOfStatement' || node.type === 'ForInStatement') declare(node.left, true);
    if (node.type === 'CatchClause') declare(node.param);
    node.params?.forEach(p => declare(p));
    if (node.type === 'ImportDeclaration') node.specifiers.forEach(spec => declare(spec.local));
  });
  // Complete the conservative declaration pass before attributing any CJS edges.
  walk(tree, node => {
    if (['ImportDeclaration', 'ExportNamedDeclaration', 'ExportAllDeclaration'].includes(node.type) && node.source) {
      const ref = edge(node, node.source, 'esm');
      if (!ref) return;
      for (const spec of node.specifiers ?? []) {
        const name = spec.type === 'ImportDefaultSpecifier' ? 'default' : spec.imported?.name;
        const binding = name ? use([...ref, name], spec) : ref;
        if (node.type === 'ImportDeclaration') bindings.set(spec.local.name, binding);
        else if (spec.local) use([...ref, spec.local.name], spec);
      }
    } else if (node.type === 'ImportExpression') {
      refs.set(node, edge(node, node.source, 'esm', true));
    } else if (node.type === 'CallExpression') {
      if (node.callee.name === 'require') {
        if (local.has('require')) unknown.push({line: line(node), expression: 'shadowed require'});
        else refs.set(node, edge(node, node.arguments[0], 'cjs'));
      } else if (node.callee.name === 'eval' || ['dlopen', 'binding', 'require'].includes(node.callee.property?.name))
        unknown.push({line: line(node), expression: text.slice(node.start, Math.min(node.end, node.start + 80))});
    }
  });
  walk(tree, (node, parent) => {
    if (node.type === 'VariableDeclarator') {
      const ref = lookup(node.init);
      if (!ref) return;
      if (node.id.name) bindings.set(node.id.name, ref);
      for (const p of node.id.properties ?? []) {
        const name = p.key?.type === 'Literal' ? p.key.value : !p.computed ? p.key?.name : undefined;
        if (typeof name === 'string' && p.value?.name) bindings.set(p.value.name, use([...ref, name], p));
        else unknown.push({line: line(p), expression: 'computed or rest pattern'});
      }
    }
    if (node.type === 'MemberExpression') {
      const base = lookup(node.object);
      if (!base) return;
      if (typeof field(node) !== 'string') unknown.push({line: line(node), expression: 'computed member'});
      else use(lookup(node), node);
    }
    if (['CallExpression', 'NewExpression'].includes(node.type)) use(lookup(node.callee), node);
    if (node.type === 'Identifier' && globals.has(node.name) && !bindings.has(node.name) &&
        !(parent?.property === node && !parent.computed) &&
        !(parent?.key === node && !parent.computed && !parent.shorthand))
      use(lookup(node), node);
  });
  for (const [name, line] of collisions) {
    if (!bindings.has(name)) ambiguous.set(name, line);
  }
  for (const [name, line] of ambiguous) {
    if (bindings.has(name) || isGlobalName(name))
      unknown.push({line, expression: 'ambiguous binding: ' + name});
  }
  return {imports, uses, unknown};
}

for (const file of queue) files[file] = analyze(file);
const entries = {};
for (const name of Object.keys(JSON.parse(read('package.json')).dependencies)) {
  entries[name] = {import: target('main.mjs', name, 'esm'), require: target('main.mjs', name, 'cjs')};
}
console.log(JSON.stringify({acorn: version, entries, files}));
