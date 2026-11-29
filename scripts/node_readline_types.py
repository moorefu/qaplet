# SPDX-License-Identifier: MIT
"""Type declarations for the exposed non-terminal readline interface."""

MODULE = 'node:readline'
PROMISES = 'node:readline/promises'
QUESTION_OPTIONS = '{signal?: AbortSignal}'
METHODS = {
    'close': '() => void',
    'pause': '() => this | undefined',
    'resume': '() => this | undefined',
    'write': '(data?: string | Uint8Array) => void',
    'getPrompt': '() => string',
    'setPrompt': '(prompt: string) => void',
    'prompt': '() => void',
    'clearLine': '() => void',
}
SIGNATURES = {
    'default': ('object', 'ReadlineModule'),
    'Interface': ('function', 'InterfaceConstructor'),
    'createInterface': ('function', 'CreateInterface'),
    **{'Interface.prototype.' + method: ('function', signature) for method, signature in METHODS.items()},
    'Interface.prototype.question': ('function', 'CallbackQuestion'),
    'InterfaceOptions.terminal': ('boolean', 'false'),
    'InterfaceOptions.crlfDelay': ('number', 'number'),
    'InterfaceOptions.prompt': ('string', 'string'),
    'InterfaceOptions.signal': ('object', 'AbortSignal'),
    'InterfaceOptions.escapeCodeTimeout': ('number', 'number'),
    'InterfaceOptions.tabSize': ('number', 'number'),
    'InterfaceOptions.history': ('array', 'string[]'),
    'InterfaceOptions.historySize': ('number', 'number'),
    'InterfaceOptions.removeHistoryDuplicates': ('boolean', 'boolean'),
    'InterfaceOptions.completer': ('function', '(...args: any[]) => unknown'),
}
IMPLEMENTED = {(MODULE, key): value for key, value in SIGNATURES.items()}
IMPLEMENTED[MODULE, 'promises'] = ('object', 'import("node:readline/promises").ReadlineModule')
IMPLEMENTED.update({(PROMISES, key): value for key, value in SIGNATURES.items() if not key.startswith('InterfaceOptions.')})
IMPLEMENTED[PROMISES, 'Interface.prototype.question'] = ('function', '(query: string, options?: QuestionOptions) => Promise<string>')


def declarations(matrix):
    lines = ['/// <reference path="./node-stream.d.ts" />',
             '/// <reference path="./node-abort.d.ts" />',
             '// Generated from compat/matrix.json; non-terminal readline.']
    for module in (MODULE, PROMISES):
        lines += module_declaration(module, matrix)
    return '\n'.join(lines) + '\n'


def module_declaration(module, matrix):
    entries = {e['path']: e['declaration'] for e in matrix['entries'] if e['module'] == module}
    lines = [
        f'declare module "{module}" {{',
        '  import {EventEmitter} from "node:events";',
        '  import type {Readable, Writable} from "node:stream";',
        f'  export type QuestionOptions = {QUESTION_OPTIONS};',
    ]
    if module == MODULE:
        lines += [
            '  export interface InterfaceOptions {',
            '    input: Readable;',
            '    output?: Writable | null;',
        ]
        for key in SIGNATURES:
            if key.startswith('InterfaceOptions.'):
                lines.append(f'    {key.split(".")[-1]}?: {entries[key]};')
        lines += [
            '  }',
            '  interface CallbackQuestion {',
            '    (query: string, callback: (answer: string) => void): void;',
            '    (query: string, options: QuestionOptions, callback: (answer: string) => void): void;',
            '  }',
        ]
    else:
        lines.append('  import type {InterfaceOptions} from "node:readline";')
    lines += [
        '  export interface Interface extends EventEmitter {',
        '    input: Readable;',
        '    output: Writable | undefined | null;',
        '    terminal: false;',
        '    line: string;',
        '    cursor?: number;',
        '    closed?: boolean;',
        '    paused?: boolean;',
        '    crlfDelay: number;',
        '    escapeCodeTimeout: number;',
        '    tabSize: number;',
        '    history: string[];',
        '    historySize: number;',
    ]
    for method in METHODS:
        args, result = entries['Interface.prototype.' + method].split(' => ', 1)
        lines.append(f'    {method}{args}: {result};')
    lines.append(f'    question: {entries["Interface.prototype.question"]};')
    construct = [
        '(options: InterfaceOptions): Interface;',
        '(input: Readable, output?: Writable | null, completer?: InterfaceOptions["completer"], terminal?: false): Interface;',
    ]
    lines += [
        '  }',
        '  type CreateInterface = {',
        *('    ' + signature for signature in construct),
        '  };',
        '  interface InterfaceConstructor' + (' extends CreateInterface' if module == MODULE else '') + ' {',
        *('    new' + signature for signature in construct),
        '    readonly prototype: Interface;',
        '  }',
        '  export interface ReadlineModule {',
        f'    Interface: {entries["Interface"]};',
        f'    createInterface: {entries["createInterface"]};',
    ]
    if module == MODULE:
        lines += [f'    promises: {entries["promises"]};']
    lines += ['  }', f'  export const Interface: {entries["Interface"]};',
              f'  export const createInterface: {entries["createInterface"]};']
    if module == MODULE:
        lines += [f'  export const promises: {entries["promises"]};']
    bare = module.removeprefix('node:')
    lines += [
        f'  const readline: {entries["default"]};',
        '  export default readline;',
        '}',
        f'declare module "{bare}" {{ export * from "{module}"; export {{default}} from "{module}"; }}',
    ]
    return lines
