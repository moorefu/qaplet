/* SPDX-License-Identifier: MIT */
#include "dns_lookup.h"
#include <errno.h>
#include <netdb.h>
#include <netinet/in.h>
#ifdef __GLIBC__
#include <nss.h>
#endif
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define CHECK(c) do { if (!(c)) { fprintf(stderr, "DNS line %d: %s\n", __LINE__, #c); exit(1); } } while (0)

int __real_getaddrinfo(const char *, const char *, const struct addrinfo *, struct addrinfo **);
void __real_freeaddrinfo(struct addrinfo *);
static int calls, allocated, freed, system_failure, last_error, non_loopback;
static struct addrinfo fixture[QAPLET_DNS_MAX_ADDRESSES + 1];
static struct sockaddr_in v4[QAPLET_DNS_MAX_ADDRESSES + 1];
static struct sockaddr_in6 v6;

int __wrap_getaddrinfo(const char *name, const char *service, const struct addrinfo *hints,
                       struct addrinfo **list) {
  ++calls;
  CHECK(name && !service && hints && hints->ai_socktype == SOCK_STREAM);
  if (!strcmp(name, "mixed.example.test") || !strcmp(name, "many.example.test")) {
    CHECK(!(hints->ai_flags & AI_NUMERICHOST));
    int mixed = !strcmp(name, "mixed.example.test");
    unsigned count = mixed ? 3 : QAPLET_DNS_MAX_ADDRESSES + 1;
    for (unsigned i = 0; i < count; ++i) {
      v4[i].sin_addr.s_addr = htonl(0xc0000201u + (mixed ? 0 : i));
      fixture[i] = (struct addrinfo){.ai_family = AF_INET, .ai_addrlen = sizeof(v4[i]),
          .ai_addr = (struct sockaddr *)&v4[i], .ai_next = i + 1 < count ? &fixture[i + 1] : NULL};
    }
    if (mixed) {
      CHECK(inet_pton(AF_INET6, "2001:db8::1", &v6.sin6_addr) == 1);
      fixture[0].ai_family = AF_INET6;
      fixture[0].ai_addrlen = sizeof(v6);
      fixture[0].ai_addr = (struct sockaddr *)&v6;
    }
    ++allocated;
    *list = fixture;
    return 0;
  }
  CHECK(!!(hints->ai_flags & AI_NUMERICHOST) == !!strcmp(name, "localhost"));
  if (system_failure) {
    errno = EMFILE;
    return EAI_SYSTEM;
  }
  last_error = __real_getaddrinfo(name, service, hints, list);
  if (!last_error) {
    ++allocated;
    if (non_loopback) {
      /* Keep the actual list and its ownership, but make every entry unusable. */
      for (struct addrinfo *ai = *list; ai; ai = ai->ai_next) {
        CHECK(ai->ai_family == AF_INET && ai->ai_addrlen >= sizeof(struct sockaddr_in));
        ((struct sockaddr_in *)ai->ai_addr)->sin_addr.s_addr = INADDR_ANY;
      }
    }
  }
  return last_error;
}

void __wrap_freeaddrinfo(struct addrinfo *list) {
  CHECK(list && ++freed <= allocated);
  if (list != fixture) __real_freeaddrinfo(list);
}

static void lookup(const char *name, int family, int expected, const char *address) {
  qaplet_dns_request request;
  int before = calls;
  char copy[64];
  size_t length = strlen(name);
  CHECK(length < sizeof(copy));
  memset(copy, '!', sizeof(copy));
  memcpy(copy, name, length);
  CHECK(qaplet_dns_prepare(&request, copy, length, family) == QAPLET_OK);
  memset(copy, '?', sizeof(copy));
  CHECK(calls == before);
  qaplet_dns_resolve(&request);
  CHECK(calls == before + 1 && !request.gai && !request.system_error);
  CHECK(request.family == expected && !strcmp(request.address, address));
  CHECK(freed == allocated && freed > 0);
}

int main(void) {
#ifdef __GLIBC__
  /* Only this test process uses the Ubuntu hosts file, with no DNS fallback. */
  CHECK(!__nss_configure_lookup("hosts", "files"));
#endif
  qaplet_dns_request request;
  CHECK(qaplet_dns_prepare(&request, NULL, 1, 0) == QAPLET_INVALID_ARGUMENT);
  CHECK(qaplet_dns_prepare(&request, "", 0, 0) == QAPLET_INVALID_ARGUMENT);
  CHECK(qaplet_dns_prepare(&request, "localhost\0x", 11, 0) == QAPLET_INVALID_ARGUMENT);
  CHECK(qaplet_dns_prepare(&request, "localhost.", 10, 0) == QAPLET_OK);
  CHECK(qaplet_dns_prepare(&request, "bad..host", 9, 0) == QAPLET_INVALID_ARGUMENT);
  CHECK(qaplet_dns_prepare(&request, "bad host", 8, 0) == QAPLET_INVALID_ARGUMENT);
  CHECK(qaplet_dns_prepare(&request, "127.0.0.999", 11, 0) == QAPLET_INVALID_ARGUMENT);
  CHECK(qaplet_dns_prepare(&request, "127.0.0.1", 9, 5) == QAPLET_INVALID_ARGUMENT);
  CHECK(qaplet_dns_prepare(&request, "::1", SIZE_MAX, 6) == QAPLET_VALUE_TOO_LARGE);
  CHECK(!calls);
  lookup("localhost", 4, 4, "127.0.0.1");
  lookup("127.0.0.1", 0, 4, "127.0.0.1");
  lookup("0:0:0:0:0:0:0:1", 6, 6, "::1");
  CHECK(qaplet_dns_prepare(&request, "::1", 3, 4) == QAPLET_OK);
  qaplet_dns_resolve(&request);
  CHECK(calls == 4 && last_error && request.gai == last_error);
  CHECK(!request.system_error && !request.address[0] && !request.family);
  system_failure = 1;
  CHECK(qaplet_dns_prepare(&request, "127.0.0.1", 9, 4) == QAPLET_OK);
  qaplet_dns_resolve(&request);
  CHECK(calls == 5 && request.gai == EAI_SYSTEM && request.system_error == EMFILE);
  CHECK(!request.address[0] && !request.family && allocated == 3 && freed == 3);
  system_failure = 0;
  non_loopback = 1;
  CHECK(qaplet_dns_prepare(&request, "localhost", 9, 4) == QAPLET_OK);
  qaplet_dns_resolve(&request);
  CHECK(!last_error && request.gai == EAI_NONAME && !request.address[0] && !request.family);
  CHECK(calls == 6 && allocated == 4 && freed == 4);
  const char *mixed = "mixed.example.test";
  lookup(mixed, 0, 6, "2001:db8::1");
  CHECK(qaplet_dns_prepare(&request, mixed, strlen(mixed), 0) == QAPLET_OK);
  qaplet_dns_resolve(&request);
  CHECK(!request.gai && request.count == 2);
  CHECK(request.answers[0].family == 6 && !strcmp(request.answers[0].address, "2001:db8::1"));
  CHECK(request.answers[1].family == 4 && !strcmp(request.answers[1].address, "192.0.2.1"));
  lookup(mixed, 4, 4, "192.0.2.1");
  lookup(mixed, 6, 6, "2001:db8::1");
  const char *many = "many.example.test";
  CHECK(qaplet_dns_prepare(&request, many, strlen(many), 0) == QAPLET_OK);
  qaplet_dns_resolve(&request);
  CHECK(request.gai == EAI_SYSTEM && request.system_error == EOVERFLOW);
  CHECK(!request.count && !request.family && !request.address[0] && allocated == freed);
  puts("M4 DNS local lookup: pass");
  return 0;
}
