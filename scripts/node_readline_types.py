# SPDX-License-Identifier: MIT
"""Type declarations for the exposed non-terminal readline interface."""

MODULE = 'node:readline'
INTERFACE = 'Interface'
SIGNATURES = {
    'default': ('object', 'ReadlineModule'),
    'Interface': ('function', 'InterfaceConstructor'),
    'createInterface': ('function', 'CreateInterface'),
    'Interface.prototype.close': ('function', '() => void'),
    'Interface.prototype.pause': ('function', '() => this | undefined'),
    'Interface.prototype.resume': ('function', '() => this | undefined'),
    'Interface.prototype.write': ('function', '(data?: string | Uint8Array) => void'),
    'InterfaceOptions.terminal': ('object', 'false'),
    'InterfaceOptions.crlfDelay': ('number', 'number'),
}
IMPLEMENTED = {(MODULE, key): value for key, value in SIGNATURES.items()}


def declarations(matrix):
    entries = {e['path']: e['declaration'] for e in matrix['entries'] if e['module'] == MODULE}
    lines = [
        '/// <reference path="./node-stream.d.ts" />',
        '// Generated from compat/matrix.json; non-terminal readline.',
        'declare module "node:readline" {',
        '  import {EventEmitter} from "node:events";',
        '  import type {Readable, Writable} from "node:stream";',
        '  export interface InterfaceOptions {',
        '    input: Readable;',
        '    output?: Writable | null;',
    ]
    for key in SIGNATURES:
        if key.startswith('InterfaceOptions.'):
            lines.append(f'    {key.split(".")[-1]}?: {entries[key]};')
    lines += [
        '  }',
        '  export interface Interface extends EventEmitter {',
        '    input: Readable;',
        '    output: Writable | undefined | null;',
        '    terminal: false;',
        '    line: string;',
        '    crlfDelay: number;',
    ]
    for key in SIGNATURES:
        if key.startswith('Interface.prototype.'):
            args, result = entries[key].split(' => ', 1)
            lines.append(f'    {key.split(".")[-1]}{args}: {result};')
    lines += [
        '  }',
        '  type CreateInterface = {',
        '    (options: InterfaceOptions): Interface;',
        '    (input: Readable, output?: Writable | null, completer?: undefined, terminal?: false): Interface;',
        '  };',
        '  interface InterfaceConstructor extends CreateInterface {',
        '    new(options: InterfaceOptions): Interface;',
        '    new(input: Readable, output?: Writable | null, completer?: undefined, terminal?: false): Interface;',
        '    readonly prototype: Interface;',
        '  }',
        '  interface ReadlineModule { Interface: InterfaceConstructor; createInterface: CreateInterface; }',
        '  export const Interface: InterfaceConstructor;',
        '  export const createInterface: CreateInterface;',
        '  const readline: ReadlineModule;',
        '  export default readline;',
        '}',
        'declare module "readline" { export * from "node:readline"; export {default} from "node:readline"; }',
    ]
    return '\n'.join(lines) + '\n'
