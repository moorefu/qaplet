/* SPDX-License-Identifier: MIT */
#include "runtime_internal.h"
#ifdef QAPLET_NET_SOCKET
#include "tls_memory.h"
#include <stdlib.h>

/* TLS and X.509 pass allocations to shared ASN.1 and zeroize/free helpers.
 * All provider objects use this prefix, but PSA core and drivers never
 * capture a runtime, even when called from inside a handshake. */
typedef union {
  max_align_t alignment;
  struct {
    qaplet_runtime *owner;
    size_t charge;
  } allocation;
} provider_block;

static _Thread_local qaplet_runtime *current_owner;

qaplet_runtime *qaplet_tls_memory_swap(qaplet_runtime *owner) {
  qaplet_runtime *previous = current_owner;
  current_owner = owner;
  return previous;
}

static void *allocate(qaplet_runtime *owner, size_t count, size_t size) {
  if (!count || !size || count > (SIZE_MAX - sizeof(provider_block)) / size)
    return NULL;
  size_t charge = sizeof(provider_block) + count * size;
  provider_block *block = owner ? qaplet_native_alloc(owner, charge) : calloc(1, charge);
  if (!block) return NULL;
  block->allocation.owner = owner;
  block->allocation.charge = charge;
  return block + 1;
}

void *qaplet_tls_calloc(size_t count, size_t size) {
  return current_owner ? allocate(current_owner, count, size) : NULL;
}

void *qaplet_psa_calloc(size_t count, size_t size) {
  return allocate(NULL, count, size);
}

void qaplet_provider_free(void *ptr) {
  if (!ptr) return;
  provider_block *block = (provider_block *)ptr - 1;
  if (block->allocation.owner)
    qaplet_native_free(block->allocation.owner, block, block->allocation.charge);
  else
    free(block);
}
#endif
