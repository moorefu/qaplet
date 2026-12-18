/* SPDX-License-Identifier: MIT */
#ifndef QAPLET_QJB_INDEX_H
#define QAPLET_QJB_INDEX_H

#include <stddef.h>
#include <stdint.h>

/* Private STORE framing only. Not an authorization, manifest or digest check.
 * Only stable, immutable ordinary files with ASCII member names are supported.
 * The caller retains fd. Index owns a duplicate and all borrowed members.
 * Release after the last read. No borrowed pointer survives close. */
enum { QJB_MAX_PATH = 512 };
typedef struct qjb_index qjb_index;
typedef struct {
  uint32_t offset, length, crc;
  char name[QJB_MAX_PATH + 1];
} qjb_member;

/* Validate an app member name or directory. The terminator is at path[length]. */
int qjb_index_app_path(const char *path, size_t length);
qjb_index *qjb_index_open(int fd);
void qjb_index_close(qjb_index *);
size_t qjb_index_count(const qjb_index *);
const qjb_member *qjb_index_at(const qjb_index *, size_t);
const qjb_member *qjb_index_find(const qjb_index *, const char *);
int qjb_index_directory(const qjb_index *, const char *);

/* Reuse a separate caller buffer (capacity > 0), filling it except for the
 * last chunk, which remains in the buffer on success. No callback for empty
 * members. Nonzero callback aborts. All chunks are provisional until CRC
 * succeeds. NULL callback requires space for the whole member, as below. */
uint32_t qjb_crc_update(uint32_t, const unsigned char *, size_t);
typedef int (*qjb_chunk_fn)(void *, const unsigned char *, size_t);
int qjb_index_stream(const qjb_index *, const qjb_member *, void *, size_t, qjb_chunk_fn, void *);

/* A member obtained from this index, and a separate caller-owned buffer.
 * Returns zero after reading the entire member and verifying its CRC. */
/* Internal bounded input for authenticated ranges. Bytes are provisional
 * until the caller has compared the block against its verified digest. */
int qjb_index_fragment(const qjb_index *, const qjb_member *, size_t, void *, size_t);
int qjb_index_read(const qjb_index *, const qjb_member *, void *, size_t);

#endif
