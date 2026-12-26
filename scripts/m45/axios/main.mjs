// SPDX-License-Identifier: MIT
import process from 'node:process';
import load from './load.cjs';

const [runtime, mode, spec, base, secure] = process.argv.slice(2);
if (!['node', 'candidate'].includes(runtime) || mode !== 'cjs' ||
    spec !== 'axios/dist/browser/axios.cjs' ||
    !/^http:\/\/127\.0\.0\.1:\d+$/.test(base) || !/^https:\/\/localhost:\d+$/.test(secure)) {
  throw new Error('Expected the Axios browser export and local test peers');
}

// Run the ten existing controls in this same process and package.
await import('./axios.mjs');

const axios = load(spec);
const data = {message: '你好', items: [1, true, null]};
const response = await axios.post(base + '/json', data, {
  adapter: 'fetch', proxy: false, responseType: 'json', fetchOptions: {redirect: 'error'}
});
console.log(JSON.stringify({test: 'json', status: response.status,
  contentType: response.headers.get('content-type'), body: response.data}));
