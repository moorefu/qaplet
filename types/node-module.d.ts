/// <reference path="./node-timers.d.ts" />
/// <reference path="./node-performance.d.ts" />
/// <reference path="./node-checkpoints.d.ts" />
/// <reference path="./node-buffer.d.ts" />
/// <reference path="./node-path.d.ts" />
/// <reference path="./node-url.d.ts" />
/// <reference path="./node-fs.d.ts" />
// Generated from compat/matrix.json; only implemented Node-mode exports.
/// <reference path="./cjs-types.d.ts" />
// This partial module has no default Module constructor.
declare module "module" {
  export const builtinModules: readonly string[];
  export const isBuiltin: (specifier: unknown) => boolean;
  export const createRequire: (filename: string | import("node:url").URL) => QapletCommonJSRequire;
  export const syncBuiltinESMExports: () => void;
}
declare module "node:module" {
  export const builtinModules: readonly string[];
  export const isBuiltin: (specifier: unknown) => boolean;
  export const createRequire: (filename: string | import("node:url").URL) => QapletCommonJSRequire;
  export const syncBuiltinESMExports: () => void;
}
