/* SPDX-License-Identifier: MIT */
/* Standalone single-owner loopback control. No runtime or JS callbacks. */
#define _COSMO_SOURCE 1
#include "tcp_transport.h"
#include "tls_memory.h"
#include <errno.h>
#include <mbedtls/ssl.h>
#include <mbedtls/x509_crt.h>
#include <netinet/in.h>
#include <psa/crypto.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/socket.h>
#include <time.h>
#include <unistd.h>

#define CHECK(x) do { if (!(x)) { \
  fprintf(stderr, "download line %d: %s (errno=%d)\n", __LINE__, #x, errno); \
  exit(1); \
} } while (0)

enum { MAX_CLIENTS = 64 };
static unsigned char buffer[1024*1024];
static int handles;
static qaplet_code room(void *ctx) {
  (void)ctx;
  return handles < MAX_CLIENTS ? QAPLET_OK : QAPLET_RESOURCE_LIMIT;
}
static void acquired(void *ctx, int watched) {
  (void)ctx;
  (void)watched;
  CHECK(++handles <= MAX_CLIENTS);
}
static void retired(void *ctx, int watched, int error) {
  (void)ctx;
  (void)watched;
  CHECK(!error && --handles >= 0);
}
static qaplet_tcp_owner owner = {NULL, room, acquired, retired, 0};

/* M4 provider archives use these hooks. This probe has no Runtime ledger. */
void *qaplet_tls_calloc(size_t n, size_t size) { return calloc(n, size); }
void *qaplet_psa_calloc(size_t n, size_t size) { return calloc(n, size); }
void qaplet_provider_free(void *p) { free(p); }

typedef struct {
  int raw;
  qaplet_tcp tcp;
  mbedtls_ssl_context ssl;
  enum { CONNECT, HANDSHAKE, TRIGGER, READ, DONE } phase;
  short want;
  unsigned bytes, chunks;
  double start, first, ms;
} client;

static client clients[MAX_CLIENTS];
static struct pollfd watches[MAX_CLIENTS];
static mbedtls_ssl_config config;
static mbedtls_x509_crt roots;
static const char *const protocols[] = {"http/1.1", NULL};

static double now(void) {
  struct timespec ts;
  CHECK(!clock_gettime(CLOCK_MONOTONIC, &ts));
  return ts.tv_sec * 1000.0 + ts.tv_nsec / 1e6;
}

static void configure(void) {
  CHECK(psa_crypto_init() == PSA_SUCCESS);
  mbedtls_x509_crt_init(&roots);
  CHECK(!mbedtls_x509_crt_parse_file(&roots, "issuer.pem"));
  mbedtls_ssl_config_init(&config);
  CHECK(!mbedtls_ssl_config_defaults(&config, MBEDTLS_SSL_IS_CLIENT,
                                    MBEDTLS_SSL_TRANSPORT_STREAM, MBEDTLS_SSL_PRESET_DEFAULT));
  mbedtls_ssl_conf_authmode(&config, MBEDTLS_SSL_VERIFY_REQUIRED);
  mbedtls_ssl_conf_ca_chain(&config, &roots, NULL);
  mbedtls_ssl_conf_session_tickets(&config, MBEDTLS_SSL_SESSION_TICKETS_DISABLED);
  CHECK(!mbedtls_ssl_conf_alpn_protocols(&config, protocols));
}

static int transmit(void *ctx, const unsigned char *data, size_t length) {
  uint64_t budget = length;
  size_t n;
  qaplet_code code = qaplet_tcp_write(ctx, data, length, &budget, &n);
  if (code == QAPLET_BUSY) return MBEDTLS_ERR_SSL_WANT_WRITE;
  return code ? MBEDTLS_ERR_SSL_INTERNAL_ERROR : (int)n;
}

static int receive(void *ctx, unsigned char *data, size_t length) {
  uint64_t budget = length;
  size_t n;
  qaplet_code code = qaplet_tcp_read(ctx, data, length, &budget, &n);
  if (code == QAPLET_BUSY) return MBEDTLS_ERR_SSL_WANT_READ;
  return code ? MBEDTLS_ERR_SSL_INTERNAL_ERROR : (int)n;
}

static void begin(client *c, int layer, unsigned port) {
  c->start = now();
  c->want = POLLOUT;
  if (!layer) {
    struct sockaddr_in addr = {.sin_family = AF_INET, .sin_port = htons(port),
                               .sin_addr.s_addr = htonl(INADDR_LOOPBACK)};
    c->raw = socket(AF_INET, SOCK_STREAM | SOCK_NONBLOCK | SOCK_CLOEXEC, 0);
    CHECK(c->raw >= 0);
    CHECK(!connect(c->raw, (void *)&addr, sizeof(addr)) || errno == EINPROGRESS);
  } else {
    CHECK(!qaplet_tcp_connect(&c->tcp, &owner, port));
    if (layer == 2) {
      mbedtls_ssl_init(&c->ssl);
      CHECK(!mbedtls_ssl_setup(&c->ssl, &config));
      CHECK(!mbedtls_ssl_set_hostname(&c->ssl, "localhost"));
      mbedtls_ssl_set_bio(&c->ssl, &c->tcp, transmit, receive, NULL);
    }
  }
}

