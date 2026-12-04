for (const request of ['./library/.', './library/part/..', './library/', __dirname + '/library/.']) {
  const selected = require(request);
  if (selected !== 'directory') throw Error(request + ' selected ' + selected);
  if (require.resolve(request) !== require.resolve('./library/index.js')) {
    throw Error(request + ' resolved outside the directory');
  }
}
if (require('./library') !== 'sibling') throw Error('Ordinary lookup must still search extensions');
if (process.platform === 'win32') {
  for (const request of ['.\\library\\.', '.\\library\\']) {
    if (require(request) !== 'sibling') throw Error(request + ' must still search extensions');
  }
}
