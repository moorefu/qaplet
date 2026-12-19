/* SPDX-License-Identifier: MIT */
#ifndef QAPLET_NET_SOCKET_H
#define QAPLET_NET_SOCKET_H
#include "runtime_internal.h"
#ifdef QAPLET_NET_SOCKET
#include <poll.h>

#define QAPLET_NET_MAX 64
#pragma GCC visibility push(hidden)
int qaplet_network_bind_socket(JSContext *, JSValueConst);
typedef struct {
  uint64_t sockets, tls, queued;
} qaplet_net_usage;
qaplet_net_usage qaplet_net_measure(const qaplet_runtime *);
void qaplet_net_shutdown(qaplet_runtime *);
void qaplet_net_probe(qaplet_runtime *);
int qaplet_net_ready_locked(qaplet_runtime *);
uint64_t qaplet_net_wait_locked(qaplet_runtime *, uint64_t);
int qaplet_net_private_fd_locked(qaplet_runtime *, int);
int qaplet_net_sleep_locked(qaplet_runtime *, struct pollfd *, nfds_t, int);
qaplet_code qaplet_net_handoff(qaplet_runtime *, uint64_t *);
#pragma GCC visibility pop
#endif
#endif
