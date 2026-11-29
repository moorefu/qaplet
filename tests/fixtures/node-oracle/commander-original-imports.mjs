import { Command } from 'commander';
import childProcess from 'node:child_process';
import { EventEmitter } from 'node:events';
import fs from 'node:fs';
import path from 'node:path';
import process from 'node:process';
import { stripVTControlCharacters } from 'node:util';

process.stdout.write(JSON.stringify({
  commandIsEmitter: new Command() instanceof EventEmitter,
  childSpawn: typeof childProcess.spawn,
  childClass: typeof childProcess.ChildProcess,
  fs: typeof fs.statSync,
  path: typeof path.resolve,
  util: stripVTControlCharacters('\x1b[31mactive\x1b[0m'),
  release: process.release.name,
  runtimeVersion: process.version,
  node: process.versions.node,
  qaplet: process.versions.qaplet,
  quickjs: process.versions.quickjs,
}) + '\n');
