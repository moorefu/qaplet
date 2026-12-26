// SPDX-License-Identifier: MIT
/// <reference path="../node-abort.d.ts" />
// Opt in only for network builds with the Desktop factory.
declare module "qaplet:desktop" {
  export interface DesktopRequest {
    readonly method: string;
    readonly url: string;
    readonly headers: Readonly<Record<string, string | string[] | undefined>>;
    on(event: "data", listener: (chunk: Uint8Array) => void): void;
    once(event: "aborted" | "end", listener: () => void): void;
  }
  export interface DesktopResponse {
    statusCode: number;
    readonly closed: boolean;
    setHeader(name: string, value: string): void;
    write(data: string | Uint8Array): boolean;
    once(event: "drain" | "close" | "finish", listener: () => void): void;
    end(data?: string | Uint8Array): void;
  }
  export type DesktopCloseReason = "close" | "browser" | "heartbeat" | "abort" | "startup";
  export interface DesktopOptions {
    mode?: "desktop" | "browser" | "headless" | "cli";
    host?: "127.0.0.1";
    port?: 0;
    page?: string;
    html?: string;
    browserPath?: string;
    open?: boolean;
    signal?: AbortSignal;
    heartbeat?: boolean;
    /** Async cleanup has a two-second deadline. Do not await this session’s done here. */
    onClose?: (reason: DesktopCloseReason) => void | Promise<void>;
    required?: boolean;
    handle?: (request: DesktopRequest, response: DesktopResponse) => void | Promise<void>;
  }
  export interface DesktopSession {
    readonly mode: "desktop" | "browser" | "headless";
    readonly address: string;
    readonly url: string;
    readonly browser?: {readonly file: string; readonly pid: number; readonly profile: string};
    readonly done: Promise<void>;
    close(): Promise<void>;
  }
  export function createDesktop(options?: DesktopOptions): Promise<DesktopSession | null>;
}
