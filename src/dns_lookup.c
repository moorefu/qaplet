/* SPDX-License-Identifier: MIT */
#include "dns_lookup.h"
#include <errno.h>
#include <netdb.h>
#include <netinet/in.h>
#include <string.h>
#include <strings.h>
#include <sys/socket.h>

enum { DNS_UNSPEC = 0, DNS_IPV4 = 4, DNS_IPV6 = 6 };

static int is_localhost(const char *host) {
  return !strcasecmp(host, "localhost") || !strcasecmp(host, "localhost.");
}

static int numeric_host(const char *host) {
  struct in_addr v4;
  struct in6_addr v6;
  return inet_pton(AF_INET, host, &v4) == 1 || inet_pton(AF_INET6, host, &v6) == 1;
}

/* ASCII host labels, including an optional final root dot. Reject malformed
 * numeric literals before the resolver can interpret them as search names. */
static int valid_hostname(const char *host, size_t length) {
  if (host[length - 1] == '.') --length;
  if (!length || length > 253) return 0;
  size_t label = 0;
  int named = 0;
  for (size_t i = 0; i < length; ++i) {
    unsigned char c = host[i];
    if (c == '.') {
      if (!label || host[i - 1] == '-') return 0;
      label = 0;
      continue;
    }
    if ((c >= 'a' && c <= 'z') || (c >= 'A' && c <= 'Z') || c == '_') named = 1;
    else if (c == '-' && label) named = 1;
    else if (c < '0' || c > '9') return 0;
    if (++label > 63) return 0;
  }
  return named && label && host[length - 1] != '-';
}

qaplet_code qaplet_dns_prepare(qaplet_dns_request *request, const char *host, size_t length, int family) {
  if (!request || !host || !length) return QAPLET_INVALID_ARGUMENT;
  if (family != DNS_UNSPEC && family != DNS_IPV4 && family != DNS_IPV6)
    return QAPLET_INVALID_ARGUMENT;
  if (length >= sizeof(request->host)) return QAPLET_VALUE_TOO_LARGE;
  if (memchr(host, 0, length)) return QAPLET_INVALID_ARGUMENT;
  char input[sizeof(request->host)];
  memcpy(input, host, length);
  input[length] = 0;
  if (!numeric_host(input) && !valid_hostname(input, length)) return QAPLET_INVALID_ARGUMENT;
  memset(request, 0, sizeof(*request));
  request->family = family;
  memcpy(request->host, input, length + 1);
  return QAPLET_OK;
}

void qaplet_dns_resolve(qaplet_dns_request *request) {
  int local = is_localhost(request->host);
  struct addrinfo hints = {
    .ai_family = request->family == DNS_IPV4 ? AF_INET :
                 request->family == DNS_IPV6 ? AF_INET6 : AF_UNSPEC,
    .ai_socktype = SOCK_STREAM,
    .ai_flags = numeric_host(request->host) ? AI_NUMERICHOST : 0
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
    qaplet_dns_address answer = {.family = ai->ai_family == AF_INET ? DNS_IPV4 : DNS_IPV6};
    if (!inet_ntop(ai->ai_family, address, answer.address, sizeof(answer.address))) {
      request->system_error = errno;
      request->gai = EAI_SYSTEM;
      break;
    }
    unsigned i = 0;
    while (i < request->count && strcmp(request->answers[i].address, answer.address)) ++i;
    if (i < request->count) continue;
    if (request->count == QAPLET_DNS_MAX_ADDRESSES) {
      /* Never report a truncated list as a complete answer. */
      request->system_error = EOVERFLOW;
      request->gai = EAI_SYSTEM;
      break;
    }
    request->answers[request->count++] = answer;
    request->gai = 0;
  }
  if (list) freeaddrinfo(list);
  if (request->gai) {
    request->count = 0;
  } else {
    request->family = request->answers[0].family;
    memcpy(request->address, request->answers[0].address, sizeof(request->address));
  }
}
