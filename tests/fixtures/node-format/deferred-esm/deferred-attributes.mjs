for (const extension of ['wasm', 'ts', 'node']) {
  for (const options of [undefined, {with: {type: 'json'}}, {with: {type: 'text'}}]) {
    try {
      await import('./deferred.' + extension, options);
    } catch (error) {
      if (error instanceof TypeError && error.code === 'ERR_QAPLET_UNSUPPORTED') continue;
      throw error;
    }
    throw new Error(`Unsupported ${extension} file loaded`);
  }
}
