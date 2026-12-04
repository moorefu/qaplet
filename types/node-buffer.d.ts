// Generated from compat/matrix.json by scripts/capabilities.py.
// Node mode only. Selected numeric methods share the managed Buffer backing.
type QapletBufferBase = QapletBufferMethods & Uint8Array;
interface QapletBuffer extends QapletBufferBase {}
interface QapletBufferMethods {
  toString: (encoding?: string, start?: number, end?: number) => string;
  write: (text: string, offsetOrEncoding?: number | string, lengthOrEncoding?: number | string, encoding?: string) => number;
  fill: (value: string | number | Uint8Array, offsetOrEncoding?: number | string, endOrEncoding?: number | string, encoding?: string) => this;
  copy: (target: ArrayBufferView, targetStart?: number, sourceStart?: number, sourceEnd?: number) => number;
  equals: (other: Uint8Array) => boolean;
  compare: (other: Uint8Array, targetStart?: number, targetEnd?: number, sourceStart?: number, sourceEnd?: number) => number;
  subarray: (start?: number, end?: number) => QapletBuffer;
  slice: (start?: number, end?: number) => QapletBuffer;
  readUInt8: (offset?: number) => number;
  writeUInt8: (value: number, offset?: number) => number;
  readUInt16LE: (offset?: number) => number;
  writeUInt16LE: (value: number, offset?: number) => number;
  readUInt16BE: (offset?: number) => number;
  writeUInt16BE: (value: number, offset?: number) => number;
  readUInt32LE: (offset?: number) => number;
  writeUInt32LE: (value: number, offset?: number) => number;
  readUInt32BE: (offset?: number) => number;
  writeUInt32BE: (value: number, offset?: number) => number;
  readUIntLE: (offset: number, byteLength: number) => number;
  writeUIntLE: (value: number, offset: number, byteLength: number) => number;
  readUIntBE: (offset: number, byteLength: number) => number;
  writeUIntBE: (value: number, offset: number, byteLength: number) => number;
  readInt8: (offset?: number) => number;
  writeInt8: (value: number, offset?: number) => number;
  readInt16LE: (offset?: number) => number;
  writeInt16LE: (value: number, offset?: number) => number;
  readInt16BE: (offset?: number) => number;
  writeInt16BE: (value: number, offset?: number) => number;
  readInt32LE: (offset?: number) => number;
  writeInt32LE: (value: number, offset?: number) => number;
  readInt32BE: (offset?: number) => number;
  writeInt32BE: (value: number, offset?: number) => number;
  readIntLE: (offset: number, byteLength: number) => number;
  writeIntLE: (value: number, offset: number, byteLength: number) => number;
  readIntBE: (offset: number, byteLength: number) => number;
  writeIntBE: (value: number, offset: number, byteLength: number) => number;
  readUint8: (offset?: number) => number;
  writeUint8: (value: number, offset?: number) => number;
  readUint16LE: (offset?: number) => number;
  writeUint16LE: (value: number, offset?: number) => number;
  readUint16BE: (offset?: number) => number;
  writeUint16BE: (value: number, offset?: number) => number;
  readUint32LE: (offset?: number) => number;
  writeUint32LE: (value: number, offset?: number) => number;
  readUint32BE: (offset?: number) => number;
  writeUint32BE: (value: number, offset?: number) => number;
  readUintLE: (offset: number, byteLength: number) => number;
  writeUintLE: (value: number, offset: number, byteLength: number) => number;
  readUintBE: (offset: number, byteLength: number) => number;
  writeUintBE: (value: number, offset: number, byteLength: number) => number;
  readBigUInt64LE: (offset?: number) => bigint;
  writeBigUInt64LE: (value: bigint, offset?: number) => number;
  readBigUInt64BE: (offset?: number) => bigint;
  writeBigUInt64BE: (value: bigint, offset?: number) => number;
  readBigInt64LE: (offset?: number) => bigint;
  writeBigInt64LE: (value: bigint, offset?: number) => number;
  readBigInt64BE: (offset?: number) => bigint;
  writeBigInt64BE: (value: bigint, offset?: number) => number;
  readBigUint64LE: (offset?: number) => bigint;
  writeBigUint64LE: (value: bigint, offset?: number) => number;
  readBigUint64BE: (offset?: number) => bigint;
  writeBigUint64BE: (value: bigint, offset?: number) => number;
  readFloatLE: (offset?: number) => number;
  writeFloatLE: (value: number, offset?: number) => number;
  readFloatBE: (offset?: number) => number;
  writeFloatBE: (value: number, offset?: number) => number;
  readDoubleLE: (offset?: number) => number;
  writeDoubleLE: (value: number, offset?: number) => number;
  readDoubleBE: (offset?: number) => number;
  writeDoubleBE: (value: number, offset?: number) => number;
}
interface QapletBufferConstructor {
  new (value: number | string | ArrayBufferLike | ArrayLike<number>, encodingOrOffset?: string | number, length?: number): QapletBuffer;
  (value: number | string | ArrayBufferLike | ArrayLike<number>, encodingOrOffset?: string | number, length?: number): QapletBuffer;
  readonly prototype: QapletBuffer;
  alloc: (size: number, fill?: string | number | Uint8Array, encoding?: string) => QapletBuffer;
  allocUnsafe: (size: number) => QapletBuffer;
  from: (value: string | ArrayBufferLike | ArrayLike<number> | { type: "Buffer"; data: number[] }, encodingOrOffset?: string | number, length?: number) => QapletBuffer;
  byteLength: (value: string | ArrayBufferLike | ArrayBufferView, encoding?: string) => number;
  isBuffer: (value: unknown) => value is QapletBuffer;
  isEncoding: (encoding: unknown) => boolean;
  concat: (list: readonly Uint8Array[], totalLength?: number) => QapletBuffer;
}
declare var Buffer: QapletBufferConstructor;
type QapletTextDecoderLabel = "utf8" | "utf-8" | "unicode-1-1-utf-8" | "unicode11utf8" | "unicode20utf8" | "x-unicode20utf8" | "utf-16le" | "utf-16" | "unicode" | "unicodefeff" | "ucs-2" | "csunicode" | "iso-10646-ucs-2";
interface QapletTextDecoderOptions {
  fatal?: boolean;
  ignoreBOM?: boolean;
}
interface QapletTextDecodeOptions { stream?: boolean; }
declare class TextEncoder {
  encode: (input?: string) => Uint8Array;
  encodeInto: (input: string, destination: Uint8Array) => { read: number; written: number };
  readonly encoding: "utf-8";
}
declare class TextDecoder {
  constructor(label?: QapletTextDecoderLabel | string, options?: QapletTextDecoderOptions | null);
  decode: (input?: ArrayBufferLike | ArrayBufferView, options?: QapletTextDecodeOptions | Function | null) => string;
  readonly encoding: "utf-8" | "utf-16le";
  readonly fatal: boolean;
  readonly ignoreBOM: boolean;
}
declare module "buffer" {
  export const Buffer: QapletBufferConstructor;
  const defaultExport: { Buffer: QapletBufferConstructor };
  export default defaultExport;
}
declare module "node:buffer" {
  export const Buffer: QapletBufferConstructor;
  const defaultExport: { Buffer: QapletBufferConstructor };
  export default defaultExport;
}
