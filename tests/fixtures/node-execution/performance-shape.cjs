/* SPDX-License-Identifier: MIT */
const original = require('node:perf_hooks').performance;
const globalDescriptor = Object.getOwnPropertyDescriptor(globalThis, 'performance');
if (typeof globalDescriptor.get !== 'function' || typeof globalDescriptor.set !== 'function' ||
    !globalDescriptor.enumerable || !globalDescriptor.configurable || 'value' in globalDescriptor) throw new Error('global accessor');
const replacement = {};
globalDescriptor.set.call({}, replacement);
if (performance !== replacement || globalDescriptor.get.call(null) !== replacement || require('node:perf_hooks').performance !== original) throw new Error('global setter closure');
globalDescriptor.set.call(null, undefined);
if (globalDescriptor.get() !== undefined) throw new Error('global undefined replacement');
globalDescriptor.set(original);
if (performance !== original || Object.getOwnPropertyDescriptor(globalThis, 'performance').get !== globalDescriptor.get) throw new Error('global restore');
const descriptor = Object.getOwnPropertyDescriptor(Object.getPrototypeOf(original), 'now');
if (Object.hasOwn(original, 'now') || !descriptor.writable || !descriptor.enumerable || !descriptor.configurable || descriptor.value !== original.now) throw new Error('now descriptor');
if (original.now.name !== 'now' || original.now.length !== 0 || Object.prototype.toString.call(original) !== '[object Performance]') throw new Error('now shape');
let gets = 0, descriptors = 0;
const proxy = new Proxy(original, {
  get() { gets++; throw new Error('forbidden value getter'); },
  getOwnPropertyDescriptor(target, key) { descriptors++; return Reflect.getOwnPropertyDescriptor(target, key); }
});
if (!Number.isFinite(original.now.call(proxy)) || gets !== 0 || descriptors !== 1) throw new Error('proxy receiver');
const sentinel = {};
try { original.now.call(new Proxy(original, {getOwnPropertyDescriptor() { throw sentinel; }})); throw new Error('missing descriptor throw'); }
catch (error) { if (error !== sentinel) throw new Error('descriptor throw identity'); }
const brand = Object.getOwnPropertySymbols(original).find(symbol => symbol.description === 'performance');
if (!brand) throw new Error('missing brand');
const branded = {};
Object.defineProperty(branded, brand, {get() { gets++; throw new Error('forbidden brand value'); }});
if (!Number.isFinite(original.now.call(branded)) || gets !== 0) throw new Error('own brand descriptor validation');
const callable = function () {};
Object.defineProperty(callable, brand, {value: true});
let rejected;
try { original.now.call(callable); } catch (error) { rejected = error; }
if (!(rejected instanceof TypeError) || rejected.code !== 'ERR_INVALID_THIS') throw new Error('callable brand receiver');
