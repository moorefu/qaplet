/* SPDX-License-Identifier: MIT */
#include "crypto_sha256.h"
#ifdef QAPLET_PSA_PROVIDER
#include "crypto_provider.h"
#endif

void qaplet_hash_clear(qaplet_hash *ctx) {
  if (!ctx) return;
#ifdef QAPLET_PSA_PROVIDER
  if (ctx->active) psa_hash_abort(&ctx->backend);
  ctx->backend = psa_hash_operation_init();
  ctx->digest_size = 0;
#else
  mbedtls_sha256_free(&ctx->backend);
#endif
  ctx->bytes = 0;
  ctx->active = 0;
}

int qaplet_hash_init(qaplet_hash *ctx, unsigned bits) {
  if (!ctx) return -1;
#ifdef QAPLET_PSA_PROVIDER
  /* QJB may clear the stream even when provider initialization fails. */
  *ctx = (qaplet_hash){.backend = psa_hash_operation_init()};
  psa_algorithm_t alg = qaplet_crypto_hash_algorithm((qaplet_crypto_hash)bits);
  if (!alg || qaplet_crypto_init()) return -1;
  if (psa_hash_setup(&ctx->backend, alg) != PSA_SUCCESS) {
    psa_hash_abort(&ctx->backend);
    return -1;
  }
  ctx->digest_size = PSA_HASH_LENGTH(alg);
#else
  mbedtls_sha256_init(&ctx->backend);
  if (bits != 256) {
    qaplet_hash_clear(ctx);
    return -1;
  }
  if (mbedtls_sha256_starts_ret(&ctx->backend, 0)) {
    qaplet_hash_clear(ctx);
    return -1;
  }
#endif
  ctx->bytes = 0;
  ctx->active = 1;
  return 0;
}

int qaplet_hash_update(qaplet_hash *ctx, const void *data, size_t size) {
  const unsigned char *p = data;
  if (!ctx || !ctx->active) return -1;
  /* The final bit count must fit in 64 bits. Check before reading any data. */
  if ((!data && size) || size > UINT64_MAX / 8 - ctx->bytes) goto fail;
  ctx->bytes += size;
#ifdef QAPLET_PSA_PROVIDER
  if (size && psa_hash_update(&ctx->backend, p, size) != PSA_SUCCESS) goto fail;
#else
  while (size) {
    /* This backend adds only the low 32 bits of each update length. */
    size_t n = size > UINT32_MAX ? UINT32_MAX : size;
    if (mbedtls_sha256_update_ret(&ctx->backend, p, n)) goto fail;
    p += n;
    size -= n;
  }
#endif
  return 0;
fail:
  qaplet_hash_clear(ctx);
  return -1;
}

int qaplet_hash_finish(qaplet_hash *ctx, unsigned char *out, size_t capacity) {
  if (!ctx || !ctx->active) return -1;
  int ret = -1;
#ifdef QAPLET_PSA_PROVIDER
  size_t length = 0;
  if (out && capacity >= ctx->digest_size &&
      psa_hash_finish(&ctx->backend, out, ctx->digest_size, &length) == PSA_SUCCESS) {
    ctx->active = 0;
    if (length == ctx->digest_size) ret = (int)length;
  }
#else
  if (out && capacity >= 32 && !mbedtls_sha256_finish_ret(&ctx->backend, out)) ret = 32;
#endif
  qaplet_hash_clear(ctx);
  return ret;
}

int qaplet_sha256_init(qaplet_sha256 *ctx) {
  return qaplet_hash_init(ctx, 256);
}

int qaplet_sha256_update(qaplet_sha256 *ctx, const void *data, size_t size) {
  return qaplet_hash_update(ctx, data, size);
}

int qaplet_sha256_finish(qaplet_sha256 *ctx, unsigned char out[32]) {
  return qaplet_hash_finish(ctx, out, 32) == 32 ? 0 : -1;
}

void qaplet_sha256_clear(qaplet_sha256 *ctx) {
  qaplet_hash_clear(ctx);
}
