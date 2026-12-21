/* SPDX-License-Identifier: MIT */
#ifdef QAPLET_PSA_PROVIDER
#include "crypto_provider.h"
#include "crypto_sha256.h"
#include <mbedtls/platform.h>
#include <pthread.h>
#include <stdio.h>
#include <string.h>

#define CHECK(x) do { if (!(x)) { fprintf(stderr, "line %d: %s\n", __LINE__, #x); return 1; } } while (0)

static int matches(const unsigned char *bytes, size_t size, const char *hex) {
  static const char digits[] = "0123456789abcdef";
  if (strlen(hex) != size * 2) return 0;
  for (size_t i = 0; i < size; ++i) {
    if (hex[2 * i] != digits[bytes[i] >> 4] ||
        hex[2 * i + 1] != digits[bytes[i] & 15]) return 0;
  }
  return 1;
}

static const char abc256[] =
    "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad";

static const char abc384[] =
    "cb00753f45a35e8bb5a03d699ac65007272c32ab0eded1631a8b605a43ff5bed"
    "8086072ba1e7cc2358baeca134c825a7";
static const char abc512[] =
    "ddaf35a193617abacc417349ae20413112e6fa4e89a97ea20a9eeee64b55d39a"
    "2192992a274fc1a836ba3c23a3feebbd454d4423643ce80e2a9ac94fa54ca49f";

static void *initialize(void *arg) {
  unsigned char out[32];
  if (qaplet_crypto_init() ||
      qaplet_crypto_digest(QAPLET_CRYPTO_SHA256, "abc", 3, out, sizeof(out)) ||
      !matches(out, sizeof(out), abc256)) return arg;
  return NULL;
}

static int check_init(void) {
  static int failure;
  pthread_t threads[4];
  for (size_t i = 0; i < 4; ++i)
    CHECK(!pthread_create(&threads[i], NULL, initialize, &failure));
  for (size_t i = 0; i < 4; ++i) {
    void *error;
    CHECK(!pthread_join(threads[i], &error) && !error);
  }
  CHECK(qaplet_crypto_init() == 0);
  return 0;
}

static int check_stream(void) {
  qaplet_sha256 ctx;
  unsigned char out[32];
  memset(&ctx, 0xa5, sizeof(ctx));
  CHECK(qaplet_sha256_init(&ctx) == 0);
  CHECK(qaplet_sha256_update(&ctx, "a", 1) == 0);
  CHECK(qaplet_sha256_update(&ctx, NULL, 0) == 0);
  CHECK(qaplet_sha256_update(&ctx, "bc", 2) == 0);
  CHECK(qaplet_sha256_finish(&ctx, out) == 0);
  CHECK(matches(out, sizeof(out), abc256));
  CHECK(qaplet_sha256_finish(&ctx, out) == -1);
  qaplet_sha256_clear(&ctx);

  CHECK(qaplet_sha256_init(&ctx) == 0);
  CHECK(qaplet_sha256_update(&ctx, "x", 1) == 0);
  CHECK(qaplet_sha256_update(&ctx, "x", UINT64_MAX / 8) == -1);
  CHECK(qaplet_sha256_finish(&ctx, out) == -1);
  CHECK(qaplet_sha256_init(&ctx) == 0);
  CHECK(qaplet_sha256_finish(&ctx, NULL) == -1);
  CHECK(qaplet_sha256_update(&ctx, NULL, 0) == -1);
  CHECK(qaplet_sha256_init(&ctx) == 0);
  qaplet_sha256_clear(&ctx);
  qaplet_sha256_clear(&ctx);
  CHECK(qaplet_sha256_finish(&ctx, out) == -1);
  return 0;
}

