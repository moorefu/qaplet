/* SPDX-License-Identifier: MIT */
#include "crypto_sha256.h"
#ifdef QAPLET_PSA_PROVIDER
#include "crypto_provider.h"
#endif

void qaplet_sha256_clear(qaplet_sha256 *ctx) {
  if (!ctx) return;
#ifdef QAPLET_PSA_PROVIDER
  if (ctx->active) psa_hash_abort(&ctx->backend);
  ctx->backend = psa_hash_operation_init();
#else
  mbedtls_sha256_free(&ctx->backend);
#endif
  ctx->bytes = 0;
  ctx->active = 0;
}

int qaplet_sha256_init(qaplet_sha256 *ctx) {
  if (!ctx) return -1;
#ifdef QAPLET_PSA_PROVIDER
  /* QJB may clear the stream even when provider initialization fails. */
  *ctx = (qaplet_sha256){0};
  if (qaplet_crypto_init()) return -1;
  if (psa_hash_setup(&ctx->backend, PSA_ALG_SHA_256) != PSA_SUCCESS) {
    psa_hash_abort(&ctx->backend);
    return -1;
  }
#else
  mbedtls_sha256_init(&ctx->backend);
  if (mbedtls_sha256_starts_ret(&ctx->backend, 0)) {
    qaplet_sha256_clear(ctx);
    return -1;
  }
#endif
  ctx->bytes = 0;
  ctx->active = 1;
  return 0;
}

int qaplet_sha256_update(qaplet_sha256 *ctx, const void *data, size_t size) {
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
  qaplet_sha256_clear(ctx);
  return -1;
}

int qaplet_sha256_finish(qaplet_sha256 *ctx, unsigned char out[32]) {
  if (!ctx || !ctx->active) return -1;
#ifdef QAPLET_PSA_PROVIDER
  size_t length = 0;
  int ret = -1;
  if (out && psa_hash_finish(&ctx->backend, out, 32, &length) == PSA_SUCCESS) {
    ctx->active = 0;
    if (length == 32) ret = 0;
  }
#else
  int ret = out ? mbedtls_sha256_finish_ret(&ctx->backend, out) : -1;
#endif
  qaplet_sha256_clear(ctx);
  return ret;
}
