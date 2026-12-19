/* SPDX-License-Identifier: MIT */
#include "tls_client.h"
#include "crypto_provider.h"
#include "tls_memory.h"
#include <errno.h>
#include <string.h>

static const char *const protocols[] = {"http/1.1", NULL};

/* The socket and the M2 ledger belong to the runtime owner. Never execute
 * TLS, certificate parsing or a blocking wait under the ledger mutex. */
static int transport(qaplet_tls *t, unsigned char *dst, const unsigned char *src, size_t n) {
  if (!n) return 0;
  qaplet_runtime *r = t->runtime;
  size_t done = 0;
  pthread_mutex_lock(&r->mutex);
  qaplet_code code = r->snapshot.lifecycle != QAPLET_OPEN ? QAPLET_CANCELLED :
      src ? qaplet_tcp_write(t->socket, src, n, &t->budget, &done) :
            qaplet_tcp_read(t->socket, dst, n, &t->budget, &done);
  int interrupted = code == QAPLET_BUSY && errno == EINTR;
  pthread_mutex_unlock(&r->mutex);
  if (!code) return (int)done;
  if (interrupted) t->budget = 0;
  if (code == QAPLET_BUSY || code == QAPLET_RESOURCE_LIMIT)
    return src ? MBEDTLS_ERR_SSL_WANT_WRITE : MBEDTLS_ERR_SSL_WANT_READ;
  return MBEDTLS_ERR_SSL_INTERNAL_ERROR;
}

static int transmit(void *state, const unsigned char *buf, size_t size) {
  return transport(state, NULL, buf, size);
}

static int receive(void *state, unsigned char *buf, size_t size) {
  return transport(state, buf, NULL, size);
}

static int configure(qaplet_tls *t, const char *hostname,
                     const unsigned char *roots, size_t roots_len) {
  int rc = mbedtls_x509_crt_parse(&t->roots, roots, roots_len);
  if (rc) return rc;
  rc = mbedtls_ssl_config_defaults(&t->config, MBEDTLS_SSL_IS_CLIENT,
                                  MBEDTLS_SSL_TRANSPORT_STREAM, MBEDTLS_SSL_PRESET_DEFAULT);
  if (rc) return rc;
  mbedtls_ssl_conf_authmode(&t->config, MBEDTLS_SSL_VERIFY_REQUIRED);
  mbedtls_ssl_conf_ca_chain(&t->config, &t->roots, NULL);
  mbedtls_ssl_conf_min_tls_version(&t->config, MBEDTLS_SSL_VERSION_TLS1_2);
  mbedtls_ssl_conf_max_tls_version(&t->config, MBEDTLS_SSL_VERSION_TLS1_3);
  mbedtls_ssl_conf_session_tickets(&t->config, MBEDTLS_SSL_SESSION_TICKETS_DISABLED);
  rc = mbedtls_ssl_conf_alpn_protocols(&t->config, protocols);
  if (rc) return rc;
  rc = mbedtls_ssl_setup(&t->ssl, &t->config);
  if (rc) return rc;
  rc = mbedtls_ssl_set_hostname(&t->ssl, hostname);
  if (!rc) mbedtls_ssl_set_bio(&t->ssl, t, transmit, receive, NULL);
  return rc;
}

int qaplet_tls_configure(qaplet_tls *t, const char *hostname,
                         const unsigned char *roots, size_t roots_len) {
  int init = qaplet_crypto_init();
  qaplet_runtime *previous = qaplet_tls_memory_swap(t->runtime);
  mbedtls_ssl_init(&t->ssl);
  mbedtls_ssl_config_init(&t->config);
  mbedtls_x509_crt_init(&t->roots);
  int rc = init ? MBEDTLS_ERR_SSL_INTERNAL_ERROR : configure(t, hostname, roots, roots_len);
  qaplet_tls_memory_swap(previous);
  return rc;
}

void qaplet_tls_free(qaplet_tls *t) {
  qaplet_runtime *previous = qaplet_tls_memory_swap(t->runtime);
  mbedtls_ssl_free(&t->ssl);
  mbedtls_ssl_config_free(&t->config);
  mbedtls_x509_crt_free(&t->roots);
  qaplet_tls_memory_swap(previous);
}

