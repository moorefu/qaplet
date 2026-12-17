/* SPDX-License-Identifier: MIT */
#ifndef QAPLET_QJB_MOUNT_H
#define QAPLET_QJB_MOUNT_H
#include "qjb_index.h"

enum { QJB_URL_CAPACITY = 24 + QJB_MAX_PATH * 3 };

/* Private, single-owner read-only namespace. Initially zeroed. The caller
 * allocates nonzero serials that are never reused within its runtime. Never
 * copy an open mount or race a read with close. No borrowed buffers escape.
 * This layer validates framing and CRC, not manifest semantics or trust. */
typedef struct {
  qjb_index *index;
  size_t limit;
  char prefix[24];
} qjb_mount;

typedef struct {
  int directory;
  size_t length;
} qjb_info;

/* Return 0 or a positive errno. Input lengths exclude any C terminator.
 * URL construction is lexical. A successful stat or read requires existence.
 * Supply an independent URL buffer of at least QJB_URL_CAPACITY bytes. */
int qjb_mount_open(qjb_mount *, int fd, uint64_t serial, size_t limit);
/* Canonical URL to app member name. Output needs QJB_MAX_PATH + 1 bytes. */
int qjb_mount_path(const qjb_mount *, const char *, size_t, char *);
int qjb_mount_import(const qjb_mount *, const char *, const char *, char *);
int qjb_mount_lookup(const qjb_mount *, const char *, char *);
void qjb_mount_close(qjb_mount *);
int qjb_mount_url(const qjb_mount *, const char *, size_t, char *);
/* Resolve only ./ or ../ references against an existing file in this mount.
 * The target need not exist. On error the independent URL buffer is unchanged. */
int qjb_mount_relative(const qjb_mount *, const char *base, size_t base_len,
                       const char *relative, size_t relative_len, char *url);
int qjb_mount_stat(const qjb_mount *, const char *, size_t, qjb_info *);
int qjb_mount_read(const qjb_mount *, const char *, size_t, void *, size_t);
/* Exact member-relative range into an independent non-NULL buffer of at
 * least length bytes. The limit and CRC apply to the whole member, even
 * for an empty range. Consume only on success. EIO clears the range. */
int qjb_mount_read_range(const qjb_mount *, const char *, size_t, uint64_t offset,
                         void *bytes, size_t length);
int qjb_mount_write(const qjb_mount *, const char *, size_t);
#endif
