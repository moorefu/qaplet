// SPDX-License-Identifier: MIT
// Generated preamble supplies the list. Only inspect property descriptors.
import load from './load.cjs';

function shape(value) {
  const names = Object.create(null);
  if (value != null) {
    for (const key of Object.getOwnPropertyNames(value).sort()) {
      const d = Object.getOwnPropertyDescriptor(value, key);
      names[key] = 'value' in d ? typeof d.value : 'accessor';
    }
  }
  return names;
}

function describe(value) {
  const members = Object.create(null);
  const names = shape(value);
  for (const key in names) {
    if (!['function', 'object'].includes(names[key])) continue;
    const item = Object.getOwnPropertyDescriptor(value, key).value;
    const proto = item && Object.getOwnPropertyDescriptor(item, 'prototype');
    members[key] = {own: shape(item), prototype: shape(proto?.value)};
  }
  return {type: typeof value, names, members};
}

function inspect(value) {
  try { return describe(value); }
  catch (e) { return {inspection_error: String(e), code: e?.code}; }
}

const error = e => ({error: String(e), code: e?.code});
for (const id of ids) {
  const result = {id};
  try { result.esm = inspect(await import(id)); } catch (e) { result.esm = error(e); }
  try { result.cjs = inspect(load(id)); } catch (e) { result.cjs = error(e); }
  console.log(JSON.stringify(result));
}
console.log(JSON.stringify({id: 'globalThis', global: inspect(globalThis)}));
