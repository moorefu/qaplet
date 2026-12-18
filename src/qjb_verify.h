/* SPDX-License-Identifier: MIT */
#ifndef QAPLET_QJB_VERIFY_H
#define QAPLET_QJB_VERIFY_H

#include "qjb_index.h"

/* Private ASCII STORE subset. The file must remain unchanged from index
 * construction through the last read. Returns a borrowed entry until index
 * close, or NULL on failure. Content consistency grants no execution rights. */
const qjb_member *qjb_verify(const qjb_index *);

/* If supplied, table has one slot per index member, in directory order.
 * Use only on success. Recheck bytes on each subsequent application load. */
typedef struct { unsigned char bytes[32]; } qjb_digest;
enum { QJB_FRAGMENT = 8192 };
/* One optional digest vector per large member. Caller owns the vectors.
 * Build alongside full verification, never from a later unverified read. */
const qjb_member *qjb_verify_blocks(const qjb_index *, qjb_digest *, size_t, qjb_digest **);
const qjb_member *qjb_verify_record(const qjb_index *, qjb_digest *, size_t);
extern const char qjb_build_info[], qjb_resources_prefix[], qjb_resources_suffix[];
int qjb_format_manifest(char *, size_t, const char *, const char *);
int qjb_format_row(char *, size_t, const qjb_member *, const unsigned char [32], int);
int qjb_hash_bytes(const void *, size_t, qjb_digest *);
int qjb_digest_matches(const qjb_digest *, const void *, size_t);

#endif
