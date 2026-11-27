exports.a = 1;
__exportStar(require('./cycle-b.cjs'), exports);
__exportStar(require('./cycle-tail.cjs'), exports);
if (false) __exportStar(require('./cycle-missing.cjs'), exports);
function __exportStar(source, target) {
  for (const name in source) target[name] = source[name];
}
