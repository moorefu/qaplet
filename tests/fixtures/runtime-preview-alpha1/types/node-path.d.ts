// Generated from compat/matrix.json; implemented Path members only.
declare module "node:path" {
  export interface ParsedPath { root: string; dir: string; base: string; ext: string; name: string; }
  export interface FormatInputPathObject { root?: string; dir?: string; base?: string; ext?: string; name?: string; }
  export interface Path {
    basename: (path: string, suffix?: string) => string;
    dirname: (path: string) => string;
    extname: (path: string) => string;
    format: (pathObject: FormatInputPathObject) => string;
    parse: (path: string) => ParsedPath;
    isAbsolute: (path: string) => boolean;
    join: (...paths: string[]) => string;
    normalize: (path: string) => string;
    relative: (from: string, to: string) => string;
    resolve: (...paths: string[]) => string;
    toNamespacedPath: (path: string) => string;
    sep: string;
    delimiter: string;
    posix: Path;
    win32: Path;
  }
  export const basename: (path: string, suffix?: string) => string;
  export const dirname: (path: string) => string;
  export const extname: (path: string) => string;
  export const format: (pathObject: FormatInputPathObject) => string;
  export const parse: (path: string) => ParsedPath;
  export const isAbsolute: (path: string) => boolean;
  export const join: (...paths: string[]) => string;
  export const normalize: (path: string) => string;
  export const relative: (from: string, to: string) => string;
  export const resolve: (...paths: string[]) => string;
  export const toNamespacedPath: (path: string) => string;
  export const sep: string;
  export const delimiter: string;
  export const posix: Path;
  export const win32: Path;
  const _default: Path;
  export default _default;
}
declare module "path" { export * from "node:path"; export { default } from "node:path"; }
declare module "node:path/posix" { export * from "node:path"; export { default } from "node:path"; }
declare module "path/posix" { export * from "node:path/posix"; export { default } from "node:path/posix"; }
declare module "node:path/win32" { export * from "node:path"; export { default } from "node:path"; }
declare module "path/win32" { export * from "node:path/win32"; export { default } from "node:path/win32"; }
