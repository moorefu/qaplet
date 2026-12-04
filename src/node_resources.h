/* SPDX-License-Identifier: MIT */
#ifndef QAPLET_NODE_RESOURCES_H
#define QAPLET_NODE_RESOURCES_H
#include "runtime_internal.h"
qaplet_code qaplet_node_resources_configure(const qaplet_node_resource_limits *,qaplet_node_resource_limits *);
/* Each feature owns its records and passes its current accepted object count.
 * Snapshot dispatch copies JS references, so an unlinked record can retire
 * immediately; retained callback references remain in the engine heap charge.
 * Never hold the runtime mutex across allocation or a user callback. */
qaplet_code qaplet_node_listener_reserve(qaplet_runtime *,uint64_t object_current);
void qaplet_node_listener_retire(qaplet_runtime *);
qaplet_code qaplet_node_backing_reserve(qaplet_runtime *,uint64_t bytes);
void qaplet_node_backing_retire(qaplet_runtime *,uint64_t bytes);
/* Concrete combined metadata/backing acceptance holds the same mutex. */
qaplet_code qaplet_node_backing_reserve_locked(qaplet_runtime *,uint64_t bytes);
void qaplet_node_backing_retire_locked(qaplet_runtime *,uint64_t bytes);
JSValue qaplet_node_limit_error(JSContext *);
#endif
