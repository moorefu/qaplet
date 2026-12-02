/* SPDX-License-Identifier: MIT */
#ifndef QAPLET_IO_INTERNAL_H
#define QAPLET_IO_INTERNAL_H
#include "runtime_internal.h"
#include <poll.h>
/* Owned pipe adapter. Child ends are returned to ProcessHost's existing
 * inheritance/rollback owner; parent ends belong exclusively to this module. */
qaplet_code qaplet_io_pipe(qaplet_runtime *,int,qaplet_io_endpoint *,int *,int64_t *,qaplet_process_status *);
void qaplet_stdio_classify(uint32_t,qaplet_stdio_info *,int *,int64_t *,uint32_t *,int,int *);
int qaplet_io_standard_locked(qaplet_runtime *,uint32_t,qaplet_io_endpoint *,qaplet_stdio_info *);
int qaplet_io_inherit_standard_locked(qaplet_runtime *,uint32_t,int *,int64_t *);
qaplet_code qaplet_io_node_raw(qaplet_runtime *,const qaplet_io_endpoint *,int,int *,qaplet_tty_status *);
int qaplet_io_node_terminal_pending(qaplet_runtime *,const qaplet_io_endpoint *);
qaplet_code qaplet_io_node_observe_resize(qaplet_runtime *,const qaplet_io_endpoint *,qaplet_tty_status *);
uint64_t qaplet_io_node_resize_wait_locked(qaplet_runtime *,uint64_t);
/* Concrete managed-warning payload handoff. Owner only, Runtime mutex free.
 * prepare preflights metadata plus caller allocations and initializes only the
 * existing operation table. The transferred buffer must be a whole allocation
 * from qaplet_native_alloc. Failure leaves it caller-owned; success transfers
 * ownership and its already-held operation-data reservation to the ordinary IO
 * physical-retirement path, with no second copy or second data charge.
 * A disabled write claims the same resources at admission. The owner must
 * start it before physical issue, or cancel it when output is suppressed. */
qaplet_code qaplet_io_prepare_owned_write(qaplet_runtime *,size_t);
qaplet_code qaplet_io_write_owned(qaplet_runtime *,const qaplet_io_endpoint *,unsigned char *,size_t,int enabled,qaplet_io_operation *);
qaplet_code qaplet_io_start_owned_write(qaplet_runtime *,const qaplet_io_operation *);
/* Issue only this approved write with the caller's remaining pump budget. */
void qaplet_io_pump_owned_write(qaplet_runtime *,const qaplet_io_operation *,uint64_t *);
/* A Node child read can defer when completed helpers still hold capacity.
 * A retry has no native admission, token, or data reservation yet. */
qaplet_code qaplet_io_read_node(qaplet_runtime *,const qaplet_io_endpoint *,size_t,qaplet_io_operation *,int *retry);
qaplet_code qaplet_io_prepare_standard_write(qaplet_runtime *,const qaplet_io_endpoint *,const void *,size_t,qaplet_io_operation *);
qaplet_code qaplet_io_start_standard_write(qaplet_runtime *,const qaplet_io_operation *);
/* Finish one internally owned write before exceptional application teardown.
 * No JS handoff, general completion callback, allocation or logical release.
 * Synchronous teardown stays within the active execution deadline; native
 * waits recheck stop/deadline without running other accepted work. */
qaplet_code qaplet_io_finish_owned_write(qaplet_runtime *,const qaplet_io_operation *);
const char *qaplet_io_standard_backend_locked(qaplet_runtime *,uint32_t,qaplet_stdio_info *,int *,int *,const char **);
int qaplet_io_ended_locked(qaplet_runtime *,const qaplet_io_endpoint *);
void qaplet_io_detach_locked(qaplet_runtime *,const qaplet_io_endpoint *);
void qaplet_io_shutdown(qaplet_runtime *,int closing);
void qaplet_io_collect(qaplet_runtime *);
unsigned qaplet_io_pump(qaplet_runtime *,uint64_t *);
int qaplet_io_ready_locked(qaplet_runtime *);
/* Native requests accepted from JS after this pump's issue phase must be
 * issued before sleeping. POSIX EAGAIN pipes still wait for fd readiness. */
int qaplet_io_issuable_locked(qaplet_runtime *);
int qaplet_io_cancel_retry_locked(qaplet_runtime *);
int qaplet_io_referenced_locked(qaplet_runtime *);
unsigned qaplet_io_handoff(qaplet_runtime *,uint64_t);
/* Release JS handoffs after the complete Promise jobs checkpoint. No JS. */
void qaplet_io_js_checkpoint(qaplet_runtime *);
/* Acceptance mutex held. Stable scratch belongs to the owner drive. */
struct pollfd *qaplet_io_poll_locked(qaplet_runtime *,nfds_t *);
#endif
