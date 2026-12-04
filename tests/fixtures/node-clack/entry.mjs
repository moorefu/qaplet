// SPDX-License-Identifier: MIT
import { CANCEL_SYMBOL, isCancel, path as pathPrompt } from '@clack/prompts';
import * as core from '@clack/core';
import fs, { existsSync, lstatSync, readdirSync, writeFileSync } from 'node:fs';
import path, { dirname, join } from 'node:path';
import process, { stdin, stdout } from 'node:process';
import readline, * as readlineExports from 'node:readline';
import { Readable, Writable } from 'node:stream';
import tty, { ReadStream, WriteStream } from 'node:tty';
import util, { stripVTControlCharacters, styleText } from 'node:util';
import { configure } from './wizard.mjs';

if (CANCEL_SYMBOL !== core.CANCEL_SYMBOL || isCancel !== core.isCancel || !isCancel(CANCEL_SYMBOL) ||
    typeof pathPrompt !== 'function' || fs.existsSync !== existsSync || fs.lstatSync !== lstatSync ||
    fs.readdirSync !== readdirSync || path.dirname !== dirname || path.join !== join ||
    util.stripVTControlCharacters !== stripVTControlCharacters || util.styleText !== styleText ||
    readlineExports.default !== readline || ['createInterface', 'emitKeypressEvents', 'moveCursor',
      'clearLine'].some((name) => typeof readline[name] !== 'function' || readline[name] !== readlineExports[name]) ||
    process !== globalThis.process || stdin !== process.stdin || stdout !== process.stdout ||
    !(stdin instanceof Readable) || !(stdout instanceof Writable) ||
    ReadStream !== tty.ReadStream || WriteStream !== tty.WriteStream ||
    (stdin.isTTY && !(stdin instanceof ReadStream)) || (stdout.isTTY && !(stdout instanceof WriteStream))) {
  throw new Error('Clack builtin identity mismatch');
}

export async function launch(observe = () => {}) {
  const watched = [
    [stdin, 'keypress'], [stdout, 'resize'],
    ...['SIGINT', 'SIGTERM', 'exit', 'unhandledRejection', 'uncaughtExceptionMonitor'].map((name) => [process, name]),
  ].map(([emitter, name]) => ({ emitter, name, before: emitter.listenerCount(name) }));
  const resize = () => {
    const [columns, rows] = stdout.getWindowSize();
    if (columns !== stdout.columns || rows !== stdout.rows) throw new Error('Clack received stale terminal dimensions');
    console.log(`CLACK-RESIZE ${columns}x${rows}`);
  };
  observe(0);
  stdout.on('resize', resize);
  try {
    const result = await configure(process.argv[2]);
    if (isCancel(result.value) && result.value === CANCEL_SYMBOL) console.log('CLACK-CANCEL-SYMBOL');
    console.log(result.status === 'stored' ? 'CONFIG-COMPLETE' : `CLACK-CANCEL ${result.cause}`);
  } catch (error) {
    const fields = Object.fromEntries(['code', 'errno', 'syscall', 'path', 'dest'].map((name) =>
      [name, { present: name in Object(error), value: error[name] }]));
    const evidence = { processPid: process.pid, name: error.name, isError: error instanceof Error, fields };
    writeFileSync('clack-error.json', `${JSON.stringify(evidence)}\n`);
    console.log(`CLACK-ERROR ${error.code} ${error.syscall} ${error.name}`);
    process.exitCode = 1;
  } finally {
    stdout.off('resize', resize);
    const remaining = watched.flatMap(({ emitter, name, before }) => {
      const after = emitter.listenerCount(name);
      return before === after ? [] : [`${name} ${before}→${after}`];
    });
    if (remaining.length) {
      throw new Error(`Clack listener baseline differs: ${remaining.join(', ')}`);
    }
    observe(1);
  }
}
