// SPDX-License-Identifier: MIT
/// <reference path="./qaplet-fs.d.ts" />
declare module "qaplet:archive" {
  import type { Resource } from "qaplet:fs";
  export interface ArchiveLimits {
    maxInputBytes?: number;
    maxDecodedBytes?: number;
    maxFileBytes?: number;
    maxEntries?: number;
    maxDepth?: number;
    maxXzMemoryBytes?: number;
  }
  export interface ArchiveOptions extends ArchiveLimits {
    sha256?: string;
    policy?: "portable" | "target";
    destination?: string;
    allowSymlinks?: boolean;
    maxBytes?: number;
    /** Distinct paths including implicit parents, capped by the Runtime maxEntries. */
    maxNodes?: number;
    signal?: AbortSignal;
    onEntry?: (entry: {
      name: string; type: "file" | "dir" | "symlink"; size: number;
      target: string | null; mode: number
    }) => void;
  }
  export interface ArchiveReport {
    entries: number; bytes: number; files: number; directories: number;
    links: number; sha256: string; caseSensitive?: boolean;
  }
  /** Seal once per Runtime before any inspect or extract attempt. */
  export function configureLimits(options: ArchiveLimits): Readonly<Required<ArchiveLimits>>;
  /** Target policy requires a new destination and a trusted digest. */
  export type ArchiveInspectOptions = ArchiveOptions & (
    { policy?: "portable" } | { policy: "target"; destination: string; sha256: string }
  );
  export function inspectSync(input: string | Resource, options?: ArchiveInspectOptions): ArchiveReport;
  export function extractSync(input: string | Resource, directory: string,
    options: ArchiveOptions & {sha256: string}): ArchiveReport;
  const archive: {
    configureLimits: typeof configureLimits;
    inspectSync: typeof inspectSync;
    extractSync: typeof extractSync;
  };
  export default archive;
}