static int check_hash(qaplet_crypto_hash algorithm, size_t size, const char *abc) {
  qaplet_hash ctx;
  unsigned char out[65], expected[64], input[257];
  memset(&ctx, 0xa5, sizeof(ctx));
  memset(out, 0xa5, sizeof(out));
  CHECK(!qaplet_hash_init(&ctx, algorithm));
  CHECK(!qaplet_hash_update(&ctx, "a", 1));
  CHECK(!qaplet_hash_update(&ctx, NULL, 0));
  CHECK(!qaplet_hash_update(&ctx, "bc", 2));
  CHECK(qaplet_hash_finish(&ctx, out, sizeof(out)) == (int)size);
  CHECK(matches(out, size, abc) && out[size] == 0xa5);
  CHECK(!ctx.active && !ctx.bytes && !ctx.digest_size);
  CHECK(qaplet_hash_finish(&ctx, out, size) == -1);
  CHECK(qaplet_hash_update(&ctx, NULL, 0) == -1);

  /* Exercise empty input, both sides of SHA-512 padding and block splits. */
  for (size_t i = 0; i < sizeof(input); ++i) input[i] = (unsigned char)i;
  const size_t lengths[] = {0, 111, 112, 127, 128, 129, 257};
  for (size_t i = 0; i < sizeof(lengths) / sizeof(lengths[0]); ++i) {
    CHECK(!qaplet_crypto_digest(algorithm, input, lengths[i], expected, size));
    CHECK(!qaplet_hash_init(&ctx, algorithm));
    for (size_t j = 0; j < lengths[i]; ++j)
      CHECK(!qaplet_hash_update(&ctx, input + j, 1));
    CHECK(qaplet_hash_finish(&ctx, out, size) == (int)size);
    CHECK(!memcmp(out, expected, size));
  }

  CHECK(!qaplet_hash_init(&ctx, algorithm));
  CHECK(qaplet_hash_finish(&ctx, out, size - 1) == -1);
  CHECK(!ctx.active && !ctx.digest_size);
  CHECK(!qaplet_hash_init(&ctx, algorithm));
  CHECK(qaplet_hash_update(&ctx, NULL, 1) == -1);
  CHECK(!ctx.active && !ctx.digest_size);
  CHECK(qaplet_hash_finish(&ctx, out, size) == -1);
  CHECK(!qaplet_hash_init(&ctx, algorithm));
  CHECK(!qaplet_hash_update(&ctx, input, sizeof(input)));
  qaplet_hash_clear(&ctx);
  qaplet_hash_clear(&ctx);
  CHECK(!ctx.active && !ctx.bytes && !ctx.digest_size);
  CHECK(qaplet_hash_finish(&ctx, out, size) == -1);
  return 0;
}

static int check_vectors(void) {
  unsigned char out[64], key[131];
  CHECK(!qaplet_crypto_digest(QAPLET_CRYPTO_SHA256, NULL, 0, out, 32));
  CHECK(matches(out, 32, "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"));
  CHECK(!qaplet_crypto_digest(QAPLET_CRYPTO_SHA384, "abc", 3, out, 48));
  CHECK(matches(out, 48, abc384));
  CHECK(!qaplet_crypto_digest(QAPLET_CRYPTO_SHA512, "abc", 3, out, 64));
  CHECK(matches(out, 64, abc512));

  /* RFC 4231, cases 1 and 6. */
  memset(key, 0x0b, 20);
  CHECK(!qaplet_crypto_hmac(QAPLET_CRYPTO_SHA256, key, 20, "Hi There", 8, out, 32));
  CHECK(matches(out, 32, "b0344c61d8db38535ca8afceaf0bf12b881dc200c9833da726e9376c2e32cff7"));
  CHECK(!qaplet_crypto_hmac(QAPLET_CRYPTO_SHA384, key, 20, "Hi There", 8, out, 48));
  CHECK(matches(out, 48, "afd03944d84895626b0825f4ab46907f15f9dadbe4101ec682aa034c7cebc59c"
                         "faea9ea9076ede7f4af152e8b2fa9cb6"));
  CHECK(!qaplet_crypto_hmac(QAPLET_CRYPTO_SHA512, key, 20, "Hi There", 8, out, 64));
  CHECK(matches(out, 64, "87aa7cdea5ef619d4ff0b4241a1d6cb02379f4e2ce4ec2787ad0b30545e17cde"
                         "daa833b7d6b8a702038b274eaea3f4e4be9d914eeb61f1702e696c203a126854"));
  static const char msg[] = "Test Using Larger Than Block-Size Key - Hash Key First";
  memset(key, 0xaa, sizeof(key));
  CHECK(!qaplet_crypto_hmac(QAPLET_CRYPTO_SHA256, key, sizeof(key), msg, sizeof(msg) - 1, out, 32));
  CHECK(matches(out, 32, "60e431591ee0b67f0d8a26aacbf5b77f8e0bc6213728c5140546040f0ee37f54"));
  CHECK(!qaplet_crypto_hmac(QAPLET_CRYPTO_SHA512, key, sizeof(key), msg, sizeof(msg) - 1, out, 64));
  CHECK(matches(out, 64, "80b24263c7c1a3ebb71493c1dd7be8b49b46d1f41b4aeec1121b013783f8f352"
                         "6b56d037e05f2598bd0fd2215d6a1e5295e64f73f63f0aec8b915a985d786598"));
  CHECK(!qaplet_crypto_hmac(QAPLET_CRYPTO_SHA256, NULL, 0, NULL, 0, out, 32));
  CHECK(matches(out, 32, "b613679a0814d9ec772f95d778c35fc5ff1697c493715653c6c712144292c5ad"));
  return 0;
}

