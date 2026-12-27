// SPDX-License-Identifier: MIT
if ('global' in globalThis || typeof global !== 'undefined')
  throw new Error('The Node global alias must be absent in ordinary mode');
