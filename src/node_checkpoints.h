/* SPDX-License-Identifier: MIT */
#ifndef QAPLET_NODE_CHECKPOINTS_H
#define QAPLET_NODE_CHECKPOINTS_H
#include "runtime_internal.h"
typedef enum { QAPLET_NODE_CJS_ROOT, QAPLET_NODE_ESM_ROOT } qaplet_node_checkpoint_origin;
typedef enum { QAPLET_NODE_CHECKPOINT_COMPLETE, QAPLET_NODE_CHECKPOINT_PAUSED, QAPLET_NODE_CHECKPOINT_TERMINATED, QAPLET_NODE_CHECKPOINT_EXCEPTION } qaplet_node_checkpoint_state;
typedef struct {
  qaplet_node_checkpoint_state checkpoint;
  int root_pending, ledger_retained, completed_handoffs_eligible;
} qaplet_node_checkpoint_result;
qaplet_code qaplet_node_checkpoints_init(qaplet_runtime *);
void qaplet_node_checkpoints_discard(qaplet_runtime *);
void qaplet_node_checkpoints_dispose(qaplet_runtime *);
/* Root origin comes from the accepted format selector, never its extension. */
void qaplet_node_checkpoint_root(qaplet_runtime *,qaplet_node_checkpoint_origin);
qaplet_node_checkpoint_origin qaplet_node_checkpoint_entry_origin(qaplet_runtime *);
/* After successful delivery admission, before any user JS; no allocation/lock. */
void qaplet_node_checkpoint_delivery(qaplet_runtime *);
int qaplet_node_checkpoint_pending(qaplet_runtime *);
int qaplet_node_checkpoint_runnable(qaplet_runtime *);
qaplet_node_checkpoint_result qaplet_node_checkpoint_advance(qaplet_runtime *,uint64_t *,unsigned *);
/* Returns the existing category numbers 0 I/O, 1 timers, 2 immediates, 3 events,
 * or -1 when a logical round ends / a category quota holds the phase. */
int qaplet_node_phase_select(qaplet_runtime *,int,int,int,int,uint64_t *);
int qaplet_node_timer_phase_bound(qaplet_runtime *,uint64_t *,uint64_t *);
uint64_t qaplet_node_checkpoint_round(qaplet_runtime *);
void qaplet_node_checkpoint_yield(qaplet_runtime *);
#endif
