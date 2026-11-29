const check = (condition, message) => {
  if (!condition) throw new Error(message);
};

const target = {};
const descriptor = Object.getOwnPropertyDescriptor(Error, 'captureStackTrace');
check(typeof descriptor.value === 'function' && descriptor.value.name === 'captureStackTrace' &&
  descriptor.value.length === 2 &&
  descriptor.writable && descriptor.configurable && !descriptor.enumerable,
  'captureStackTrace has a non-enumerable static method descriptor');

function collect() {
  return Error.captureStackTrace(target);
}
check(collect() === undefined && /\bcollect\b/.test(target.stack) &&
  !/\bcaptureStackTrace\b/.test(target.stack), 'collect the caller frames');
const stack = Object.getOwnPropertyDescriptor(target, 'stack');
check(stack.configurable && !stack.enumerable, 'hide stack from enumeration');
target.stack = 'replacement';
check(target.stack === 'replacement', 'stack is writable');

const CapturedError = class CapturedError extends Error {
  constructor() {
    super('message');
    Error.captureStackTrace(this, CapturedError);
  }
};
function create() {
  return new CapturedError();
}
const error = create();
check(error instanceof Error && error.message === 'message' &&
  /\bcreate\b/.test(error.stack) && !/\bat (?:new )?CapturedError\b/.test(error.stack),
  'trim the constructor, keeping the caller and Error fields');

const skip = function duplicate() { Error.captureStackTrace(target, skip); };
const caller = function duplicate() { skip(); };
caller();
check((target.stack.match(/\bat duplicate\b/g) ?? []).length === 1,
  'match a frame by function identity');
Error.captureStackTrace(target, function absent() {});
check(!target.stack.includes('    at '), 'an absent cutoff leaves no frames');

const nonExtensible = Object.preventExtensions({ stack: 'original' });
const nonConfigurable = Object.defineProperty({}, 'stack', { value: 'original', writable: true });
for (const invalid of [undefined, null, 1, 'target', Object.freeze({}), nonExtensible, nonConfigurable]) {
  let rejected = false;
  try { Error.captureStackTrace(invalid); }
  catch (error) { rejected = error instanceof TypeError; }
  check(rejected, 'the target must accept the captured stack');
}
check(nonExtensible.stack === 'original' && nonConfigurable.stack === 'original',
  'refused capture preserves the original stack');

let rejectedConstructor = false;
try { Reflect.construct(Error.captureStackTrace, [target]); }
catch (error) { rejectedConstructor = error instanceof TypeError; }
check(rejectedConstructor, 'captureStackTrace is not a constructor');
