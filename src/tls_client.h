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
/* Configure initializes contexts and borrows hostname and PEM only during
 * the call. Free once even on failure, before runtime teardown. All calls
 * run on the owner thread outside the runtime mutex. */
int qaplet_tls_configure(qaplet_tls *, const char *, const unsigned char *, size_t);
void qaplet_tls_free(qaplet_tls *);
/* Preserve retry codes. Handshake success requires verified HTTP/1.1. */
int qaplet_tls_handshake(qaplet_tls *t);
int qaplet_tls_read(qaplet_tls *t, unsigned char *buf, size_t len);
int qaplet_tls_write(qaplet_tls *t, const unsigned char *buf, size_t len);
int qaplet_tls_notify(qaplet_tls *t);
/* Consumes an owned CONNECTING socket on valid entry, even on TLS errors. */
qaplet_code qaplet_tls_run(qaplet_runtime *, qaplet_tcp_client *, qaplet_tls_exchange *);
qaplet_code qaplet_tls_drive(qaplet_runtime *, qaplet_tls *);
qaplet_code qaplet_tls_step(qaplet_tls *);
#pragma GCC visibility pop
#endif
