// SPDX-License-Identifier: MIT
import ky from 'ky';
import process from 'node:process';

const url = 'http://127.0.0.1:' + process.argv[2] + '/';
console.log(await ky.get(url, {retry: 0}).text());
