/* SPDX-License-Identifier: MIT */
#ifndef QAPLET_QJB_BUILD_H
#define QAPLET_QJB_BUILD_H
#include "qjb_verify.h"

typedef struct {
  size_t size;
  uint32_t directory;
  unsigned count;
  qjb_digest digest;
} qjb_template;

/* Private portable CLI. Stable trusted inputs and a private output directory.
 * A non-NULL return is a diagnostic. Never replace an existing target. */
enum { QJB_LIMIT = 16 << 20 };
typedef struct {
  qjb_member member;
  unsigned char *bytes;
} qjb_input;

int qjb_plain_path(const char *);
unsigned char *qjb_snapshot(const char *, size_t, size_t *);
const char *qjb_pack_directory(int, const char *, const char *);
const char *qjb_write_store(int, qjb_input *, size_t);
const char *qjb_build(const char *, const char *, const char *, const char *, const qjb_template *);
#endif
