import { shared } from './sync-dep.mjs';
globalThis.interopTrace.push('esm');
Promise.resolve().then(() => globalThis.interopTrace.push('module-job'));
export { shared };
