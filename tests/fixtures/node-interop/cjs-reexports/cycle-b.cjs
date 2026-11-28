exports.b = 2;
__exportStar(require('./cycle-a.cjs'), exports);
function __exportStar(source, target) {
  for (const name in source) target[name] = source[name];
}
