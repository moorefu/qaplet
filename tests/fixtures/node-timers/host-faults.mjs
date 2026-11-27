import { arm, fault, forbidden, mode } from 'host:timer-faults';

function unused() {
  forbidden();
}

try {
  if (mode === 'allocation') {
    arm();
    setTimeout(unused, 1000);
  } else {
    setTimeout(unused, 1000);
    fault();
  }
} catch {
  forbidden();
} finally {
  forbidden();
}
forbidden();
