/* SPDX-License-Identifier: MIT */
#ifndef QAPLET_NET_SOCKET_H
#define QAPLET_NET_SOCKET_H
#include "runtime_internal.h"
#ifdef QAPLET_NET_SOCKET
#include <poll.h>

#define QAPLET_NET_MAX 64
#pragma GCC visibility push(hidden)
int qaplet_network_bind_socket(JSContext *, JSValueConst);
void qaplet_net_shutdown(qaplet_runtime *);
void qaplet_net_probe(qaplet_runtime *);
int qaplet_net_ready_locked(qaplet_runtime *);
uint64_t qaplet_net_wait_locked(qaplet_runtime *, uint64_t);
nfds_t qaplet_net_watch(qaplet_runtime *, struct pollfd *);
void qaplet_net_observe(qaplet_runtime *, const struct pollfd *);
qaplet_code qaplet_net_handoff(qaplet_runtime *, uint64_t *);
#pragma GCC visibility pop
#endif
#endif
