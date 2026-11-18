/// <reference path="./node-buffer.d.ts" />
// Generated from compat/matrix.json; only implemented Node-mode exports.
// This partial module has no default Module constructor.
declare module "module" {
  export const builtinModules: readonly string[];
  export const isBuiltin: (specifier: unknown) => boolean;
}
declare module "node:module" {
  export const builtinModules: readonly string[];
  export const isBuiltin: (specifier: unknown) => boolean;
}
