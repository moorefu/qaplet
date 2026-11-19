#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Implemented timer shapes and their generated, bounded declaration surface."""
CALLBACKS={
    'setTimeout': '(callback: (this: QapletTimeout, ...args: any[]) => void, delay?: unknown, ...args: any[]) => QapletTimeout',
    'setInterval': '(callback: (this: QapletTimeout, ...args: any[]) => void, delay?: unknown, ...args: any[]) => QapletTimeout',
    'setImmediate': '(callback: (this: QapletImmediate, ...args: any[]) => void, ...args: any[]) => QapletImmediate',
    'clearTimeout': '(handle?: unknown) => void',
    'clearInterval': '(handle?: unknown) => void',
    'clearImmediate': '(handle?: unknown) => void',
}
PROMISES={
    'setTimeout': '<T = void>(delay?: number, value?: T, options?: QapletTimerOptions) => Promise<T>',
    'setImmediate': '<T = void>(value?: T, options?: QapletTimerOptions) => Promise<T>',
}
IMPLEMENTED={}
for module in ('node:timers','global'):
    IMPLEMENTED.update({(module,k):('function',v) for k,v in CALLBACKS.items()})
IMPLEMENTED[('node:timers','default')]=('object','TimerModule')
IMPLEMENTED.update({('node:timers/promises',k):('function',v) for k,v in PROMISES.items()})
IMPLEMENTED[('node:timers/promises','default')]=('object','PromiseTimerModule')
for handle in ('Timeout','Immediate'):
    for method,signature in [('ref','() => this'),('unref','() => this'),('hasRef','() => boolean')]+([('refresh','() => this')] if handle=='Timeout' else []):
        IMPLEMENTED[('node:timers',handle+'.prototype.'+method)]=('function',signature)

def declarations():
    lines=['/// <reference path="./node-abort.d.ts" />', '// Generated from compat/matrix.json via scripts/node_timers_types.py.',
           '// Declared subset: no disposal/primitive/close/scheduler or Promise interval.',
           'interface QapletTimeout { ref(): this; unref(): this; hasRef(): boolean; refresh(): this; }',
           'interface QapletImmediate { ref(): this; unref(): this; hasRef(): boolean; }',
           'interface QapletTimerOptions { signal?: AbortSignal; ref?: boolean; }']
    for name in CALLBACKS:
        lines.append('declare var '+name+': '+CALLBACKS[name]+';')
    for module,entries,interface in [('timers',CALLBACKS,'TimerModule'),('timers/promises',PROMISES,'PromiseTimerModule')]:
        for alias in (module,'node:'+module):
            lines.append('declare module "'+alias+'" {')
            if module=='timers':lines+=['  export type Timeout = QapletTimeout;','  export type Immediate = QapletImmediate;']
            else:lines+=['  export type TimerOptions = QapletTimerOptions;']
            for name,signature in entries.items():lines.append('  export const '+name+': '+signature+';')
            lines.append('  export interface '+interface+' {')
            for name in entries:lines.append('    '+name+': typeof '+name+';')
            lines+=['  }','  const defaultExport: '+interface+';','  export default defaultExport;','}']
    return '\n'.join(lines)+'\n'
