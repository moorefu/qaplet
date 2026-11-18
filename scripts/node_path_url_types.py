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
