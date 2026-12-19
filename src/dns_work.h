/* SPDX-License-Identifier: MIT */
#ifndef QAPLET_DNS_WORK_H
#define QAPLET_DNS_WORK_H
#include "runtime_internal.h"

/* Internal owner entry. The pool retains callback and returns its runtime-local
 * id for qaplet_native_work_cancel. Delivery follows native WorkPool conventions:
 * (null, {address, family}), ({gai, systemError}, undefined), or (null, undefined)
 * on cancellation. Stop/close discard undelivered results without calling JS. */
__attribute__((visibility("hidden")))
qaplet_code qaplet_dns_lookup(qaplet_runtime *, const char *, size_t, int family,
                              JSValueConst callback, uint64_t *id);
/* Private methods for the network_dns.js factory. */
__attribute__((visibility("hidden")))
int qaplet_network_bind_dns(JSContext *ctx, JSValueConst bindings);
#endif
