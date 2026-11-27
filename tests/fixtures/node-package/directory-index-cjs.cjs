if (require('index-fixture') !== 42 || require('./node_modules/index-fixture/') !== 42) {
  throw Error('CommonJS directory lookup must prefer index.js');
}
if (require('json-fixture') !== 44) throw Error('CommonJS directory lookup must fall back to index.json');
if (require('index-fixture/index') !== 11 || require('main-fixture') !== 43) {
  throw Error('An explicit extensionless file or main must keep its exact match');
}
