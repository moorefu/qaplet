/* SPDX-License-Identifier: MIT
 * Standalone sibling of scripts/m42/iocp/probe.c, with its own main. */
#define main tcp_probe_main
#include "probe.c"
#undef main

#ifdef __x86_64__
#include <stdlib.h>
#include <mbedtls/ssl.h>
#include <mbedtls/x509_crt.h>
#include <psa/crypto.h>
#include "tls_memory.h"

/* Same provider archives, no Runtime ledger in this standalone process. */
void *qaplet_tls_calloc(size_t n, size_t size) { return calloc(n, size); }
void *qaplet_psa_calloc(size_t n, size_t size) { return calloc(n, size); }
void qaplet_provider_free(void *p) { free(p); }

struct peer {
  struct slot *io;
  mbedtls_ssl_context ssl;
  mbedtls_ssl_config cfg;
  mbedtls_x509_crt cert;
  enum state pending;
  unsigned requested, reads, writes;
  int done;
};
static struct peer peers[2] = {{.io = CLIENT(0)}, {.io = SERVER(0)}};
static mbedtls_pk_context key;
static const char *const protocols[] = {"http/1.1", NULL};

/* One in-flight slice per endpoint. Even inline success must yield.
 * Only consume the completed prefix when Mbed TLS retries the BIO. */
static int bio(struct peer *p, const unsigned char *src, unsigned char *dst, size_t n) {
  struct slot *s = p->io;
  enum state op = src ? SEND : RECEIVE;
  if (s->state != IDLE || !n) return MBEDTLS_ERR_SSL_INTERNAL_ERROR;
  if (p->pending != IDLE) {
    if (p->pending != op || !s->bytes || s->bytes > p->requested || s->bytes > n ||
        (src && memcmp(src, s->data, s->bytes))) return MBEDTLS_ERR_SSL_INTERNAL_ERROR;
    if (dst) memcpy(dst, s->data, s->bytes);
    p->pending = IDLE;
    return s->bytes;
  }
  p->requested = n < sizeof(s->data) ? n : sizeof(s->data);
  if (src) memcpy(s->data, src, p->requested);
  if (!transfer(s, op, p->requested)) return MBEDTLS_ERR_SSL_INTERNAL_ERROR;
  p->pending = op;
  return src ? MBEDTLS_ERR_SSL_WANT_WRITE : MBEDTLS_ERR_SSL_WANT_READ;
}

static int tx(void *ctx, const unsigned char *buf, size_t n) {
  return bio(ctx, buf, NULL, n);
}
static int rx(void *ctx, unsigned char *buf, size_t n) {
  return bio(ctx, NULL, buf, n);
}

static int configure(struct peer *p, int server, const char *name) {
  mbedtls_ssl_init(&p->ssl);
  mbedtls_ssl_config_init(&p->cfg);
  mbedtls_x509_crt_init(&p->cert);
  CHECK(!mbedtls_x509_crt_parse_file(&p->cert, server ? "leaf.pem" : "issuer.pem"));
  CHECK(!mbedtls_ssl_config_defaults(&p->cfg, server ? MBEDTLS_SSL_IS_SERVER :
      MBEDTLS_SSL_IS_CLIENT, MBEDTLS_SSL_TRANSPORT_STREAM, MBEDTLS_SSL_PRESET_DEFAULT));
  CHECK(!mbedtls_ssl_conf_alpn_protocols(&p->cfg, protocols));
  if (server) {
    CHECK(!mbedtls_pk_parse_keyfile(&key, "leaf.key", NULL));
    CHECK(!mbedtls_ssl_conf_own_cert(&p->cfg, &p->cert, &key));
    mbedtls_ssl_conf_new_session_tickets(&p->cfg, 0);
  } else {
    mbedtls_ssl_conf_authmode(&p->cfg, MBEDTLS_SSL_VERIFY_REQUIRED);
    mbedtls_ssl_conf_ca_chain(&p->cfg, &p->cert, NULL);
    mbedtls_ssl_conf_session_tickets(&p->cfg, MBEDTLS_SSL_SESSION_TICKETS_DISABLED);
  }
  CHECK(!mbedtls_ssl_setup(&p->ssl, &p->cfg));
  if (!server) CHECK(!mbedtls_ssl_set_hostname(&p->ssl, name));
  mbedtls_ssl_set_bio(&p->ssl, p, tx, rx, NULL);
  return 1;
}

static int want(struct peer *p, int rc) {
  if (rc == MBEDTLS_ERR_SSL_WANT_READ && p->io->state == RECEIVE) ++p->reads;
  else if (rc == MBEDTLS_ERR_SSL_WANT_WRITE && p->io->state == SEND) ++p->writes;
  else {
    fprintf(stderr, "unexpected TLS rc=%d io=%d\n", rc, p->io->state);
    return 0;
  }
  return 1;
}

