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
const char *qjb_compile(const char *, const char *, const char *, const qjb_template *);
#endif
