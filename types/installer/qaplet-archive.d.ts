// SPDX-License-Identifier: MIT
/// <reference path="./qaplet-fs.d.ts" />
declare module "qaplet:archive" {
  import type { Resource } from "qaplet:fs";
  /** Native and JS quota errors. Unknown values are null. */
  export interface ArchiveLimitError extends Error {
    code: "ERR_ARCHIVE_LIMIT";
    reason: "MAX_INPUT_BYTES" | "MAX_DECODED_BYTES" | "MAX_FILE_BYTES" | "MAX_BYTES"
      | "MAX_ENTRIES" | "MAX_NODES" | "MAX_DEPTH" | "MAX_PATH_BYTES" | "MAX_XZ_MEMORY"
      | "MAX_SYMLINK_COMPONENTS" | "MAX_SYMLINK_EXPANSIONS" | "DESCRIPTOR_LIMIT"
      | "ALLOCATION_FAILED" | "DESTINATION_LIMIT" | "CONFIG_SEALED" | "CONFIGURING" | "INVALID_LIMIT";
    entry: string | null;
    /** One-based archive record number, excluding implicit parents. */
    entryIndex: number | null;
    format: "zip" | "tar" | "tar.gz" | "tar.xz" | null;
    limitName: keyof ArchiveLimits | "maxBytes" | "maxNodes" | "maxPathBytes"
      | "maxSymlinkComponents" | "maxSymlinkExpansions" | null;
    limit: number | null;
    /** A decimal string for exact native values above Number.MAX_SAFE_INTEGER. */
    actual: number | string | null;
    measurement: "inputBytes" | "decodedBytes" | "declaredBytes" | "declaredTotal"
      | "entries" | "nodes" | "depth" | "pathBytes" | "xzMemoryBytes"
      | "symlinkComponents" | "symlinkExpansions" | "requestedLimit" | null;
  }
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
