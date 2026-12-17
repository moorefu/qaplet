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
const qjb_member *qjb_verify_record(const qjb_index *, qjb_digest *, size_t);
int qjb_digest_matches(const qjb_digest *, const void *, size_t);

#endif
