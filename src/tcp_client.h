/* SPDX-License-Identifier: MIT */
#ifndef QAPLET_TCP_CLIENT_H
#define QAPLET_TCP_CLIENT_H
#include "dns_work.h"
#include "tcp_transport.h"

/* Zero-init and keep at a stable address until retirement. */
typedef struct {
  qaplet_tcp socket;
  qaplet_tcp_owner owner;
} qaplet_tcp_client;

/* Call on the owner, unlocked, with the two unmodified qaplet_dns_lookup
 * callback arguments. DNS diagnostics remain in error. OK starts CONNECTING.
 * Drive socket with the normal locked transport steps and retire before close. */
__attribute__((visibility("hidden")))
qaplet_code qaplet_tcp_connect_dns(qaplet_runtime *, qaplet_tcp_client *, uint16_t port,
                                    JSValueConst error, JSValueConst result);
#endif
