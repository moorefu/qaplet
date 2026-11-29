'use strict';
const { format, stripVTControlCharacters, styleText } = require('node:util');
const { writeFileSync } = require('node:fs');

const styled = styleText(['bold', 'red'], 'héllo', { validateStream: false });
const plain = stripVTControlCharacters(styled);
writeFileSync('result.json', JSON.stringify({ styled, plain, formatted: format('%s=%d', 'count', 2) }) + '\n');
console.log('output %s', plain);
console.info('info %d', 2);
console.debug('debug %j', { status: true });
console.warn('warning %s', plain);
console.error('error %d', 3);
