'use strict';
const { createInterface } = require('node:readline');
const { writeFileSync } = require('node:fs');
const input = createInterface({ input: process.stdin, output: process.stdout, terminal: false });
const lines = [];
input.on('line', line => lines.push(line));
input.on('close', () => writeFileSync('result.json', JSON.stringify(lines) + '\n'));
