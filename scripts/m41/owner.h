/* SPDX-License-Identifier: MIT */
#ifdef M41_BOUNDED
#include "net_wait.h"
/* The probe has no other work. Stand in for drive() until the original
 * deadline while rechecking the full set on each early return. */
static int owner_wait(struct pollfd *fds, nfds_t count, int ms) {
  uint64_t target=stamp()+(uint64_t)ms*1000000;
  for (;;) {
    int rc=qaplet_net_wait(fds,count,ms);
    uint64_t now=stamp();
    if (rc || now>=target) return rc;
    ms=(int)((target-now+999999)/1000000);
  }
}
#else
#define owner_wait poll
#endif
