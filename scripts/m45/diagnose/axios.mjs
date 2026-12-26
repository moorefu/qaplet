// SPDX-License-Identifier: MIT
import load from './load.cjs';
import {readFileSync} from 'node:fs';
import process from 'node:process';

const [runtime, mode, spec, base, secure] = process.argv.slice(2);
const direct = spec === 'axios/unsafe/adapters/fetch.js';
const ca = readFileSync('issuer.pem', 'utf8');

function errorInfo(e) {
  return {error: String(e), code: e.code, stack: e.stack, cause: String(e.cause), causeCode: e.cause?.code,
    isAxiosError: e.isAxiosError, status: e.response?.status, body: e.response?.data};
}

async function run() {
  let client;
  try {
    client = mode === 'esm' ? (await import(spec)).default : load(spec);
    if (typeof client !== 'function' || (!direct && client.VERSION !== '1.13.2')) {
      throw new Error('Unexpected export');
    }
  } catch (e) {
    console.log(JSON.stringify({test:'load', passed:false, ...errorInfo(e)}));
    return;
  }
  console.log(JSON.stringify({test:'load', passed:true, version:client.VERSION}));
  if (runtime === 'node') {
    // The Node control uses a disposable process. Its Fetch ignores the ca extension.
    (await import('node:tls')).setDefaultCACertificates([ca]);
  }
  for (const test of ['get', 'post', 'headers', 'status', 'disconnect', 'timeout', 'abort', 'https', 'reject']) {
    const result = {test, passed:false};
    let timer;
    try {
      const config = {
        url: base + '/' + test, method:'get', responseType:'text',
        adapter:'fetch', proxy:false, headers:{}, validateStatus: status => status === 200
      };
      if (test === 'post') Object.assign(config, {method:'post', data:'hello'});
      if (test === 'headers') config.headers['X-Probe'] = 'sent';
      if (test === 'timeout') config.timeout = 150;
      if (test === 'abort') {
        const ctl = new AbortController();
        config.signal = ctl.signal;
        timer = setTimeout(() => ctl.abort(), 150);
      }
      if (test === 'https' || test === 'reject') {
        config.url = secure + '/' + test;
        config.fetchOptions = {ca, redirect:'error'};
        if (test === 'reject') {
          if (runtime === 'node') config.url = config.url.replace('localhost', '127.0.0.1');
          else config.fetchOptions.ca = readFileSync('untrusted.pem', 'utf8');
        }
      }
      const response = await client(config);
      result.status = response.status;
      result.body = response.data;
      result.header = response.headers.get('x-reply');
      result.passed = ['get','headers','post','https'].includes(test) && result.status === 200 &&
        result.body === (test === 'post' ? 'hello' : 'ok') &&
        (test !== 'headers' || result.header === 'sent');
    } catch (e) {
      Object.assign(result, errorInfo(e));
      if (e.isAxiosError) {
        if (test === 'status') result.passed = e.code === 'ERR_BAD_REQUEST' &&
          result.status === 418 && result.body === 'teapot';
        if (test === 'timeout') result.passed = e.code === 'ETIMEDOUT';
        if (test === 'abort') result.passed = e.code === 'ERR_CANCELED' && e.__CANCEL__ === true;
        if (test === 'disconnect') result.passed = e.code === 'ERR_NETWORK' && !e.response;
        if (test === 'reject') result.passed = !e.response && e.code === 'ERR_NETWORK' &&
          (runtime === 'node'
            ? e.cause?.code === 'ERR_TLS_CERT_ALTNAME_INVALID'
            : e.cause?.code === 'ERR_SOCKET' &&
              e.cause.message === 'TLS handshake or certificate verification failed');
      }
    } finally {
      clearTimeout(timer);
    }
    console.log(JSON.stringify(result));
  }
}

await run();
