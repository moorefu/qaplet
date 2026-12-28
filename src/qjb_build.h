/* SPDX-License-Identifier: MIT */
#ifndef QAPLET_QJB_BUILD_H
#define QAPLET_QJB_BUILD_H
#include "qjb_verify.h"
#include <sys/stat.h>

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

enum { MAX_ITEMS = 8192 };
typedef struct {
  qjb_input files[MAX_ITEMS];
  size_t count, directories, remaining;
  struct stat stage, archive;
  dev_t cache_dev;
  ino_t cache_ino;
  int locked;
} qjb_source;

typedef struct {
  const char *entry, *npm, *cache, *tgz;
#ifdef QAPLET_APP_MODES
  uint32_t gui_offset;
#endif
  char error[256];
} qjb_options;
const char *qjb_dependencies(const qjb_source *, qjb_options *);
const char *qjb_collect(qjb_source *, qjb_options *);
int qjb_in_cache(const char *, const struct stat *);
int qjb_plain_path(const char *);
unsigned char *qjb_snapshot(const char *, size_t, size_t *);
const char *qjb_pack_directory(int, const char *, qjb_options *);
const char *qjb_write_store(int, qjb_input *, size_t);
const char *qjb_build(const char *, const char *, qjb_options *, const char *, const qjb_template *);
#endif
