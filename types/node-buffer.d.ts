// Generated from compat/matrix.json by scripts/capabilities.py.
// Node mode only. Numeric Buffer APIs belong to a later provider increment.
interface QapletBuffer extends Uint8Array {
  toString: (encoding?: string, start?: number, end?: number) => string;
  write: (text: string, offsetOrEncoding?: number | string, lengthOrEncoding?: number | string, encoding?: string) => number;
  fill: (value: string | number | Uint8Array, offsetOrEncoding?: number | string, endOrEncoding?: number | string, encoding?: string) => this;
  copy: (target: ArrayBufferView, targetStart?: number, sourceStart?: number, sourceEnd?: number) => number;
  equals: (other: Uint8Array) => boolean;
  compare: (other: Uint8Array, targetStart?: number, targetEnd?: number, sourceStart?: number, sourceEnd?: number) => number;
  subarray: (start?: number, end?: number) => QapletBuffer;
  slice: (start?: number, end?: number) => QapletBuffer;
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