int qaplet_tls_handshake(qaplet_tls *t) {
  qaplet_runtime *previous = qaplet_tls_memory_swap(t->runtime);
  int rc = mbedtls_ssl_handshake(&t->ssl);
  qaplet_tls_memory_swap(previous);
  if (rc) return rc;
  if (mbedtls_ssl_get_verify_result(&t->ssl)) return MBEDTLS_ERR_X509_CERT_VERIFY_FAILED;
  const char *alpn = mbedtls_ssl_get_alpn_protocol(&t->ssl);
  return alpn && !strcmp(alpn, protocols[0]) ? 0 : MBEDTLS_ERR_SSL_NO_APPLICATION_PROTOCOL;
}

int qaplet_tls_read(qaplet_tls *t, unsigned char *buf, size_t len) {
  qaplet_runtime *previous = qaplet_tls_memory_swap(t->runtime);
  int rc = mbedtls_ssl_read(&t->ssl, buf, len);
  qaplet_tls_memory_swap(previous);
  return rc;
}

int qaplet_tls_write(qaplet_tls *t, const unsigned char *buf, size_t len) {
  qaplet_runtime *previous = qaplet_tls_memory_swap(t->runtime);
  int rc = mbedtls_ssl_write(&t->ssl, buf, len);
  qaplet_tls_memory_swap(previous);
  return rc;
}

int qaplet_tls_notify(qaplet_tls *t) {
  qaplet_runtime *previous = qaplet_tls_memory_swap(t->runtime);
  int rc = mbedtls_ssl_close_notify(&t->ssl);
  qaplet_tls_memory_swap(previous);
  return rc;
}

/* One operation per Loop turn. WANT_WRITE retries the same input and length.
 * An exhausted budget yields without waiting for another kernel edge. */
qaplet_code qaplet_tls_step(qaplet_tls *t) {
  qaplet_runtime *r = t->runtime;
  qaplet_tls_exchange *x = t->exchange;
  uint64_t now;
  pthread_mutex_lock(&r->mutex);
  int measured = qaplet_clock_locked(r, &now);
  int stopped = r->snapshot.lifecycle != QAPLET_OPEN || r->snapshot.termination_reason;
  pthread_mutex_unlock(&r->mutex);
  if (!measured) return QAPLET_IO_ERROR;
  if (stopped) return QAPLET_CANCELLED;
  if (now >= t->deadline) return QAPLET_DEADLINE_EXCEEDED;
  if (!t->budget) {
    t->interest = 0;
    return QAPLET_BUSY;
  }
  if (t->interest && !t->events) return QAPLET_BUSY;
  if (t->events & POLLNVAL) return QAPLET_IO_ERROR;
  short events = t->events;
  t->events = t->interest = 0;
  if (t->budget > r->m2_limits.io_block_bytes) t->budget = r->m2_limits.io_block_bytes;
  int rc;
  switch (t->phase) {
    case TLS_CONNECT: {
      pthread_mutex_lock(&r->mutex);
      qaplet_code code = qaplet_tcp_finish(t->socket, events);
      pthread_mutex_unlock(&r->mutex);
      if (code == QAPLET_BUSY) t->interest = POLLOUT;
      if (code) return code;
      t->phase = TLS_HANDSHAKE;
      return QAPLET_BUSY;
    }
    case TLS_HANDSHAKE:
      rc = qaplet_tls_handshake(t);
      if (!rc) {
        x->version = mbedtls_ssl_get_version(&t->ssl);
        x->cipher = mbedtls_ssl_get_ciphersuite(&t->ssl);
        t->phase = TLS_SEND;
        return QAPLET_BUSY;
      }
      break;
    case TLS_SEND:
      rc = qaplet_tls_write(t, x->request + t->sent, x->request_len - t->sent);
      if (rc > 0) {
        t->sent += (size_t)rc;
        if (t->sent == x->request_len) t->phase = TLS_RECEIVE;
        return QAPLET_BUSY;
      }
      break;
    case TLS_RECEIVE: {
      size_t room = x->capacity - x->received;
      rc = qaplet_tls_read(t, room ? x->response + x->received : &t->extra, room ? room : 1);
      if (rc > 0) {
        if (!room) return QAPLET_RESOURCE_LIMIT;
        x->received += (size_t)rc;
        return QAPLET_BUSY;
      }
      /* A TLS 1.3 server can send tickets independently of TLS 1.2
       * ticket negotiation. Never export or reuse the received session. */
      if (rc == MBEDTLS_ERR_SSL_RECEIVED_NEW_SESSION_TICKET) return QAPLET_BUSY;
      if (rc == MBEDTLS_ERR_SSL_PEER_CLOSE_NOTIFY) {
        t->phase = TLS_NOTIFY;
        return QAPLET_BUSY;
      }
      break; /* Raw TCP EOF without close_notify is truncation. */
    }
    case TLS_NOTIFY:
      rc = qaplet_tls_notify(t);
      if (!rc) return QAPLET_OK;
      break;
    default:
      return QAPLET_BAD_STATE;
  }
  if (rc == MBEDTLS_ERR_SSL_WANT_READ || rc == MBEDTLS_ERR_SSL_WANT_WRITE) {
    if (rc == MBEDTLS_ERR_SSL_WANT_READ) ++x->read_waits;
    else ++x->write_waits;
    if (t->budget) t->interest = rc == MBEDTLS_ERR_SSL_WANT_READ ? POLLIN : POLLOUT;
    return QAPLET_BUSY;
  }
  x->tls_error = rc;
  return QAPLET_IO_ERROR;
}

