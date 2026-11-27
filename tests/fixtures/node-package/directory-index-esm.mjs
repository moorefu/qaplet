import jsIndex from 'index-fixture';
import jsonIndex from 'json-fixture' with { type: 'json' };
import explicitMain from 'main-fixture';

if (jsIndex !== 42) throw Error('ESM legacy directory lookup must prefer index.js');
if (jsonIndex !== 44) throw Error('ESM legacy directory lookup must fall back to index.json');
if (explicitMain !== 43) throw Error('An explicit extensionless main must keep its exact match');
