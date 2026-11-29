# SPDX-License-Identifier: MIT
"""Closed declarations for the actual Buffer/text/numeric provider."""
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
NUMERIC_METHODS={}
for kind in ('UInt','Int','Uint'):
    for suffix in ('8','16LE','16BE','32LE','32BE','LE','BE'):
        variable=suffix in ('LE','BE')
        NUMERIC_METHODS['prototype.read'+kind+suffix]='(offset: number, byteLength: number) => number' if variable else '(offset?: number) => number'
        NUMERIC_METHODS['prototype.write'+kind+suffix]='(value: number, offset: number, byteLength: number) => number' if variable else '(value: number, offset?: number) => number'
for kind in ('BigUInt','BigInt','BigUint'):
    for suffix in ('64LE','64BE'):
        NUMERIC_METHODS['prototype.read'+kind+suffix]='(offset?: number) => bigint'
        NUMERIC_METHODS['prototype.write'+kind+suffix]='(value: bigint, offset?: number) => number'
for kind in ('Float','Double'):
    for suffix in ('LE','BE'):
        NUMERIC_METHODS['prototype.read'+kind+suffix]='(offset?: number) => number'
        NUMERIC_METHODS['prototype.write'+kind+suffix]='(value: number, offset?: number) => number'
METHODS.update(NUMERIC_METHODS)
IMPLEMENTED={('node:buffer','Buffer'):('function','QapletBufferConstructor'),
             ('node:buffer','default'):('module','{ Buffer: QapletBufferConstructor }'),
             ('global','Buffer'):('function','QapletBufferConstructor'),
             ('global','TextEncoder'):('function','typeof TextEncoder'),
             ('global','TextDecoder'):('function','typeof TextDecoder')}
IMPLEMENTED.update({('node:buffer','Buffer.'+name):('function',decl) for name,decl in METHODS.items()})
CODEC_METHODS={
    'TextEncoder.prototype.encode':'(input?: string) => Uint8Array',
    'TextEncoder.prototype.encodeInto':'(input: string, destination: Uint8Array) => { read: number; written: number }',
    'TextDecoder.prototype.decode':'(input?: ArrayBufferLike | ArrayBufferView, options?: QapletTextDecodeOptions | Function | null) => string',
}
CODEC_OPTIONS={
    'TextDecoder.constructor.fatal':'boolean',
    'TextDecoder.constructor.ignoreBOM':'boolean',
    'TextDecoder.prototype.decode.stream':'boolean',
}
CODEC_PROPERTIES={
    'TextEncoder.prototype.encoding':'"utf-8"',
    'TextDecoder.prototype.encoding':'"utf-8" | "utf-16le"',
    'TextDecoder.prototype.fatal':'boolean',
    'TextDecoder.prototype.ignoreBOM':'boolean',
}
CODEC_LABELS={
    'utf-8':['utf8','utf-8','unicode-1-1-utf-8','unicode11utf8','unicode20utf8','x-unicode20utf8'],
    'utf-16le':['utf-16le','utf-16','unicode','unicodefeff','ucs-2','csunicode','iso-10646-ucs-2'],
}
IMPLEMENTED.update({('global',path):('function',decl) for path,decl in CODEC_METHODS.items()})
IMPLEMENTED.update({('global',path):('profile',decl) for path,decl in {**CODEC_OPTIONS,**CODEC_PROPERTIES}.items()})
IMPLEMENTED.update({('global','TextDecoder.labels.'+encoding):('profile',' | '.join('"'+label+'"' for label in labels)) for encoding,labels in CODEC_LABELS.items()})

def validate_codec_profiles(matrix,root):
    # Validate the actual runtime's selected labels, not just a second types map.
    import ast,re
    source=(root/'src/node_buffer.js').read_text(encoding='utf-8')
    actual={encoding:ast.literal_eval(labels) for labels,encoding in re.findall(r"includes,(\[[^\n]+?\]),\[label\]\)\)return '(utf-8|utf-16le)'",source)}
    if actual!=CODEC_LABELS:
        raise ValueError('TextDecoder runtime label/profile mismatch')
    expected={('method',p) for p in CODEC_METHODS}|{('option',p) for p in CODEC_OPTIONS}|{('profile',p) for p in CODEC_PROPERTIES}|{('profile','TextDecoder.labels.'+e) for e in CODEC_LABELS}
    found={(e['dimension'],e['path']) for e in matrix['entries'] if e['module']=='global'}
    if not expected<=found:
        raise ValueError('Missing codec method/option/label capability')

def declarations(matrix):
    lines=['// Generated from compat/matrix.json by scripts/capabilities.py.',
           '// Node mode only. Selected numeric methods share the managed Buffer backing.',
           'type QapletBufferBase = QapletBufferMethods & Uint8Array;',
           'interface QapletBuffer extends QapletBufferBase {}',
           'interface QapletBufferMethods {']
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
    codec={e['path']:e for e in matrix['entries'] if e['module']=='global'}
    option=lambda path:codec[path]['declaration']
    labels=[e['declaration'] for p,e in codec.items() if p.startswith('TextDecoder.labels.')]
    lines+=['}', 'declare var Buffer: QapletBufferConstructor;',
            'type QapletTextDecoderLabel = '+' | '.join(labels)+';',
            'interface QapletTextDecoderOptions {']
    for name in ('fatal','ignoreBOM'):
        lines.append('  '+name+'?: '+option('TextDecoder.constructor.'+name)+';')
    lines+=['}', 'interface QapletTextDecodeOptions { stream?: '+option('TextDecoder.prototype.decode.stream')+'; }']
    for name in ('TextEncoder','TextDecoder'):
        lines.append('declare class '+name+' {')
        if name=='TextDecoder':
            lines.append('  constructor(label?: QapletTextDecoderLabel | string, options?: QapletTextDecoderOptions | null);')
        for path,e in codec.items():
            if path.startswith(name+'.prototype.') and e['dimension']=='method':
                lines.append('  '+path.split('.')[-1]+': '+e['declaration']+';')
        for path in CODEC_PROPERTIES:
            if path.startswith(name+'.prototype.'):
                lines.append('  readonly '+path.split('.')[-1]+': '+codec[path]['declaration']+';')
        lines.append('}')
    for alias in ('buffer','node:buffer'):
        lines+=['declare module "'+alias+'" {','  export const Buffer: QapletBufferConstructor;',
                '  const defaultExport: { Buffer: QapletBufferConstructor };','  export default defaultExport;','}']
    return '\n'.join(lines)+'\n'
