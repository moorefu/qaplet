import { query } from 'host:capabilities';
import { isBuiltin } from 'node:module';
if (!isBuiltin('module')) throw new Error('provider');
query();