qaplet_code qaplet_tls_run(qaplet_runtime *r, qaplet_tcp_client *client, qaplet_tls_exchange *x) {
  if (!r || !client || !x || !x->hostname || !*x->hostname || !x->roots ||
      !x->roots_len || x->roots_len > (1u << 20) || x->roots[x->roots_len-1] ||
      !x->request || !x->request_len || x->request_len > 65536 ||
      !x->response || !x->capacity || x->capacity > (1u << 20) ||
      !x->timeout_ms || x->timeout_ms > 60000) return QAPLET_INVALID_ARGUMENT;
  qaplet_code code = qaplet_owner(r);
  if (code) return code;
  if (!r->m2_enabled || client->owner.context != r || client->socket.owner != &client->owner ||
      client->socket.state != QAPLET_TCP_CONNECTING) return QAPLET_BAD_STATE;
  qaplet_tls t = {.runtime=r, .socket=&client->socket, .exchange=x, .interest=POLLOUT};
  x->tls_error = 0;
  x->received = x->read_waits = x->write_waits = x->verify_flags = 0;
  x->version = x->cipher = NULL;
  pthread_mutex_lock(&r->mutex);
  uint64_t now;
  if (!qaplet_clock_locked(r, &now) || now > UINT64_MAX - x->timeout_ms * 1000000)
    code = QAPLET_IO_ERROR;
  else t.deadline = now + x->timeout_ms * 1000000;
  pthread_mutex_unlock(&r->mutex);
  if (!code) {
    x->tls_error = qaplet_tls_configure(&t, x->hostname, x->roots, x->roots_len);
    if (x->tls_error) code = QAPLET_IO_ERROR;
    else {
      code = qaplet_tls_drive(r, &t);
      x->verify_flags = mbedtls_ssl_get_verify_result(&t.ssl);
    }
    qaplet_tls_free(&t);
  }
  pthread_mutex_lock(&r->mutex);
  /* Linearize success under the same lock as stop and the final clock
   * observation, including time spent sending the closing notification. */
  if (!code) {
    if (!qaplet_clock_locked(r, &now)) code = QAPLET_IO_ERROR;
    else if (r->snapshot.lifecycle != QAPLET_OPEN || r->snapshot.termination_reason)
      code = QAPLET_CANCELLED;
    else if (now >= t.deadline) code = QAPLET_DEADLINE_EXCEEDED;
  }
  qaplet_code close_code = code ? qaplet_tcp_cancel(t.socket) : qaplet_tcp_close(t.socket);
  pthread_mutex_unlock(&r->mutex);
  if (!code) code = close_code;
  if (code) {
    memset(x->response, 0, x->received);
    x->received = 0;
  }
  return code;
}
