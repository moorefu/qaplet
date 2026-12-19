// SPDX-License-Identifier: MIT
import http from 'node:http';
import https from 'node:https';
import {readFileSync} from 'node:fs';
import process from 'node:process';

const [url, pem] = process.argv.slice(2);
const secure = new URL(url).protocol === 'https:';
const options = {timeout: 5000, maxBodySize: 65536};
if (secure) options.ca = readFileSync(pem, 'utf8');
const request = (secure ? https : http).get(url, options, response => {
  console.log('HTTP', response.statusCode);
  response.on('data', data => process.stdout.write(data));
  response.on('end', () => console.log(''));
});
request.on('error', e => { console.error(e.message); process.exitCode = 1; });
