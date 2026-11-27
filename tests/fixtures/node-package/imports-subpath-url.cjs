const answer = require('#suffix');
if (answer.value !== 42 || answer !== require('imports-fixture/answer.cjs') ||
    require.resolve('#suffix') !== require.resolve('imports-fixture/answer.cjs')) {
  throw Error('A CommonJS imports redirect must resolve the external package URL pathname');
}
if (require('#encoded') !== 43 || require('imports-fixture/a b') !== 44) {
  throw Error('An imports redirect decodes the URL while ordinary CommonJS keeps extension search');
}
let missing;
try { require('#extensionless'); } catch (error) { missing = error; }
if (missing?.code !== 'MODULE_NOT_FOUND') throw Error('An imports redirect must use an exact file');
