import jsIndex from 'index-fixture';
import explicitMain from 'main-fixture';

if (jsIndex !== 42) throw Error('ESM legacy directory lookup must prefer index.js');
if (explicitMain !== 43) throw Error('An explicit extensionless main must keep its exact match');
