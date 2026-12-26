// SPDX-License-Identifier: MIT
/// <reference path="../node-abort.d.ts" />
// Opt in only for network builds with the Desktop factory.
declare module "qaplet:desktop" {
  export interface DesktopRequest {
    readonly method: string;
    /** Local path after the private session prefix has been removed. */
    readonly url: string;
    readonly headers: Readonly<Record<string, string | string[] | undefined>> & {readonly host: string};
    readonly aborted: boolean;
    on(event: "data", listener: (chunk: Uint8Array) => void): this;
    once(event: "aborted" | "end", listener: () => void): this;
  }
  export interface DesktopResponse {
    statusCode: number;
    readonly headersSent: boolean;
    readonly writableEnded: boolean;
    readonly closed?: boolean;
    getHeader(name: string): string | undefined;
    setHeader(name: string, value: string): this;
    /** When false, wait for drain before writing another chunk. */
    write(data: string | Uint8Array): boolean;
    once(event: "drain" | "close" | "finish", listener: () => void): this;
    end(data?: string | Uint8Array): void;
  }
  export type DesktopCloseReason = "close" | "browser" | "heartbeat" | "abort" | "startup";
  interface CommonOptions {
    host?: "127.0.0.1";
    port?: 0;
    page?: string;
    html?: string;
    /** Absolute path to a trusted browser executable. */
    browserPath?: string;
    signal?: AbortSignal;
    /** Managed windows need a same-origin POST to __qaplet/heartbeat within 180s. */
    heartbeat?: boolean;
    /** Async cleanup has a two-second deadline. Do not await this session’s done here. */
    onClose?: (reason: DesktopCloseReason) => void | Promise<void>;
    handle?: (request: DesktopRequest, response: DesktopResponse) => void | Promise<void>;
  }
  type WindowMode = "desktop" | "browser";
  type WindowOptions = CommonOptions & { mode?: WindowMode } & (
    | {open?: boolean; required?: false}
    | {open?: true; required?: boolean}
  );
  type LocalOptions = CommonOptions & {mode: "headless" | "cli"; open?: false; required?: false};
  export type DesktopOptions = WindowOptions | LocalOptions;

  export interface DesktopBrowser {
    readonly file: string;
    readonly pid: number;
    readonly profile: string;
  }
  interface Session {
    readonly address: string;
    /** Single-use launch address. Do not log it or share the redirected path. */
    readonly url: string;
    readonly done: Promise<void>;
    /** Repeated calls return the same promise as done. */
    close(): Promise<void>;
  }
  type HeadlessSession = Session & {readonly mode: "headless"; readonly browser: undefined};
  type WindowSession = Session & {readonly mode: WindowMode; readonly browser: DesktopBrowser};
  export type DesktopSession = WindowSession | HeadlessSession;

  export function createDesktop(options: LocalOptions & {mode: "cli"}): Promise<null>;
  export function createDesktop(options: DesktopOptions & {mode: "headless"} |
    WindowOptions & {open: false}): Promise<HeadlessSession>;
  export function createDesktop(options: WindowOptions & {required: true}): Promise<WindowSession>;
  export function createDesktop(options?: WindowOptions): Promise<DesktopSession>;
  export function createDesktop(options?: DesktopOptions): Promise<DesktopSession | null>;

  const desktop: {createDesktop: typeof createDesktop};
  export default desktop;
}
