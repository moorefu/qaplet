/* SPDX-License-Identifier: MIT */
#include "http_response.h"
#include <string.h>

static int field(const unsigned char *key, size_t n, const char *lower) {
  if (strlen(lower) != n) return 0;
  for (size_t i = 0; i < n; ++i) {
    unsigned c = key[i];
    if (c >= 'A' && c <= 'Z') c += 'a' - 'A';
    if (c != (unsigned char)lower[i]) return 0;
  }
  return 1;
}

int qaplet_http_body(const unsigned char *data, size_t size,
                     const unsigned char **body, size_t *length) {
  if (!body || !length) return -1;
  *body = NULL;
  *length = 0;
  if (!data || size > (1u << 20)) return -1;
  size_t cap = size < 16384 ? size : 16384;
  size_t pos = 0, bytes = 0;
  int seen = 0;
  for (unsigned line = 0; line <= 65; ++line) {
    size_t start = pos;
    while (pos < cap && data[pos] != '\r') {
      if (data[pos] < 32 || data[pos] > 126) return -1;
      ++pos;
    }
    if (pos + 2 > cap || data[pos + 1] != '\n') return -1;
    size_t end = pos;
    pos += 2;
    if (!line) {
      static const char status[] = "HTTP/1.1 200 ";
      if (end < sizeof status - 1 || memcmp(data, status, sizeof status - 1)) return -1;
      continue;
    }
    if (start == end) {
      if (!seen || bytes != size - pos) return -1;
      *body = data + pos;
      *length = bytes;
      return 0;
    }
    size_t i = start;
    for (; i < end && data[i] != ':'; ++i) {
      unsigned c = data[i];
      if (c != '-' && !(c >= 'a' && c <= 'z') && !(c >= 'A' && c <= 'Z') &&
          !(c >= '0' && c <= '9')) return -1;
    }
    if (i == start || i == end) return -1;
    const unsigned char *key = data + start;
    size_t n = i - start;
    if (field(key, n, "transfer-encoding") || field(key, n, "content-encoding") ||
        field(key, n, "content-range") || field(key, n, "trailer")) return -1;
    if (!field(key, n, "content-length")) continue;
    if (seen) return -1;
    seen = 1;
    ++i;
    while (i < end && data[i] == ' ') ++i;
    while (i < end && data[end - 1] == ' ') --end;
    if (i == end) return -1;
    for (; i < end; ++i) {
      if (data[i] < '0' || data[i] > '9') return -1;
      /* Previous iteration bounded bytes to at most 1 MiB. */
      bytes = bytes * 10 + (data[i] - '0');
      if (bytes > size) return -1;
    }
  }
  return -1;
}
