// Generated from compat/matrix.json; Node-selected CommonJS files.
// Package resolution and fixed conditions; no ESM bridge or Module constructor.
interface QapletCommonJSModule {
  exports: unknown;
  id?: string;
  filename?: string;
  path?: string;
  loaded?: boolean;
  parent?: QapletCommonJSModule | null;
  children?: QapletCommonJSModule[];
  require?: (specifier: string) => unknown;
}
interface QapletRequireResolveOptions {
  paths?: string[];
}
interface QapletCommonJSRequire {
  (specifier: string): unknown;
  resolve: ((specifier: string, options?: QapletRequireResolveOptions) => string) & { paths: (specifier: string) => string[] | null };
  cache: Record<string, QapletCommonJSModule | undefined>;
  main: QapletCommonJSModule | undefined;
}
declare var require: QapletCommonJSRequire;
declare var module: QapletCommonJSModule;
declare var exports: unknown;
declare var __filename: string;
declare var __dirname: string;
