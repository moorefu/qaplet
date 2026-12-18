// SPDX-License-Identifier: MIT
const crypto = require('crypto');
if (require('node:crypto') !== crypto) throw Error('inconsistent crypto module');
const hex = crypto.createHash('sha256').update('abc').digest('hex');
if (hex !== 'ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad') throw Error('SHA-256');
console.log(hex);
