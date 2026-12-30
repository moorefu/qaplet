// SPDX-License-Identifier: MIT
// Same native harness and 12 MiB Runtime as tests/fixtures/m7/runtime.mjs.
import {onEvent} from 'qaplet:events';
import {openResource} from 'qaplet:fs';
import {configureLimits, inspectSync} from 'qaplet:archive';
import index from './asset-index.mjs';

const reader = await openResource(index, 'data');
const action = await new Promise(resolve => onEvent(({payload}) => resolve(String.fromCharCode(...payload))));
const peer = action === 'continue';
configureLimits({maxEntries:peer ? 2 : 1});
if (peer) {
  if (inspectSync(reader).files !== 2) throw Error('Peer lost its archive');
  await reader.close();
} else {
  const signal = {aborted:false};
  try {
    inspectSync(reader, {signal, onEntry() {
      if (action === 'cancel') signal.aborted = true;
      if (action === 'abandon') throw Error('Abandoned resource');
      if (action === 'exhaust') globalThis.hold = new Uint8Array(16 * 1024 * 1024);
    }});
    throw Error('Expected interruption');
  } catch (e) {
    if (action !== 'cancel' || e.code !== 'ABORT_ERR') throw e;
  }
  if (reader.resourceUsage().active) throw Error('Active after interruption');
  try {
    inspectSync(reader);
    throw Error('Forgot instance budget');
  } catch (e) {
    if (e.code !== 'ERR_ARCHIVE_LIMIT') throw e;
  }
  await reader.close();
}
