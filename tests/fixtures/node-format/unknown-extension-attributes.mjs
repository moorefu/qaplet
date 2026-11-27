const failures = [];
for (const target of ['./unknown-extensions/empty.xyz', './unknown-extensions/throw.xyz']) {
  for (const [label, options] of [
    ['absent', undefined],
    ['json', { with: { type: 'json' } }],
    ['unknown', { with: { unexpected: 'value' } }],
  ]) {
    let error;
    try {
      await import(target, options);
    } catch (caught) {
      error = caught;
    }
    if (!(error instanceof TypeError) || error.code !== 'ERR_UNKNOWN_FILE_EXTENSION') {
      failures.push(`${target} ${label}: ${error?.name} ${error?.code}`);
    }
  }
}
if (globalThis.unknownExtensionBody !== undefined) failures.push('unsupported source executed');
if (failures.length) throw new Error(failures.join('\n'));
