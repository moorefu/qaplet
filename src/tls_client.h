/* SPDX-License-Identifier: MIT */
#ifndef QAPLET_TLS_CLIENT_H
#define QAPLET_TLS_CLIENT_H
#include "tcp_client.h"
#include <mbedtls/ssl.h>
#include <mbedtls/x509_crt.h>

/* Private, one bounded exchange on the owner, driven by the normal Loop.
 * Caller owns buffers until return. Only consume plaintext after success.
 * Trust is exactly the caller's PEM roots (length includes final NUL). */
typedef struct {
  const char *hostname;
  const unsigned char *roots, *request;
  size_t roots_len, request_len;
  unsigned char *response;
  size_t capacity, received;
  uint64_t timeout_ms;
  int tls_error;
  uint32_t verify_flags;
  const char *version, *cipher;
  unsigned read_waits, write_waits;
} qaplet_tls_exchange;

typedef struct qaplet_tls {
  qaplet_runtime *runtime;
  qaplet_tcp *socket;
  qaplet_tls_exchange *exchange;
  mbedtls_ssl_context ssl;
  mbedtls_ssl_config config;
  mbedtls_x509_crt roots;
  uint64_t deadline, budget;
  size_t sent;
  short interest, events;
  unsigned char extra;
  enum { TLS_CONNECT, TLS_HANDSHAKE, TLS_SEND, TLS_RECEIVE, TLS_NOTIFY } phase;
} qaplet_tls;

#pragma GCC visibility push(hidden)
/* The stream caller owns initialized contexts and supplies NUL-terminated
 * PEM roots. Hostname and PEM are only borrowed during configuration. */
int qaplet_tls_configure(qaplet_tls *, const char *, const unsigned char *, size_t);
/* Consumes an owned CONNECTING socket on valid entry, even on TLS errors. */
qaplet_code qaplet_tls_run(qaplet_runtime *, qaplet_tcp_client *, qaplet_tls_exchange *);
qaplet_code qaplet_tls_drive(qaplet_runtime *, qaplet_tls *);
qaplet_code qaplet_tls_step(qaplet_tls *);
#pragma GCC visibility pop
#endif
