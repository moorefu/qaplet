// SPDX-License-Identifier: MIT
/// <reference path="../node-buffer.d.ts" />
/// <reference path="../node-abort.d.ts" />
// Opt in only when the matching Installer profile advertises openResource.
declare module "qaplet:fs" {
  export const lockSync: (path: string) => { close(): void };
  export const syncDirectorySync: (path: string) => void;
  export const replaceSync: (source: string, destination: string) => void;
  export const chmodSync: (path: string, mode: number) => void;
  export const symlinkSync: (target: string, path: string) => void;
  export const readlinkSync: (path: string) => string;
  export const mkdtempSync: (prefix: string) => string;
  export const copyFileSync: (source: string, destination: string) => void;
  export const cpSync: (source: string, destination: string, options?: { recursive?: boolean }) => void;

  /** Pass the trusted application index. Windows positional mode bypasses FILEMAP. */
  export const openResource: (index: unknown, name: string, options?: { positional?: boolean; signal?: AbortSignal }) =>
    Promise<{
      readonly info: {
        readonly name: string; readonly size: number; readonly offset: bigint; readonly method: "STORE";
        readonly sha256: string; readonly fileSize: number; readonly block: 262144;
        readonly maxReaders: 2; readonly external: boolean;
        readonly backend: "FILEMAP" | "ReadFile-at" | "pread"
      };
      readonly size: number;
      /** Opening metadata, valid even after close. */
      stat(): {
        readonly name: string; readonly size: number; readonly offset: bigint; readonly method: "STORE";
        readonly sha256: string; readonly fileSize: number; readonly block: 262144;
        readonly maxReaders: 2; readonly external: boolean;
        readonly backend: "FILEMAP" | "ReadFile-at" | "pread"
      };
      /** At most one block. Both positions and lengths must be exact. */
      read(start: number | bigint, length: number | bigint, options?: { signal?: AbortSignal }): Promise<QapletBuffer>;
      /** Returns only the remaining bytes when the request straddles EOF. */
      readAt(start: number | bigint, length: number | bigint, options?: { signal?: AbortSignal }): Promise<QapletBuffer>;
      /** Caller-owned batches of at most 1 MiB. */
      stream(start?: number | bigint, length?: number | bigint, options?: { signal?: AbortSignal }): AsyncGenerator<QapletBuffer, void, unknown>;
      stats(): {
        loaded: number; active: number; peak: number; windows: number;
        readBytes: number; reads: number
      };
      /** Per-reader byte counters. Excludes engine, OS, native and caller-owned allocations. */
      resourceUsage(): Readonly<{
        loaded: number; active: number; peak: number; windows: number;
        readBytes: number; reads: number; cachedBytes: number; cacheBudget: number;
        inFlightBytes: number; peakInFlightBytes: number; returnedBytes: number; closing: boolean
      }>;
      /** Drain active reads and close the underlying handle. Idempotent. */
      close(): Promise<void>
    }>;

  export type Resource = Awaited<ReturnType<typeof openResource>>;
  export type ResourceInfo = Resource['info'];
  const fs: {
    lockSync: typeof lockSync; syncDirectorySync: typeof syncDirectorySync;
    replaceSync: typeof replaceSync; chmodSync: typeof chmodSync;
    symlinkSync: typeof symlinkSync; readlinkSync: typeof readlinkSync;
    mkdtempSync: typeof mkdtempSync; copyFileSync: typeof copyFileSync;
    cpSync: typeof cpSync; openResource: typeof openResource
  };
  export default fs;
}
