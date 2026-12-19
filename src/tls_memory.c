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

/* A leaf lock keeps the pair coherent across runtimes. Never call the
 * provider, allocator or runtime while holding it. */
static pthread_mutex_t psa_mutex = PTHREAD_MUTEX_INITIALIZER;
static qaplet_provider_memory psa_memory;

qaplet_provider_memory qaplet_psa_memory_snapshot(void) {
  pthread_mutex_lock(&psa_mutex);
  qaplet_provider_memory result = psa_memory;
  pthread_mutex_unlock(&psa_mutex);
  return result;
}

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
  if (!owner) {
    pthread_mutex_lock(&psa_mutex);
    if (charge > SIZE_MAX - psa_memory.live_bytes) {
      pthread_mutex_unlock(&psa_mutex);
      free(block);
      return NULL;
    }
    psa_memory.live_bytes += charge;
    if (psa_memory.peak_bytes < psa_memory.live_bytes)
      psa_memory.peak_bytes = psa_memory.live_bytes;
    pthread_mutex_unlock(&psa_mutex);
  }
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
  else {
    pthread_mutex_lock(&psa_mutex);
    psa_memory.live_bytes -= block->allocation.charge;
    pthread_mutex_unlock(&psa_mutex);
    free(block);
  }
}
#endif
