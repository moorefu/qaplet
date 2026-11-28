import * as extensionless from './reexport-format/extensionless.cjs';
import * as typed from './reexport-format/typed.cjs';
if (extensionless.value !== 3 || extensionless.default.value !== 3)
  throw new Error('extensionless CommonJS reexport was not recognized');
if (Object.hasOwn(typed, 'onlyLooksCjs') || typed.default.value !== 4)
  throw new Error('a package-declared ESM target was scanned as CommonJS');