static int check_errors(void) {
  unsigned char out[64];
  qaplet_hash ctx;
  CHECK(qaplet_hash_init(&ctx, 224) == -1);
  CHECK(!ctx.active && !ctx.digest_size);
  qaplet_hash_clear(&ctx);
  CHECK(qaplet_crypto_digest((qaplet_crypto_hash)99, "x", 1, out, 64) == -1);
  CHECK(qaplet_crypto_digest(QAPLET_CRYPTO_SHA256, NULL, 1, out, 32) == -1);
  CHECK(qaplet_crypto_digest(QAPLET_CRYPTO_SHA512, "x", 1, out, 63) == -1);
  CHECK(qaplet_crypto_digest(QAPLET_CRYPTO_SHA256, "x", 1, NULL, 32) == -1);
  CHECK(qaplet_crypto_hmac(QAPLET_CRYPTO_SHA256, NULL, 1, "x", 1, out, 32) == -1);
  CHECK(qaplet_crypto_hmac(QAPLET_CRYPTO_SHA512, "k", 1, NULL, 1, out, 64) == -1);
  CHECK(qaplet_crypto_hmac(QAPLET_CRYPTO_SHA256, "k", 1, "x", 1, out, 31) == -1);
  CHECK(qaplet_crypto_hmac(QAPLET_CRYPTO_SHA256, "k", SIZE_MAX, "x", 1, out, 32) == -1);
  CHECK(qaplet_crypto_random(NULL, 1) == -1);
  CHECK(qaplet_crypto_random(NULL, 0) == 0);
  return 0;
}

static int check_random(void) {
  /* Exercise the configured system source independently of the seeded DRBG.
   * These are smoke checks, not statistical tests. */
  unsigned char entropy[32] = {0}, first[32] = {0}, second[32] = {0};
  static const unsigned char zero[32] = {0};
  size_t bits = 0;
  CHECK(!mbedtls_platform_get_entropy(PSA_DRIVER_GET_ENTROPY_FLAGS_NONE,
                                      &bits, entropy, sizeof(entropy)));
  CHECK(bits == 8 * sizeof(entropy) && memcmp(entropy, zero, sizeof(entropy)));
  CHECK(!qaplet_crypto_random(first, sizeof(first)));
  CHECK(!qaplet_crypto_random(second, sizeof(second)));
  CHECK(memcmp(first, zero, sizeof(first)) && memcmp(second, zero, sizeof(second)));
  CHECK(memcmp(first, second, sizeof(first)));
  return 0;
}

int main(void) {
  int failed = check_init() || check_stream() ||
               check_hash(QAPLET_CRYPTO_SHA256, 32, abc256) ||
               check_hash(QAPLET_CRYPTO_SHA384, 48, abc384) ||
               check_hash(QAPLET_CRYPTO_SHA512, 64, abc512) ||
               check_vectors() || check_errors() || check_random();
  if (!failed) puts("crypto provider vectors passed");
  return failed;
}
#endif