static void advance(client *c, int layer, short events, unsigned size) {
  static const unsigned char trigger[] = "!";
  CHECK(!(events & POLLNVAL));
  if (c->phase == CONNECT) {
    if (layer) {
      qaplet_code code = qaplet_tcp_finish(&c->tcp, events);
      if (code == QAPLET_BUSY) return;
      CHECK(!code);
    } else {
      int error = 0;
      socklen_t len = sizeof(error);
      CHECK((events & POLLOUT) && !getsockopt(c->raw, SOL_SOCKET, SO_ERROR, &error, &len));
      CHECK(len == sizeof(error) && !error);
    }
    c->phase = layer == 2 ? HANDSHAKE : TRIGGER;
  }
  /* Drain buffered TLS plaintext before waiting for another socket edge. */
  for (;;) {
    int rc;
    if (c->phase == HANDSHAKE) {
      rc = mbedtls_ssl_handshake(&c->ssl);
      if (!rc) {
        CHECK(!mbedtls_ssl_get_verify_result(&c->ssl));
        const char *alpn = mbedtls_ssl_get_alpn_protocol(&c->ssl);
        CHECK(alpn && !strcmp(alpn, protocols[0]));
        c->phase = TRIGGER;
        continue;
      }
    } else if (c->phase == TRIGGER) {
      if (!layer) rc = send(c->raw, trigger, 1, MSG_NOSIGNAL);
      else if (layer == 1) rc = transmit(&c->tcp, trigger, 1);
      else rc = mbedtls_ssl_write(&c->ssl, trigger, 1);
      if (rc == 1) {
        c->phase = READ;
        continue;
      }
    } else {
      if (!layer) rc = recv(c->raw, buffer, owner.block_bytes, 0);
      else if (layer == 1) rc = receive(&c->tcp, buffer, owner.block_bytes);
      else rc = mbedtls_ssl_read(&c->ssl, buffer, owner.block_bytes);
      if (layer == 2 && rc == MBEDTLS_ERR_SSL_RECEIVED_NEW_SESSION_TICKET) continue;
      if (rc > 0) {
        if (!c->chunks++) c->first = now() - c->start;
        c->bytes += rc;
        CHECK(c->bytes <= size);
        continue;
      }
      if (layer == 2 ? rc == MBEDTLS_ERR_SSL_PEER_CLOSE_NOTIFY : !rc) {
        CHECK(c->bytes == size);
        c->ms = now() - c->start;
        c->phase = DONE;
        return;
      }
    }
    if (!layer && rc < 0 && (errno == EINTR || errno == EAGAIN || errno == EWOULDBLOCK))
      c->want = c->phase == READ ? POLLIN : POLLOUT;
    else if (rc == MBEDTLS_ERR_SSL_WANT_READ) c->want = POLLIN;
    else if (rc == MBEDTLS_ERR_SSL_WANT_WRITE) c->want = POLLOUT;
    else {
      fprintf(stderr, "phase %d, rc %d\n", c->phase, rc);
      exit(1);
    }
    return;
  }
}

static unsigned number(const char *s, unsigned max) {
  char *end;
  unsigned long n = strtoul(s, &end, 10);
  CHECK(n && n <= max && !*end);
  return n;
}

int main(int argc, char **argv) {
  CHECK(argc == 6 && strlen(argv[1]) == 2 && argv[1][0] == 'D');
  int layer = argv[1][1] - '0';
  CHECK(layer >= 0 && layer <= 2);
  unsigned port = number(argv[2], 65535), size = number(argv[3], 256*1024*1024);
  unsigned count = number(argv[4], MAX_CLIENTS);
  owner.block_bytes = number(argv[5], sizeof(buffer));
  if (layer == 2) configure();
  double start = now();
  for (unsigned i = 0; i < count; i++) begin(&clients[i], layer, port);
  unsigned left = count;
  while (left) {
    for (unsigned i = 0; i < count; i++) {
      client *c = &clients[i];
      if (c->phase == DONE) watches[i] = (struct pollfd){-1, 0, 0};
      else if (layer) watches[i] = qaplet_tcp_watch(&c->tcp, c->want);
      else watches[i] = (struct pollfd){c->raw, c->want, 0};
    }
    int rc = poll(watches, count, 10000);
    if (rc < 0 && errno == EINTR) continue;
    CHECK(rc > 0);
    for (unsigned i = 0; i < count; i++) {
      if (!watches[i].revents) continue;
      client *c = &clients[i];
      advance(c, layer, watches[i].revents, size);
      if (c->phase == DONE) --left;
    }
  }
  double elapsed = now() - start;
  printf("{\"elapsed\":%.6f,\"samples\":[", elapsed);
  for (unsigned i = 0; i < count; i++) {
    client *c = &clients[i];
    if (layer == 2) mbedtls_ssl_free(&c->ssl);
    if (layer) CHECK(!qaplet_tcp_close(&c->tcp));
    else CHECK(!close(c->raw));
    printf("%s{\"bytes\":%u,\"chunks\":%u,\"firstMs\":%.6f,\"ms\":%.6f}",
           i ? "," : "", c->bytes, c->chunks, c->first, c->ms);
  }
  if (layer == 2) {
    mbedtls_ssl_config_free(&config);
    mbedtls_x509_crt_free(&roots);
  }
  CHECK(!handles);
  puts("]}");
  return 0;
}
