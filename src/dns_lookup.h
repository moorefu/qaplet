/* SPDX-License-Identifier: MIT */
#ifndef QAPLET_DNS_LOOKUP_H
#define QAPLET_DNS_LOOKUP_H
#include "qaplet.h"
#include <arpa/inet.h>

enum { QAPLET_DNS_MAX_ADDRESSES = 64 };
typedef struct {
  char address[INET6_ADDRSTRLEN];
  int family;
} qaplet_dns_address;

/* WorkPool charges this entire copy. Preserve the first answer for the
 * internal TCP client. No resolver-owned address survives the worker. */
typedef struct {
  char host[255], address[INET6_ADDRSTRLEN];
  int family, gai, system_error;
  unsigned count;
  qaplet_dns_address answers[QAPLET_DNS_MAX_ADDRESSES];
} qaplet_dns_request;

__attribute__((visibility("hidden")))
qaplet_code qaplet_dns_prepare(qaplet_dns_request *, const char *, size_t, int);
/* Blocking. Run once on a successfully prepared request, off the owner. */
__attribute__((visibility("hidden")))
void qaplet_dns_resolve(qaplet_dns_request *);
#endif
