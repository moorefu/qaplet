// Generated from compat/matrix.json; selected WHATWG URL surface.
declare module "node:url" {
  export interface URL {
    href: string;
    readonly origin: string;
    protocol: string;
    username: string;
    password: string;
    host: string;
    hostname: string;
    port: string;
    pathname: string;
    search: string;
    hash: string;
    readonly searchParams: URLSearchParams;
    toString: () => string;
    toJSON: () => string;
  }
  export interface URLSearchParams extends Iterable<[string, string]> {
    readonly size: number;
    append: (name: string, value: string) => void;
    delete: (name: string, value?: string) => void;
    get: (name: string) => string | null;
    getAll: (name: string) => string[];
    has: (name: string, value?: string) => boolean;
    set: (name: string, value: string) => void;
    sort: () => void;
    toString: () => string;
    entries: () => IterableIterator<[string, string]>;
    keys: () => IterableIterator<string>;
    values: () => IterableIterator<string>;
    forEach: (callback: (value: string, key: string, parent: URLSearchParams) => void, thisArg?: unknown) => void;
    [Symbol.iterator]: () => IterableIterator<[string, string]>;
  }
  export interface URLConstructor { new(input: string | URL, base?: string | URL): URL; readonly prototype: URL; }
  export interface URLSearchParamsConstructor { new(init?: string | Record<string, string> | Iterable<readonly [string, string]> | URLSearchParams): URLSearchParams; readonly prototype: URLSearchParams; }
  export interface LegacyUrl { protocol: string | null; slashes: boolean | null; auth: string | null; host: string | null; port: string | null; hostname: string | null; hash: string | null; search: string | null; query: string | null; pathname: string | null; path: string | null; href: string; }
  export type UrlFormatInput = Partial<Omit<LegacyUrl, "port">> & { port?: number | string | null };
  export interface URLModule { URL: URLConstructor; URLSearchParams: URLSearchParamsConstructor; fileURLToPath: typeof fileURLToPath; pathToFileURL: typeof pathToFileURL; parse: typeof parse; format: typeof format; }
  export const URL: URLConstructor;
  export const URLSearchParams: URLSearchParamsConstructor;
  export const fileURLToPath: (url: string | URL, options?: { windows?: boolean }) => string;
  export const pathToFileURL: (path: string, options?: { windows?: boolean }) => URL;
  export const format: (url: string | URL | UrlFormatInput) => string;
  export const parse: (url: string, parseQueryString?: boolean, slashesDenoteHost?: boolean) => LegacyUrl;
  const _default: URLModule;
  export default _default;
}
declare module "url" { export * from "node:url"; export { default } from "node:url"; }
declare var URL: import("node:url").URLConstructor;
declare var URLSearchParams: import("node:url").URLSearchParamsConstructor;
