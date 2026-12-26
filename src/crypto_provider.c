/* SPDX-License-Identifier: MIT */
#include "crypto_provider.h"

#ifdef QAPLET_PSA_PROVIDER
#include <pthread.h>
#include <stdint.h>

static pthread_once_t crypto_once = PTHREAD_ONCE_INIT;
static int init_result = -1;

static void init_provider(void) {
  if (psa_crypto_init() == PSA_SUCCESS) init_result = 0;
}

int qaplet_crypto_init(void) {
  if (pthread_once(&crypto_once, init_provider)) return -1;
  return init_result;
}

static psa_algorithm_t sha2_algorithm(qaplet_crypto_hash hash) {
  switch (hash) {
    case QAPLET_CRYPTO_SHA256:
      return PSA_ALG_SHA_256;
    case QAPLET_CRYPTO_SHA384:
      return PSA_ALG_SHA_384;
    case QAPLET_CRYPTO_SHA512:
      return PSA_ALG_SHA_512;
    default:
      return PSA_ALG_NONE;
  }
}

/* Legacy protocol interop is confined to the Network streaming hash.
 * Keep the one-shot digest and HMAC selectors SHA-2 only. */
psa_algorithm_t qaplet_crypto_hash_algorithm(qaplet_crypto_hash hash) {
#if defined(QAPLET_M4_TLS) && defined(QAPLET_NODE_CRYPTO) && defined(QAPLET_TCP_M2)
  if (hash == QAPLET_CRYPTO_SHA1) return PSA_ALG_SHA_1;
#endif
  return sha2_algorithm(hash);
}

static const unsigned char empty = 0;

int qaplet_crypto_digest(qaplet_crypto_hash hash, const void *data, size_t size,
                         unsigned char *out, size_t capacity) {
  psa_algorithm_t alg = sha2_algorithm(hash);
  size_t expected = PSA_HASH_LENGTH(alg);
  size_t length = 0;
  if (!alg || !out || (!data && size) || capacity < expected ||
      (alg == PSA_ALG_SHA_256 && size > UINT64_MAX / 8) ||
      qaplet_crypto_init()) return -1;
  psa_status_t status = psa_hash_compute(alg, data ? data : &empty, size,
                                         out, expected, &length);
  return status == PSA_SUCCESS && length == expected ? 0 : -1;
}

int qaplet_crypto_hmac(qaplet_crypto_hash hash, const void *key, size_t key_size,
                       const void *data, size_t size, unsigned char *out, size_t capacity) {
  psa_algorithm_t alg = sha2_algorithm(hash);
  size_t expected = PSA_HASH_LENGTH(alg);
  if (!alg || !out || (!data && size) || (!key && key_size) ||
      key_size > PSA_MAX_KEY_BITS / 8 || capacity < expected ||
      (alg == PSA_ALG_SHA_256 && size > UINT64_MAX / 8 - PSA_HASH_BLOCK_LENGTH(alg)) ||
      qaplet_crypto_init()) return -1;

  psa_algorithm_t mac = PSA_ALG_HMAC(alg);
  psa_key_attributes_t attributes = PSA_KEY_ATTRIBUTES_INIT;
  mbedtls_svc_key_id_t id = MBEDTLS_SVC_KEY_ID_INIT;
  psa_set_key_type(&attributes, PSA_KEY_TYPE_HMAC);
  psa_set_key_usage_flags(&attributes, PSA_KEY_USAGE_SIGN_MESSAGE);
  psa_set_key_algorithm(&attributes, mac);
  /* PSA rejects zero-length keys. A single zero byte yields the same
   * zero-padded HMAC key block as the empty key. */
  psa_status_t status = psa_import_key(&attributes, key_size ? key : &empty,
                                       key_size ? key_size : 1, &id);
  psa_reset_key_attributes(&attributes);
  if (status != PSA_SUCCESS) return -1;

  size_t length = 0;
  status = psa_mac_compute(id, mac, data ? data : &empty, size,
                           out, expected, &length);
  if (psa_destroy_key(id) != PSA_SUCCESS) return -1;
  return status == PSA_SUCCESS && length == expected ? 0 : -1;
}

int qaplet_crypto_random(unsigned char *out, size_t size) {
  if ((!out && size) || qaplet_crypto_init()) return -1;
  if (!size) return 0;
  return psa_generate_random(out, size) == PSA_SUCCESS ? 0 : -1;
}
#endif
