# SPDX-License-Identifier: MIT
"""Closed checked declarations for the implemented Node-mode Abort globals."""
IMPLEMENTED={name:('function','typeof '+name) for name in ('Event','EventTarget','AbortController','AbortSignal','DOMException')}
DECLARATIONS='''// Generated from compat/matrix.json by scripts/capabilities.py.
// Node mode only. No Node timer module or node:events exports are implied.
export {};
declare global {
  interface EventInit { bubbles?: boolean; cancelable?: boolean; composed?: boolean; }
  interface EventListenerOptions { capture?: boolean; }
  interface AddEventListenerOptions extends EventListenerOptions { once?: boolean; passive?: boolean; signal?: AbortSignal; }
  interface EventListenerObject { handleEvent(event: Event): unknown; }
  type QapletEventListener = ((event: Event) => unknown) | EventListenerObject;
  class Event {
    constructor(type: string, options?: EventInit | null);
    static readonly NONE: 0; static readonly CAPTURING_PHASE: 1; static readonly AT_TARGET: 2; static readonly BUBBLING_PHASE: 3;
    readonly type: string; readonly bubbles: boolean; readonly cancelable: boolean; readonly composed: boolean;
    readonly defaultPrevented: boolean; readonly target: EventTarget | null; readonly srcElement: EventTarget | null;
    readonly currentTarget: EventTarget | null; readonly eventPhase: number; readonly timeStamp: number; readonly isTrusted: boolean;
    returnValue: boolean; cancelBubble: boolean;
    initEvent(type: string, bubbles?: boolean, cancelable?: boolean): void;
    preventDefault(): void; stopPropagation(): void; stopImmediatePropagation(): void; composedPath(): EventTarget[];
  }
  class EventTarget {
    constructor();
    addEventListener(type: string, callback: QapletEventListener | null | undefined, options?: boolean | AddEventListenerOptions | null): void;
    removeEventListener(type: string, callback: QapletEventListener | null | undefined, options?: boolean | EventListenerOptions | null): void;
    dispatchEvent(event: Event): boolean;
  }
  class AbortController { constructor(); readonly signal: AbortSignal; abort(reason?: unknown): void; }
  class AbortSignal extends EventTarget {
    private constructor(); readonly aborted: boolean; readonly reason: unknown;
    onabort: ((event: Event) => unknown) | null;
    throwIfAborted(): void;
    static abort(reason?: unknown): AbortSignal;
    static timeout(delay: number): AbortSignal;
    static any(signals: Iterable<AbortSignal>): AbortSignal;
  }
  class DOMException extends Error { constructor(message?: string, name?: string); readonly code: number; readonly name: string; readonly message: string; }
}
'''
