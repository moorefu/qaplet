/* SPDX-License-Identifier: MIT */
#ifndef QAPLET_TCP_TRANSPORT_H
#define QAPLET_TCP_TRANSPORT_H
#include "qaplet.h"
#include <poll.h>

/* Single owner. Keep the ledger adapter alive until the last close. The
 * admission check, socket creation and accounting form one critical section.
 * No callback may reenter. Each socket needs a handle and a watch. Moving
 * fd 0..2 also needs one temporary handle (watched = 0). */
typedef struct {
  void *context;
  qaplet_code (*room)(void *);
  void (*acquired)(void *, int watched);
  void (*retired)(void *, int watched, int close_error);
  uint64_t block_bytes;
} qaplet_tcp_owner;

typedef enum {
  QAPLET_TCP_NEW, QAPLET_TCP_LISTENING, QAPLET_TCP_CONNECTING, QAPLET_TCP_CONNECTED,
  QAPLET_TCP_FAILED, QAPLET_TCP_CANCELLED, QAPLET_TCP_CLOSED
} qaplet_tcp_state;

/* Zero-initialize once. Never copy or reuse a live or terminal socket.
 * The fd is borrowed for polling only. Discard watches on retirement. */
typedef struct {
  const qaplet_tcp_owner *owner;
  qaplet_tcp_state state;
  int fd, error, close_error;
  uint16_t port; /* host order, listener only */
  int read_eof, write_shutdown;
} qaplet_tcp;

#pragma GCC visibility push(hidden)
#ifdef QAPLET_TCP_M2
/* Call transport steps on the Loop owner with the runtime mutex held.
 * Release it for poll. The owner must cancel on stop/deadline, discard
 * stale readiness and retire every socket before Loop shutdown. */
qaplet_tcp_owner qaplet_tcp_m2_locked(qaplet_runtime *);
#endif

/* Only 127.0.0.1. Listen binds port zero. Every successful start, even an
 * immediate connect, is CONNECTING until finish checks POLLOUT and SO_ERROR.
 * Feed finish only the current watch's actual revents. */
qaplet_code qaplet_tcp_listen(qaplet_tcp *, const qaplet_tcp_owner *);
qaplet_code qaplet_tcp_connect(qaplet_tcp *, const qaplet_tcp_owner *, uint16_t port);
/* Borrow the resolved address for this call only. Never fall back to a
 * different destination on a family or address mismatch. */
qaplet_code qaplet_tcp_connect_address(qaplet_tcp *, const qaplet_tcp_owner *, int family,
                                        const char *address, size_t length, uint16_t port);
#if defined(QAPLET_M4_TLS) && defined(QAPLET_PSA_PROVIDER) && \
    defined(QAPLET_NODE_CRYPTO) && defined(QAPLET_TCP_M2)
/* Numeric client path only. The original probe API stays loopback-only. */
qaplet_code qaplet_tcp_connect_numeric(qaplet_tcp *, const qaplet_tcp_owner *,
                                        const char *, size_t, uint16_t);
#endif
qaplet_code qaplet_tcp_finish(qaplet_tcp *, short revents);
/* RESOURCE_LIMIT leaves peer NEW. If accept4 already consumed a connection
 * before low-fd relocation ran out of capacity, that connection is closed.
 * A retry can accept only a remaining or new connection. */
qaplet_code qaplet_tcp_accept(const qaplet_tcp *listener, qaplet_tcp *peer);
/* Listener/connecting interest is implicit. For a stream request POLLIN
 * only with read capacity, POLLOUT only with outstanding bytes. */
struct pollfd qaplet_tcp_watch(const qaplet_tcp *, short wanted);

/* One nonblocking attempt per call. No retained buffers. Pass the shared
 * remaining pump bytes. Only actual progress debits them. On BUSY from
 * accept/read/write/shutdown, errno distinguishes waiting for readiness
 * (EAGAIN/EWOULDBLOCK) from rescheduling after EINTR. RESOURCE_LIMIT on
 * read/write yields to a fresh budget. OK + 0 read means EOF.
 * Shutdown after the caller's final byte. A peer FIN does not prevent writes. */
qaplet_code qaplet_tcp_read(qaplet_tcp *, void *, size_t, uint64_t *, size_t *);
qaplet_code qaplet_tcp_write(qaplet_tcp *, const void *, size_t, uint64_t *, size_t *);
qaplet_code qaplet_tcp_shutdown_write(qaplet_tcp *);
/* Both cleanup calls preserve the first terminal state. They report the
 * close result, including any earlier close error, without retrying. */
qaplet_code qaplet_tcp_close(qaplet_tcp *);
qaplet_code qaplet_tcp_cancel(qaplet_tcp *);
#pragma GCC visibility pop
#endif
