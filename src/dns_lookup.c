/* SPDX-License-Identifier: MIT */
#include "dns_lookup.h"
#include <errno.h>
#include <netdb.h>
#include <netinet/in.h>
#include <string.h>
#include <sys/socket.h>

enum { DNS_UNSPEC = 0, DNS_IPV4 = 4, DNS_IPV6 = 6 };

static int is_localhost(const char *host) {
  return !strcmp(host, "localhost");
}

qaplet_code qaplet_dns_prepare(qaplet_dns_request *request, const char *host, size_t length, int family) {
  if (!request || !host || !length) return QAPLET_INVALID_ARGUMENT;
  if (family != DNS_UNSPEC && family != DNS_IPV4 && family != DNS_IPV6)
    return QAPLET_INVALID_ARGUMENT;
  if (length >= sizeof(request->host)) return QAPLET_VALUE_TOO_LARGE;
  if (memchr(host, 0, length)) return QAPLET_INVALID_ARGUMENT;
  qaplet_dns_request input = {.family = family};
  memcpy(input.host, host, length);
  struct in_addr v4;
  struct in6_addr v6;
  if (!is_localhost(input.host) && inet_pton(AF_INET, input.host, &v4) != 1 &&
      inet_pton(AF_INET6, input.host, &v6) != 1)
    return QAPLET_INVALID_ARGUMENT;
  *request = input;
  return QAPLET_OK;
}

void qaplet_dns_resolve(qaplet_dns_request *request) {
  int local = is_localhost(request->host);
  struct addrinfo hints = {
    .ai_family = request->family == DNS_IPV4 ? AF_INET :
                 request->family == DNS_IPV6 ? AF_INET6 : AF_UNSPEC,
    .ai_socktype = SOCK_STREAM,
    .ai_flags = local ? 0 : AI_NUMERICHOST
  };
  struct addrinfo *list = NULL;
  request->family = DNS_UNSPEC;
  request->gai = getaddrinfo(request->host, NULL, &hints, &list);
  if (request->gai) {
    if (request->gai == EAI_SYSTEM) request->system_error = errno;
    return;
  }

  request->gai = EAI_NONAME;
  for (const struct addrinfo *ai = list; ai; ai = ai->ai_next) {
    if (!ai->ai_addr || (hints.ai_family != AF_UNSPEC && ai->ai_family != hints.ai_family)) continue;
    const void *address;
    if (ai->ai_family == AF_INET && ai->ai_addrlen >= sizeof(struct sockaddr_in)) {
      const struct sockaddr_in *v4 = (const struct sockaddr_in *)ai->ai_addr;
      address = &v4->sin_addr;
      if (local && ((const unsigned char *)address)[0] != 127) continue;
    } else if (ai->ai_family == AF_INET6 && ai->ai_addrlen >= sizeof(struct sockaddr_in6)) {
      const struct sockaddr_in6 *v6 = (const struct sockaddr_in6 *)ai->ai_addr;
      address = &v6->sin6_addr;
      if (local && memcmp(address, &in6addr_loopback, sizeof(v6->sin6_addr))) continue;
    } else continue;
    if (!inet_ntop(ai->ai_family, address, request->address, sizeof(request->address))) {
      request->system_error = errno;
      request->gai = EAI_SYSTEM;
      request->address[0] = 0;
      break;
    }
    request->family = ai->ai_family == AF_INET ? DNS_IPV4 : DNS_IPV6;
    request->gai = 0;
    break;
  }
  if (list) freeaddrinfo(list);
}
