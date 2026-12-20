// SPDX-License-Identifier: MIT
import axios from 'axios';
import process from 'node:process';

const url = 'http://127.0.0.1:' + process.argv[2] + '/';
const reply = await axios.get(url, {proxy: false, responseType: 'text'});
console.log(reply.data);
