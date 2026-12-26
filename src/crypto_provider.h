/* SPDX-License-Identifier: MIT */
#ifndef QAPLET_CRYPTO_PROVIDER_H
#define QAPLET_CRYPTO_PROVIDER_H

#ifdef QAPLET_PSA_PROVIDER
#include <stddef.h>
#include <psa/crypto.h>

/* Private output widths in bits. SHA-1 is Network streaming only. */
typedef enum {
  QAPLET_CRYPTO_SHA1 = 160,
  QAPLET_CRYPTO_SHA256 = 256,
  QAPLET_CRYPTO_SHA384 = 384,
  QAPLET_CRYPTO_SHA512 = 512
} qaplet_crypto_hash;

psa_algorithm_t qaplet_crypto_hash_algorithm(qaplet_crypto_hash hash);

/* The following calls return 0 on success, -1 on failure. Initialization
 * is implicit and its result is shared for the lifetime of the process. */
int qaplet_crypto_init(void);

/* SHA-2 only. Data and key may be NULL only for empty inputs. Supply at least 32, 48
 * or 64 output bytes respectively. Keys must fit PSA_MAX_KEY_BITS.
 * Discard output on any failure. */
int qaplet_crypto_digest(qaplet_crypto_hash hash, const void *data, size_t size,
                         unsigned char *out, size_t capacity);
int qaplet_crypto_hmac(qaplet_crypto_hash hash, const void *key, size_t key_size,
                       const void *data, size_t size, unsigned char *out, size_t capacity);
int qaplet_crypto_random(unsigned char *out, size_t size);
#endif

#endif
