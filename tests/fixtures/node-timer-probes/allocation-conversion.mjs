import { arm, forbidden } from 'host:timer-faults';

const delay = {
  valueOf() {
    return new Uint8Array(2 * 1024 * 1024).byteLength;
  }
};

arm();
try {
  setTimeout(forbidden, delay);
} catch {
  forbidden();
} finally {
  forbidden();
}
forbidden();
