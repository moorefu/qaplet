/* SPDX-License-Identifier: MIT */
#ifndef QAPLET_CRYPTO_SHA256_H
#define QAPLET_CRYPTO_SHA256_H

#include <stddef.h>
#include <stdint.h>
#ifdef QAPLET_PSA_PROVIDER
#include <psa/crypto.h>
#else
#include <third_party/mbedtls/sha256.h>
#endif

/* Private, caller-owned storage. Init starts a fresh stream without reading
 * prior contents. Only an active stream accepts update or finish. Finish,
 * any error and clear end the stream. Clear is safe to repeat. */
typedef struct {
  uint64_t bytes;
#ifdef QAPLET_PSA_PROVIDER
  psa_hash_operation_t backend;
#else
  mbedtls_sha256_context backend;
#endif
  int active;
} qaplet_sha256;

/* Return zero on success. Keep input and output separate from the context.
 * Data may be NULL for size zero. At most 2^61 - 1 bytes per stream. */
int qaplet_sha256_init(qaplet_sha256 *ctx);
int qaplet_sha256_update(qaplet_sha256 *ctx, const void *data, size_t size);
int qaplet_sha256_finish(qaplet_sha256 *ctx, unsigned char out[32]);
void qaplet_sha256_clear(qaplet_sha256 *ctx);

#endif
