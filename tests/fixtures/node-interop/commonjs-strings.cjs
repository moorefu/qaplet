globalThis.stringModuleEvaluations = (globalThis.stringModuleEvaluations || 0) + 1;
exports['naïve'] = 1;
module.exports['ni\u00f1o'] = 2;
const computed = 'über';
exports[computed] = 3;
if (false) exports.absentAtRuntime = 4;
Object.defineProperty(exports, 'defined', { value: 5, enumerable: true });
Object.defineProperty(exports, 'getter', { get() { return 6; }, enumerable: true });
