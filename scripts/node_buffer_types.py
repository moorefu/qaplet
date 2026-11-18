# SPDX-License-Identifier: MIT
"""Closed declarations for the actual Buffer/text provider; numeric APIs absent."""
METHODS={
    'alloc':'(size: number, fill?: string | number | Uint8Array, encoding?: string) => QapletBuffer',
    'allocUnsafe':'(size: number) => QapletBuffer',
    'from':'(value: string | ArrayBufferLike | ArrayLike<number> | { type: "Buffer"; data: number[] }, encodingOrOffset?: string | number, length?: number) => QapletBuffer',
    'byteLength':'(value: string | ArrayBufferLike | ArrayBufferView, encoding?: string) => number',
    'isBuffer':'(value: unknown) => value is QapletBuffer',
    'isEncoding':'(encoding: unknown) => boolean',
    'concat':'(list: readonly Uint8Array[], totalLength?: number) => QapletBuffer',
    'prototype.toString':'(encoding?: string, start?: number, end?: number) => string',
    'prototype.write':'(text: string, offsetOrEncoding?: number | string, lengthOrEncoding?: number | string, encoding?: string) => number',
    'prototype.fill':'(value: string | number | Uint8Array, offsetOrEncoding?: number | string, endOrEncoding?: number | string, encoding?: string) => this',
    'prototype.copy':'(target: ArrayBufferView, targetStart?: number, sourceStart?: number, sourceEnd?: number) => number',
    'prototype.equals':'(other: Uint8Array) => boolean',
    'prototype.compare':'(other: Uint8Array, targetStart?: number, targetEnd?: number, sourceStart?: number, sourceEnd?: number) => number',
    'prototype.subarray':'(start?: number, end?: number) => QapletBuffer',
    'prototype.slice':'(start?: number, end?: number) => QapletBuffer',
}
IMPLEMENTED={('node:buffer','Buffer'):('function','QapletBufferConstructor'),
             ('node:buffer','default'):('module','{ Buffer: QapletBufferConstructor }'),
             ('global','Buffer'):('function','QapletBufferConstructor'),
             ('global','TextEncoder'):('function','typeof TextEncoder'),
             ('global','TextDecoder'):('function','typeof TextDecoder')}
IMPLEMENTED.update({('node:buffer','Buffer.'+name):('function',decl) for name,decl in METHODS.items()})
def declarations(matrix):
    lines=['// Generated from compat/matrix.json by scripts/capabilities.py.',
           '// Node mode only. Numeric Buffer APIs belong to a later provider increment.',
           'interface QapletBuffer extends Uint8Array {']
    entries=[e for e in matrix['entries'] if e['module']=='node:buffer' and e['declaration']]
    for e in entries:
        if e['path'].startswith('Buffer.prototype.'):
            lines.append('  '+e['path'].split('.')[-1]+': '+e['declaration']+';')
    lines+=['}', 'interface QapletBufferConstructor {',
            '  new (value: number | string | ArrayBufferLike | ArrayLike<number>, encodingOrOffset?: string | number, length?: number): QapletBuffer;',
            '  (value: number | string | ArrayBufferLike | ArrayLike<number>, encodingOrOffset?: string | number, length?: number): QapletBuffer;',
            '  readonly prototype: QapletBuffer;']
    for e in entries:
        if e['path'].startswith('Buffer.') and '.prototype.' not in e['path']:
            lines.append('  '+e['path'].split('.')[-1]+': '+e['declaration']+';')
    lines+=['}', 'declare var Buffer: QapletBufferConstructor;',
            'declare class TextEncoder {', '  readonly encoding: "utf-8";',
            '  encode(input?: string): Uint8Array;',
            '  encodeInto(input: string, destination: Uint8Array): { read: number; written: number };', '}',
            'declare class TextDecoder {',
            '  constructor(label?: string, options?: { fatal?: boolean; ignoreBOM?: boolean } | null);',
            '  readonly encoding: "utf-8" | "utf-16le"; readonly fatal: boolean; readonly ignoreBOM: boolean;',
            '  decode(input?: ArrayBufferLike | ArrayBufferView, options?: { stream?: boolean } | null): string;', '}']
    for alias in ('buffer','node:buffer'):
        lines+=['declare module "'+alias+'" {','  export const Buffer: QapletBufferConstructor;',
                '  const defaultExport: { Buffer: QapletBufferConstructor };','  export default defaultExport;','}']
    return '\n'.join(lines)+'\n'
