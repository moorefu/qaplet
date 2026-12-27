// Run with --compat=node for console output. The assertions use engine intrinsics.
const failures = [];
function check(value, label) {
  if (!value) failures.push(label);
}

function throws(action, constructor, label) {
  try {
    action();
    failures.push(label);
  } catch (error) {
    check(error instanceof constructor, label);
  }
}

class SynchronousThenables extends Promise {
  static resolve(value) {
    return { then(accept, reject) { accept(value); reject("late"); } };
  }
}
const results = await SynchronousThenables.allSettled([10, 20]);
check(results.length === 2 && results.every((r, i) =>
  r.status === "fulfilled" && r.value === (i + 1) * 10), "allSettled first resolution wins");

const descriptor = Object.getOwnPropertyDescriptor(Iterator.prototype, "constructor");
check(descriptor.get !== descriptor.set && descriptor.get.call({}) === Iterator,
  "Iterator constructor accessors");

let closed = 0;
const helper = Iterator.from({
  next() { throw new Error("unexpected advance"); },
  return() {
    closed++;
    check(helper.next().done, "unstarted helper is complete during close");
    return { done: true };
  }
}).map(value => value);
check(helper.return().done && helper.return().done && closed === 1, "close exactly once");

for (const [Target, Source] of [[BigInt64Array, Uint8Array], [Uint8Array, BigUint64Array]]) {
  throws(() => new Target(new Source()), TypeError, "empty constructor " + Target.name);
  throws(() => new Target().set(new Source()), TypeError, "empty set " + Target.name);
}

const receiver = new Proxy({ x: 1 }, { defineProperty() { return false; } });
throws(() => { receiver.x = 2; }, TypeError, "strict assignment propagates rejection");
check(Reflect.set(receiver, "x", 2) === false, "Reflect.set reports failure without throwing");
Function("obj", "obj.x = 2")(receiver);
const array = new Proxy([1], { defineProperty() { return false; } });
throws(() => array.copyWithin(0, 0), TypeError, "built-in assignment propagates rejection");
check(receiver.x === 1, "failed assignment leaves receiver intact");

if (failures.length) throw new Error(failures.join(", "));
console.log("quickjs-refresh ok");
