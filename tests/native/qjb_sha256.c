/* SPDX-License-Identifier: MIT */
#include "crypto_sha256.h"
#include <stdint.h>
#include <stdio.h>

#define CHECK(x) do { if (!(x)) { fprintf(stderr, "line %d: %s\n", __LINE__, #x); return 1; } } while (0)

static int check_lifecycle(void) {
  qaplet_sha256 state = {0};
  unsigned char hash[32];
  CHECK(qaplet_sha256_update(&state, NULL, 0) != 0);
  CHECK(qaplet_sha256_finish(&state, hash) != 0);

  CHECK(qaplet_sha256_init(&state) == 0);
  CHECK(qaplet_sha256_finish(&state, hash) == 0);
  CHECK(qaplet_sha256_finish(&state, hash) != 0);
  CHECK(qaplet_sha256_update(&state, "x", 1) != 0);

  CHECK(qaplet_sha256_init(&state) == 0);
  CHECK(qaplet_sha256_update(&state, "x", 1) == 0);
  qaplet_sha256_clear(&state);
  qaplet_sha256_clear(&state);
  CHECK(qaplet_sha256_update(&state, NULL, 0) != 0);
  CHECK(qaplet_sha256_finish(&state, hash) != 0);
  return 0;
}

static int check_errors(void) {
  qaplet_sha256 state;
  unsigned char hash[32];
  CHECK(qaplet_sha256_init(NULL) != 0);
  CHECK(qaplet_sha256_update(NULL, NULL, 0) != 0);
  CHECK(qaplet_sha256_finish(NULL, hash) != 0);
  qaplet_sha256_clear(NULL);

  CHECK(qaplet_sha256_init(&state) == 0);
  CHECK(qaplet_sha256_update(&state, "x", 1) == 0);
  CHECK(qaplet_sha256_update(&state, NULL, 1) != 0);
  CHECK(qaplet_sha256_finish(&state, hash) != 0);

  CHECK(qaplet_sha256_init(&state) == 0);
  CHECK(qaplet_sha256_finish(&state, NULL) != 0);
  CHECK(qaplet_sha256_update(&state, "x", 1) != 0);
  qaplet_sha256_clear(&state);
  return 0;
}

/* An oversized update must fail before reading from the supplied pointer. */
static int check_limit(size_t prefix, size_t size) {
  qaplet_sha256 state;
  unsigned char hash[32];
  CHECK(qaplet_sha256_init(&state) == 0);
  CHECK(qaplet_sha256_update(&state, "x", prefix) == 0);
  CHECK(qaplet_sha256_update(&state, "x", size) != 0);
  CHECK(qaplet_sha256_finish(&state, hash) != 0);
  return 0;
}

int main(int argc, char **argv) {
  static const unsigned steps[] = {1, 7, 55, 56, 63, 64, 65, 4096, 65536};
  static unsigned char buf[65537];
  if (argc != 2) return 2;
  if (check_lifecycle() || check_errors()) return 1;
  if (check_limit(0, UINT64_MAX / 8 + 1) || check_limit(1, UINT64_MAX / 8) ||
      check_limit(1, SIZE_MAX)) return 1;
  FILE *f = fopen(argv[1], "rb");
  if (!f) return 1;
  qaplet_sha256 state;
  unsigned char hash[32];
  for (size_t i = 0; i < sizeof steps / sizeof steps[0]; ++i) {
    if (qaplet_sha256_init(&state)) goto fail;
    if (fseek(f, 0, SEEK_SET)) goto fail;
    if (qaplet_sha256_update(&state, NULL, 0)) goto fail;
    size_t got;
    while ((got = fread(buf + 1, 1, steps[i], f)) != 0)
      if (qaplet_sha256_update(&state, buf + 1, got)) goto fail;
    if (ferror(f)) goto fail;
    if (qaplet_sha256_finish(&state, hash)) goto fail;
    if (printf("%u ", steps[i]) < 0) goto fail;
    for (size_t j = 0; j < sizeof hash; ++j)
      if (printf("%02x", (unsigned)hash[j]) < 0) goto fail;
    if (putchar('\n') == EOF) goto fail;
  }
  qaplet_sha256_clear(&state);
  return fclose(f) || fflush(stdout);
fail:
  qaplet_sha256_clear(&state);
  fclose(f);
  return 1;
}
