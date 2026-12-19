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
  size_t digest_size;
#else
  mbedtls_sha256_context backend;
#endif
  int active;
} qaplet_hash;

/* SHA-2 output width in bits. Only PSA supports 384 and 512. All streams
 * share the 2^61 - 1 byte limit. Finish returns bytes written or -1. */
int qaplet_hash_init(qaplet_hash *ctx, unsigned bits);
int qaplet_hash_update(qaplet_hash *ctx, const void *data, size_t size);
int qaplet_hash_finish(qaplet_hash *ctx, unsigned char *out, size_t capacity);
void qaplet_hash_clear(qaplet_hash *ctx);

/* Fixed-width adapter for QJB and other SHA-256 consumers. */
typedef qaplet_hash qaplet_sha256;

/* Return zero on success. Keep input and output separate from the context.
 * Data may be NULL for size zero. At most 2^61 - 1 bytes per stream. */
int qaplet_sha256_init(qaplet_sha256 *ctx);
int qaplet_sha256_update(qaplet_sha256 *ctx, const void *data, size_t size);
int qaplet_sha256_finish(qaplet_sha256 *ctx, unsigned char out[32]);
void qaplet_sha256_clear(qaplet_sha256 *ctx);

#endif
