/* SPDX-License-Identifier: MIT */
#ifndef QAPLET_NET_WAIT_H_
#define QAPLET_NET_WAIT_H_
#include <poll.h>
#ifdef __COSMOPOLITAN__
#include "libc/dce.h"
#endif

/* Owner's wait only. With pinned Cosmo 5.1 on Windows, poll() with more
 * than 63 watches can spend an idle timeout spinning. Always sample all
 * descriptors before sleeping, then wait on the waker and leading watches
 * for at most 4 ms. drive() rechecks clocks, cancellation and readiness
 * after every return, including an early timeout. Never hide stale tail
 * flags: the full zero-time sample must have returned no events.
 * The sweep also runs before sleeping on a busy leading set. */
static inline int qaplet_net_wait(struct pollfd *fds, nfds_t n, int ms) {
#ifdef __COSMOPOLITAN__
  if (IsWindows() && n > 63 && ms != 0) {
    int ready = poll(fds, n, 0);
    if (ready) return ready;
    return poll(fds, 63, ms < 0 || ms > 4 ? 4 : ms);
  }
#endif
  return poll(fds, n, ms);
}
#endif
