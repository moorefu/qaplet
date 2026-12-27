// SPDX-License-Identifier: MIT
/// <reference path="../../../types/installer/qaplet-fs.d.ts" />
import fs, {openResource, type Resource} from 'qaplet:fs';

export async function consume(index: unknown) {
  const resource = await openResource(index, 'data', {positional: true});
  try {
    const offset: bigint = resource.info.offset;
    const bytes: QapletBuffer = await resource.read(0n, Math.min(resource.info.size, 65536));
    let total = 0;
    for await (const chunk of resource.stream(0, BigInt(resource.info.size))) total += chunk.byteLength;
    return {offset, bytes, total};
  } finally {
    await resource.close();
  }
}

function invalid(resource: Resource) {
  // @ts-expect-error The external filename is fixed.
  fs.openResource({}, 'data', {path: 'file'});
  // @ts-expect-error The metadata is immutable.
  resource.info.size = 100;
  // @ts-expect-error No writable mapped memory is returned.
  resource.mmap();
  // @ts-expect-error Physical offsets must not silently lose precision.
  const offset: number = resource.info.offset;
  // @ts-expect-error Range parameters are not strings.
  resource.read('42', 1);
}
