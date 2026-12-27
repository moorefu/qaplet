# SPDX-License-Identifier: MIT
"""The concrete selected Path/URL provider shapes used by the matrix guard."""
PATH={
 'basename':('function','(path: string, suffix?: string) => string'),
 'dirname':('function','(path: string) => string'),
 'extname':('function','(path: string) => string'),
 'format':('function','(pathObject: FormatInputPathObject) => string'),
 'parse':('function','(path: string) => ParsedPath'),
 'isAbsolute':('function','(path: string) => boolean'),
 'join':('function','(...paths: string[]) => string'),
 'normalize':('function','(path: string) => string'),
 'relative':('function','(from: string, to: string) => string'),
 'resolve':('function','(...paths: string[]) => string'),
 'toNamespacedPath':('function','(path: string) => string'),
 'sep':('string','string'),'delimiter':('string','string'),
 'posix':('object','Path'),'win32':('object','Path'),'default':('object','Path')}
IMPLEMENTED={(module,k):v for module in ('node:path','node:path/posix','node:path/win32') for k,v in PATH.items()}
URL_FIELDS={key:('string','string') for key in ('href','origin','protocol','username','password','host','hostname','port','pathname','search','hash')}
URL_FIELDS.update({'searchParams':('object','URLSearchParams'),'toString':('function','() => string'),'toJSON':('function','() => string')})
PARAM_FIELDS={'size':('number','number'),'append':('function','(name: string, value: string) => void'),'delete':('function','(name: string, value?: string) => void'),'get':('function','(name: string) => string | null'),'getAll':('function','(name: string) => string[]'),'has':('function','(name: string, value?: string) => boolean'),'set':('function','(name: string, value: string) => void'),'sort':('function','() => void'),'toString':('function','() => string'),'entries':('function','() => IterableIterator<[string, string]>'),'keys':('function','() => IterableIterator<string>'),'values':('function','() => IterableIterator<string>'),'forEach':('function','(callback: (value: string, key: string, parent: URLSearchParams) => void, thisArg?: unknown) => void')}
URL_EXPORTS={'URL':('function','URLConstructor'),'URLSearchParams':('function','URLSearchParamsConstructor'),'default':('object','URLModule')}
PARAM_FIELDS['[Symbol.iterator]']=('function','() => IterableIterator<[string, string]>')
URL_EXPORTS.update({'fileURLToPath':('function','(url: string | URL, options?: { windows?: boolean }) => string'),'pathToFileURL':('function','(path: string, options?: { windows?: boolean }) => URL'),'parse':('function','(url: string, parseQueryString?: boolean, slashesDenoteHost?: boolean) => LegacyUrl')})
URL_EXPORTS['format']=('function','(url: string | URL | UrlFormatInput) => string')
IMPLEMENTED.update({('node:url',k):v for k,v in URL_EXPORTS.items()})
IMPLEMENTED.update({('global',k):v for k,v in URL_EXPORTS.items() if k in ('URL','URLSearchParams')})
IMPLEMENTED.update({('node:url',ctor+'.prototype.'+k):v for ctor,fields in [('URL',URL_FIELDS),('URLSearchParams',PARAM_FIELDS)] for k,v in fields.items()})

def declarations(matrix):
    lines=['// Generated from compat/matrix.json; implemented Path members only.',
      'declare module "node:path" {',
      '  export interface ParsedPath { root: string; dir: string; base: string; ext: string; name: string; }',
      '  export interface FormatInputPathObject { root?: string; dir?: string; base?: string; ext?: string; name?: string; }',
      '  export interface Path {']
    for key,(shape,declaration) in PATH.items():
        if key!='default':lines.append('    '+key+': '+declaration+';')
    lines+=['  }']
    for e in matrix['entries']:
        if e['module']=='node:path' and e['declaration']:
            lines.append('  const _default: Path;\n  export default _default;' if e['path']=='default' else '  export const '+e['path']+': '+e['declaration']+';')
    lines+=['}', 'declare module "path" { export * from "node:path"; export { default } from "node:path"; }']
    for flavor in ('posix','win32'):
        lines += ['declare module "node:path/'+flavor+'" { export * from "node:path"; export { default } from "node:path"; }',
                  'declare module "path/'+flavor+'" { export * from "node:path/'+flavor+'"; export { default } from "node:path/'+flavor+'"; }']
    return '\n'.join(lines)+'\n'

def url_declarations():
    lines=['// Generated from compat/matrix.json; selected WHATWG URL surface.', 'declare module "node:url" {',
      '  export interface URL {']
    for k,(_,decl) in URL_FIELDS.items():lines.append('    '+('readonly ' if k in ('origin','searchParams') else '')+k+': '+decl+';')
    lines+=['  }','  export interface URLSearchParams extends Iterable<[string, string]> {']
    for k,(_,decl) in PARAM_FIELDS.items():lines.append('    '+('readonly ' if k=='size' else '')+k+': '+decl+';')
    lines+=['  }','  export interface URLConstructor { new(input: string | URL, base?: string | URL): URL; readonly prototype: URL; }',
      '  export interface URLSearchParamsConstructor { new(init?: string | Record<string, string> | Iterable<readonly [string, string]> | URLSearchParams): URLSearchParams; readonly prototype: URLSearchParams; }',
      '  export interface LegacyUrl { protocol: string | null; slashes: boolean | null; auth: string | null; host: string | null; port: string | null; hostname: string | null; hash: string | null; search: string | null; query: string | null; pathname: string | null; path: string | null; href: string; }',
      '  export type UrlFormatInput = Partial<Omit<LegacyUrl, "port">> & { port?: number | string | null };',
      '  export interface URLModule { URL: URLConstructor; URLSearchParams: URLSearchParamsConstructor; fileURLToPath: typeof fileURLToPath; pathToFileURL: typeof pathToFileURL; parse: typeof parse; format: typeof format; }',
      '  export const URL: URLConstructor;','  export const URLSearchParams: URLSearchParamsConstructor;',
      '  export const fileURLToPath: (url: string | URL, options?: { windows?: boolean }) => string;',
      '  export const pathToFileURL: (path: string, options?: { windows?: boolean }) => URL;',
      '  export const format: '+URL_EXPORTS['format'][1]+';',
      '  export const parse: (url: string, parseQueryString?: boolean, slashesDenoteHost?: boolean) => LegacyUrl;',
      '  const _default: URLModule;','  export default _default;','}',
      'declare module "url" { export * from "node:url"; export { default } from "node:url"; }',
      'declare var URL: import("node:url").URLConstructor;','declare var URLSearchParams: import("node:url").URLSearchParamsConstructor;']
    return '\n'.join(lines)+'\n'
