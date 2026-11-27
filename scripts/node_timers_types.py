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
HANDLE_METHODS={
    'Timeout': {'ref': '() => this', 'unref': '() => this', 'hasRef': '() => boolean', 'refresh': '() => this'},
    'Immediate': {'ref': '() => this', 'unref': '() => this', 'hasRef': '() => boolean'},
}
PROMISE_OPTIONS={'signal': ('profile', 'AbortSignal'), 'ref': ('profile', 'boolean')}
IMPLEMENTED={}
for module in ('node:timers','global'):
    IMPLEMENTED.update({(module,k):('function',v) for k,v in CALLBACKS.items()})
IMPLEMENTED[('node:timers','default')]=('object','TimerModule')
IMPLEMENTED.update({('node:timers/promises',k):('function',v) for k,v in PROMISES.items()})
IMPLEMENTED[('node:timers/promises','default')]=('object','PromiseTimerModule')
for handle,methods in HANDLE_METHODS.items():
    for method,signature in methods.items():
        IMPLEMENTED[('node:timers',handle+'.prototype.'+method)]=('function',signature)
for option,shape in PROMISE_OPTIONS.items():
    IMPLEMENTED[('node:timers/promises','TimerOptions.'+option)]=shape

def declarations(matrix):
    signatures={(e['module'],e['path']):e['declaration'] for e in matrix['entries'] if e['declaration']}
    lines=['/// <reference path="./node-abort.d.ts" />', '// Generated from compat/matrix.json via scripts/node_timers_types.py.',
           '// Declared subset: no disposal/primitive/close/scheduler or Promise interval.']
    for handle,methods in HANDLE_METHODS.items():
        lines.append('interface Qaplet'+handle+' {')
        for method in methods:
            arguments,returns=signatures['node:timers',handle+'.prototype.'+method].split(' => ',1)
            lines.append('  '+method+arguments+': '+returns+';')
        lines.append('}')
    lines.append('interface QapletTimerOptions {')
    for option in PROMISE_OPTIONS:
        lines.append('  '+option+'?: '+signatures['node:timers/promises','TimerOptions.'+option]+';')
    lines.append('}')
    for name in CALLBACKS:
        lines.append('declare var '+name+': '+signatures['global',name]+';')
    for module,entries,interface in [('timers',CALLBACKS,'TimerModule'),('timers/promises',PROMISES,'PromiseTimerModule')]:
        for alias in (module,'node:'+module):
            lines.append('declare module "'+alias+'" {')
            if module=='timers':lines+=['  export type Timeout = QapletTimeout;','  export type Immediate = QapletImmediate;']
            else:lines+=['  export type TimerOptions = QapletTimerOptions;']
            for name in entries:lines.append('  export const '+name+': '+signatures['node:'+module,name]+';')
            lines.append('  export interface '+interface+' {')
            for name in entries:lines.append('    '+name+': typeof '+name+';')
            lines+=['  }','  const defaultExport: '+interface+';','  export default defaultExport;','}']
    return '\n'.join(lines)+'\n'
