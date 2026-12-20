// SPDX-License-Identifier: MIT
import undici from 'undici';
import process from 'node:process';

const url = 'http://127.0.0.1:' + process.argv[2] + '/';
const reply = await undici.request(url);
console.log(await reply.body.text());
