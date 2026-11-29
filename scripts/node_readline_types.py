# SPDX-License-Identifier: MIT
"""Type declarations for the exposed readline interface."""

MODULE = 'node:readline'
PROMISES = 'node:readline/promises'
QUESTION_OPTIONS = '{signal?: AbortSignal}'
METHODS = {
    'close': '() => void',
    'pause': '() => this | undefined',
    'resume': '() => this | undefined',
    'write': '(data?: string | Uint8Array | null, key?: Key) => void',
    'getPrompt': '() => string',
    'setPrompt': '(prompt: string) => void',
    'prompt': '(preserveCursor?: boolean) => void',
    'clearLine': '() => void',
}
SIGNATURES = {
    'default': ('object', 'ReadlineModule'),
    'Interface': ('function', 'InterfaceConstructor'),
    'createInterface': ('function', 'CreateInterface'),
    **{'Interface.prototype.' + method: ('function', signature) for method, signature in METHODS.items()},
    'Interface.prototype.question': ('function', 'CallbackQuestion'),
    'InterfaceOptions.terminal': ('boolean', 'boolean'),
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
HELPERS = {
    'emitKeypressEvents': '(input: Readable, options?: {escapeCodeTimeout?: number}) => void',
    'moveCursor': '(stream: Writable | null | undefined, dx: number, dy: number, callback?: OutputCallback) => boolean',
    'clearLine': '(stream: Writable | null | undefined, direction: -1 | 0 | 1, callback?: OutputCallback) => boolean',
}
IMPLEMENTED.update({(MODULE, key): ('function', value) for key, value in HELPERS.items()})
IMPLEMENTED.update({(PROMISES, key): value for key, value in SIGNATURES.items() if not key.startswith('InterfaceOptions.')})
IMPLEMENTED[PROMISES, 'Interface.prototype.question'] = ('function', '(query: string, options?: QuestionOptions) => Promise<string>')


def declarations(matrix):
    lines = ['/// <reference path="./node-stream.d.ts" />',
             '/// <reference path="./node-abort.d.ts" />',
             '// Generated from compat/matrix.json.']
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
            '  export interface Key {',
            '    sequence?: string;',
            '    name?: string;',
            '    ctrl?: boolean;',
            '    meta?: boolean;',
            '    shift?: boolean;',
            '    code?: string;',
            '  }',
            '  type OutputCallback = (error?: Error | null) => void;',
            '  interface CommonOptions {',
            '    input: Readable;',
            '    output?: Writable | null;',
        ]
        for key in SIGNATURES:
            if key.startswith('InterfaceOptions.') and key not in ('InterfaceOptions.completer', 'InterfaceOptions.terminal'):
                lines.append(f'    {key.split(".")[-1]}?: {entries[key]};')
        lines += [
            '  }',
            f'  type Completer = {entries["InterfaceOptions.completer"]};',
            '  export type InterfaceOptions = CommonOptions & (',
            f'    {{terminal?: {entries["InterfaceOptions.terminal"]}; completer?: undefined}} |',
            '    {terminal?: false; completer: Completer}',
            '  );',
            '  interface CallbackQuestion {',
            '    (query: string, callback: (answer: string) => void): void;',
            '    (query: string, options: QuestionOptions, callback: (answer: string) => void): void;',
            '  }',
        ]
    else:
        lines.append('  import type {InterfaceOptions, Key} from "node:readline";')
    lines += [
        '  export interface Interface extends EventEmitter {',
        '    input: Readable;',
        '    output: Writable | undefined | null;',
        '    terminal: boolean;',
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
        '(input: Readable, output?: Writable | null, completer?: undefined, terminal?: boolean): Interface;',
        '(input: Readable, output: Writable | null | undefined, completer: InterfaceOptions["completer"], terminal?: false): Interface;',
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
        lines += [f'    {name}: {entries[name]};' for name in HELPERS]
    lines += ['  }', f'  export const Interface: {entries["Interface"]};',
              f'  export const createInterface: {entries["createInterface"]};']
    if module == MODULE:
        lines += [f'  export const promises: {entries["promises"]};']
        lines += [f'  export const {name}: {entries[name]};' for name in HELPERS]
    bare = module.removeprefix('node:')
    lines += [
        f'  const readline: {entries["default"]};',
        '  export default readline;',
        '}',
        f'declare module "{bare}" {{ export * from "{module}"; export {{default}} from "{module}"; }}',
    ]
    return lines
