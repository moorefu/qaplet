#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Checked type surface of the declared util and global console subset."""

UTIL = {
    'styleText': '(format: string | readonly string[], text: string, options?: StyleTextOptions) => string',
    'stripVTControlCharacters': '(text: string) => string',
    'format': '(...args: unknown[]) => string',
    'inspect': '((value: unknown, options?: InspectOptions | boolean, depth?: number | null, colors?: boolean) => string) & InspectProperties',
    'inherits': '(constructor: Function, superConstructor: Function) => void',
    'promisify': '(<This, Args extends unknown[], Result>(original: (this: This, ...args: [...Args, (error: any, value: Result) => void]) => unknown) => (this: This, ...args: Args) => Promise<Result>) & PromisifyProperties',
    'callbackify': '<This, Args extends unknown[], Result>(original: (this: This, ...args: Args) => Promise<Result>) => (this: This, ...args: [...Args, (this: This, error: any, value: Result) => void]) => void',
}
STYLE = {'validateStream': 'boolean', 'stream': 'import("node:stream").Stream'}
INSPECT = {
    'showHidden': 'boolean', 'depth': 'number | null', 'colors': 'boolean', 'customInspect': 'boolean',
    'maxArrayLength': 'number | null', 'maxStringLength': 'number | null', 'breakLength': 'number',
    'compact': 'boolean | number', 'sorted': 'boolean | ((left: string, right: string) => number)',
    'getters': 'boolean | "get" | "set"', 'numericSeparator': 'boolean',
}
CONSOLE = {name: '(...args: unknown[]) => void' for name in ('log', 'info', 'debug', 'warn', 'error')}
IMPLEMENTED = {
    ('node:util', 'default'): ('object', 'Util'),
    ('global', 'console'): ('object', 'QapletConsole'),
    ('node:util', 'inspect.custom'): ('symbol', 'unique symbol'),
    ('node:util', 'inspect.colors'): ('object', 'Record<string, [number, number]>'),
    ('node:util', 'inspect.styles'): ('object', 'Record<string, string>'),
    ('node:util', 'inspect.defaultOptions'): ('object', 'InspectOptions'),
    ('node:util', 'promisify.custom'): ('symbol', 'unique symbol'),
}
IMPLEMENTED.update({('node:util', name): ('function', signature) for name, signature in UTIL.items()})
IMPLEMENTED.update({('global', 'console.' + name): ('function', signature) for name, signature in CONSOLE.items()})
for interface, options in [('StyleTextOptions', STYLE), ('InspectOptions', INSPECT)]:
    IMPLEMENTED.update({('node:util', interface + '.' + name): ('profile', signature)
                        for name, signature in options.items()})


def declarations(matrix):
    signatures = {(entry['module'], entry['path']): entry['declaration'] for entry in matrix['entries']
                  if entry['declaration']}
    lines = ['/// <reference path="./node-stream.d.ts" />',
             '// Generated from compat/matrix.json.']
    lines.append('declare module "node:util" {')
    for interface, names in [('StyleTextOptions', STYLE), ('InspectOptions', INSPECT)]:
        lines.append('  export interface ' + interface + ' {')
        for name in names:
            lines.append('    ' + name + '?: ' + signatures['node:util', interface + '.' + name] + ';')
        lines.append('  }')
    for interface, prefix, names in [
        ('InspectProperties', 'inspect.', ('custom', 'colors', 'styles', 'defaultOptions')),
        ('PromisifyProperties', 'promisify.', ('custom',)),
    ]:
        lines.append('  interface ' + interface + ' {')
        for name in names:
            attribute = 'readonly ' if name == 'custom' else ''
            lines.append('    ' + attribute + name + ': ' + signatures['node:util', prefix + name] + ';')
        lines.append('  }')
    for name in UTIL:
        lines.append('  export const ' + name + ': ' + signatures['node:util', name] + ';')
    lines.append('  export interface ' + signatures['node:util', 'default'] + ' {')
    for name in UTIL:
        lines.append('    ' + name + ': typeof ' + name + ';')
    lines.extend(['  }', '  const util: Util;', '  export default util;', '}',
                  'declare module "util" { export * from "node:util"; export {default} from "node:util"; }',
                  'interface ' + signatures['global', 'console'] + ' {'])
    for method in CONSOLE:
        lines.append('  ' + method + ': ' + signatures['global', 'console.' + method] + ';')
    lines.extend(['}', 'declare var console: QapletConsole;'])
    return '\n'.join(lines) + '\n'
