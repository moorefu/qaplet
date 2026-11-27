const json = {with: {type: 'json'}};

function checkValue(read, expected, label) {
  const value = read !== null && typeof read === 'object' ? read.value : read;
  if (value !== expected) throw new Error(`Wrong JSON value for ${label}`);
}

function checkError(error, label) {
  if (!(error instanceof SyntaxError) || 'code' in error || 'syscall' in error) {
    throw new Error(`Wrong JSON parse error for ${label}`, {cause: error});
  }
}

async function verify() {
  const values = [
    ['bom', 'bom'], ['double-bom', 1], ['utf8-in-string', '\ufffd'.repeat(4)],
    ['lone-surrogate', '\ud800'], ['scalar-null', null], ['scalar-number', 42], ['scalar-string', 'hello'],
  ];
  const invalid = ['utf8-outside', 'truncated-string', 'embedded-nul', 'utf16le', 'trailing'];
  for (const [name, value] of values) {
    const file = `./${name}.json`;
    if (name !== 'double-bom') checkValue(require(file), value, `require ${name}`);
    checkValue((await import(file + '?independent', json)).default, value, `import ${name}`);
  }
  for (const name of [...invalid, 'double-bom']) {
    const file = `./${name}.json`;
    let error;
    try { require(file); } catch (caught) { error = caught; }
    checkError(error, `require ${name}`);
    if (name === 'double-bom') continue;
    error = undefined;
    try { await import(file + '?independent', json); } catch (caught) { error = caught; }
    checkError(error, `import ${name}`);
  }
}

verify();
