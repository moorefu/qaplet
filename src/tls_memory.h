/* SPDX-License-Identifier: MIT */
#ifndef QAPLET_TLS_MEMORY_H
#define QAPLET_TLS_MEMORY_H
#include <stddef.h>

#ifdef QAPLET_MBEDTLS_ALLOCATOR
#define MBEDTLS_PLATFORM_MEMORY
#define MBEDTLS_PLATFORM_FREE_MACRO qaplet_provider_free
#ifdef QAPLET_MBEDTLS_CLIENT
#define MBEDTLS_PLATFORM_CALLOC_MACRO qaplet_tls_calloc
#else
#define MBEDTLS_PLATFORM_CALLOC_MACRO qaplet_psa_calloc
#endif
#endif

#pragma GCC visibility push(hidden)
struct qaplet_runtime;
/* Process-wide PSA allocator charges, including block prefixes. Excludes
 * TLS/X.509 charges already in each runtime's native storage ledger. */
typedef struct {
  size_t live_bytes, peak_bytes;
} qaplet_provider_memory;
qaplet_provider_memory qaplet_psa_memory_snapshot(void);

/* Scope a synchronous provider call on the owner thread. Restore the
 * previous owner before yielding to the Loop or calling application code. */
struct qaplet_runtime *qaplet_tls_memory_swap(struct qaplet_runtime *);
void *qaplet_tls_calloc(size_t, size_t);
void *qaplet_psa_calloc(size_t, size_t);
void qaplet_provider_free(void *);
#pragma GCC visibility pop
#endif
