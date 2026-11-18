// Generated from compat/matrix.json; Node-selected CommonJS files.
// No package resolver, ESM bridge or Module constructor is declared.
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
interface QapletCommonJSRequire {
  (specifier: string): unknown;
  cache: Record<string, QapletCommonJSModule | undefined>;
  main: QapletCommonJSModule;
}
declare var require: QapletCommonJSRequire;
declare var module: QapletCommonJSModule;
declare var exports: unknown;
declare var __filename: string;
declare var __dirname: string;
