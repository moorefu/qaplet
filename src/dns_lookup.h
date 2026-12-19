/* SPDX-License-Identifier: MIT */
#ifndef QAPLET_DNS_LOOKUP_H
#define QAPLET_DNS_LOOKUP_H
#include "qaplet.h"
#include <arpa/inet.h>

/* One self-contained operation payload. family is 0/4/6 on input and
 * 4/6 on success. No resolver-owned address survives the worker. */
typedef struct {
  char host[INET6_ADDRSTRLEN], address[INET6_ADDRSTRLEN];
  int family, gai, system_error;
} qaplet_dns_request;

__attribute__((visibility("hidden")))
qaplet_code qaplet_dns_prepare(qaplet_dns_request *, const char *, size_t, int);
/* Blocking. Run once on a successfully prepared request, off the owner. */
__attribute__((visibility("hidden")))
void qaplet_dns_resolve(qaplet_dns_request *);
#endif
