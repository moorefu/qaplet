// SPDX-License-Identifier: MIT
import {openResource} from 'qaplet:fs';
import index from './asset-index.mjs';

const embedded = await openResource(index, 'data');
try {
  const external = await openResource(index.sidecar, 'data');
  try {
    const [first, last] = await Promise.all([
      embedded.read(0n, 4n),
      external.readAt(BigInt(external.size) - 4n, 8n)
    ]);
    console.log(JSON.stringify({embedded: first.toString('hex'), external: last.toString('hex'),
      locations: [embedded.info.external, external.info.external]}));
  } finally {
    await external.close();
  }
} finally {
  await embedded.close();
}