/* Resume only the peer whose packet arrived. No helper thread. */
static int handshake(int negative) {
  for (int steps = 0; steps < 512; ++steps) {
    for (int i = 0; i < 2; ++i) {
      struct peer *p = &peers[i];
      if (p->done || p->io->state != IDLE) continue;
      int rc = mbedtls_ssl_handshake(&p->ssl);
      if (negative && !i && rc == MBEDTLS_ERR_X509_CERT_VERIFY_FAILED) {
        uint32_t flags = mbedtls_ssl_get_verify_result(&p->ssl);
        CHECK(flags == MBEDTLS_X509_BADCERT_CN_MISMATCH);
        printf("rejected wrong hostname rc=%d flags=%u\n", rc, flags);
        /* Fatal verification can return with an alert send still in
         * flight. Retire both sides before draining in either order. */
        for (int j = 0; j < 2; ++j) {
          struct slot *s = peers[j].io;
          if (s->state != IDLE) CHECK(retire(s));
        }
        while (drained < submitted) {
          struct qaplet_nt_packet event;
          CHECK(take(&event, LIMIT));
          CHECK(event.key == 2 || event.key == 3);
          struct peer *owner = &peers[event.key - 2];
          CHECK(owner->pending != IDLE && event.bytes <= owner->requested);
          if (event.error == kNtErrorOperationAborted) ++aborted;
          else {
            CHECK(!event.error && event.bytes);
            ++late;
            printf("late %s key=%" PRIu64 " bytes=%u\n",
                   owner->pending == SEND ? "send" : "receive", event.key, event.bytes);
          }
          owner->pending = IDLE;
        }
        return 1;
      }
      if (negative && i && rc == MBEDTLS_ERR_SSL_FATAL_ALERT_MESSAGE) p->done = 1;
      else if (rc) CHECK(want(p, rc));
      else {
        const char *alpn = mbedtls_ssl_get_alpn_protocol(&p->ssl);
        CHECK(!negative && alpn && !strcmp(alpn, protocols[0]));
        CHECK(p->pending == IDLE && p->reads && p->writes);
        p->done = 1;
      }
    }
    if (peers[0].done && peers[1].done) return !negative;
    struct qaplet_nt_packet event;
    CHECK(take(&event, LIMIT) && !event.error && event.bytes);
    slots[event.key - 1].bytes = event.bytes;
  }
  return 0;
}

/* The small fixed record fits a single SSL write, but spans BIO slices. */
static int record(struct peer *from, struct peer *to, unsigned char marker) {
  unsigned char msg[257], reply[sizeof(msg)];
  memset(msg, marker, sizeof(msg));
  int rc;
  while ((rc = mbedtls_ssl_write(&from->ssl, msg, sizeof(msg))) < 0)
    CHECK(want(from, rc) && finish(from->io, NULL));
  CHECK(rc == (int)sizeof(msg));
  size_t got = 0;
  while (got < sizeof(reply)) {
    rc = mbedtls_ssl_read(&to->ssl, reply + got, sizeof(reply) - got);
    if (rc < 0) CHECK(want(to, rc) && finish(to->io, NULL));
    else { CHECK(rc > 0); got += rc; }
  }
  CHECK(!memcmp(msg, reply, sizeof(msg)));
  return 1;
}

static int session(int negative) {
  uint32_t len = sizeof(target);
  local.sin_addr.s_addr = htonl(INADDR_LOOPBACK);
  port = CreateIoCompletionPort(-1, 0, 0, 1);
  CHECK(port && create(LISTENER));
  CHECK(!__imp_bind(LISTENER->socket, &local, sizeof(local)));
  CHECK(!__imp_listen(LISTENER->socket, 1));
  CHECK(!__imp_getsockname(LISTENER->socket, &target, &len));
  CHECK(extension(LISTENER, (struct NtGuid)WSAID_ACCEPTEX, &accept_ex));
  CHECK(connect_pair(0));
  struct peer *c = peers, *s = peers + 1;
  CHECK(psa_crypto_init() == PSA_SUCCESS);
  CHECK(configure(c, 0, negative ? "wrong.invalid" : "localhost"));
  CHECK(configure(s, 1, NULL));
  CHECK(GetProcessHandleCount(GetCurrentProcess(), &live_handles));
  CHECK(handshake(negative));
  if (negative) return 1;
  CHECK(!mbedtls_ssl_get_verify_result(&c->ssl));
  printf("localhost verify_flags=0 ALPN=http/1.1 %s %s\n",
         mbedtls_ssl_get_version(&c->ssl), mbedtls_ssl_get_ciphersuite(&c->ssl));
  printf("handshake WANT_READ/WRITE client=%u/%u server=%u/%u\n",
         c->reads, c->writes, s->reads, s->writes);
  CHECK(record(c, s, 'C') && record(s, c, 'S'));
  puts("plaintext checked 257 bytes each way");
  for (int i = 0; i < 2; ++i) {
    struct peer *p = &peers[i];
    unsigned char byte;
    int rc = mbedtls_ssl_read(&p->ssl, &byte, 1);
    CHECK(rc == MBEDTLS_ERR_SSL_WANT_READ && want(p, rc));
  }
  CHECK(submitted - drained == 2 && cancel_one(c->io, 0));
  CHECK(aborted == 1 && submitted - drained == 1 && s->io->state == RECEIVE);
  puts("explicit abort drained, one TLS receive left for shutdown");
  return 1;
}

static int run_tls(int negative) {
  struct NtWsaData data;
  CHECK(!WSAStartup(0x0202, &data));
  for (unsigned i = 0; i < sizeof(slots) / sizeof(*slots); ++i)
    slots[i].socket = UINT64_MAX;
  mbedtls_pk_init(&key);
  int ok = session(negative);
  int clean = cleanup();
  for (int i = 0; i < 2; ++i) {
    mbedtls_ssl_free(&peers[i].ssl);
    mbedtls_ssl_config_free(&peers[i].cfg);
    mbedtls_x509_crt_free(&peers[i].cert);
  }
  mbedtls_pk_free(&key);
  mbedtls_psa_crypto_free();
  CHECK(!WSACleanup());
  CHECK(ok && clean && (negative || aborted == 2));
  puts(negative ? "PASS hostname rejection" : "PASS TLS IOCP cancel and final drain");
  return 1;
}
#endif

int main(int argc, char **argv) {
  int negative = argc == 2 && !strcmp(argv[1], "--wrong-host");
  if (argc != 1 && !negative) return 2;
#ifdef __x86_64__
  if (IsWindows()) return !run_tls(negative);
#endif
  return 77;
}
