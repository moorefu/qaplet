/* SPDX-License-Identifier: MIT */
#ifndef QAPLET_NT_COMPLETION_H_
#define QAPLET_NT_COMPLETION_H_

#if defined(__COSMOPOLITAN__) && defined(__x86_64__)
#include <stddef.h>
#include <stdint.h>
#include "libc/nt/enum/wait.h"
#include "libc/nt/iocp.h"
#include "libc/nt/runtime.h"

/* Private Windows-only primitive. The caller guards execution with IsWindows().
 * Reserve key zero and NULL OVERLAPPED for control. Stop and join producers
 * before closing the port. Only the owner dequeues and retires requests. */
struct qaplet_nt_packet {
  struct NtOverlapped *operation;
  uint64_t key;
  uint32_t bytes;
  uint32_t error;
};

static inline int qaplet_nt_post(int64_t port) {
  return PostQueuedCompletionStatus(port, 0, 0, NULL);
}

/* 1 packet (including failed I/O), 0 timeout, -1 port failure. A timeout
 * retires nothing. A failed operation still owns a packet and its storage
 * must remain live until dequeue, even after CancelIoEx or closesocket. */
static inline int qaplet_nt_take(int64_t port, uint32_t ms,
                                 struct qaplet_nt_packet *p) {
  *p = (struct qaplet_nt_packet){0};
  if (GetQueuedCompletionStatus(port, &p->bytes, &p->key, &p->operation, ms))
    return 1;
  p->error = GetLastError();
  if (p->operation) return 1;
  return p->error == kNtWaitTimeout ? 0 : -1;
}
#endif
#endif
