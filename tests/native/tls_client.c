/* SPDX-License-Identifier: MIT */
/* Local-only APE integration probe. The test owns the listening port and CA. */
#include "tls_client.h"
#include "crypto_provider.h"
#include "http_response.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>

#define CHECK(c) do { if (!(c)) { fprintf(stderr, "TLS line %d: %s\n", __LINE__, #c); exit(1); } } while (0)

static void *stop(void *arg) {
  usleep(120000);
  CHECK(!qaplet_request_stop(arg, NULL));
  return NULL;
}

int main(int argc, char **argv) {
  CHECK(argc == 5 || argc == 6);
  int archive = argc == 6;
  CHECK(archive == !strcmp(argv[4], "archive"));
  char *end;
  long port = strtol(argv[1], &end, 10);
  CHECK(!*end && port > 0 && port <= 65535);
  const char *mode = argv[4];
  unsigned char roots[16384];
  static unsigned char reply[65536];
  FILE *file = fopen(argv[2], "rb");
  CHECK(file);
  size_t n = fread(roots, 1, sizeof roots - 1, file);
  CHECK(n && feof(file) && !ferror(file) && !fclose(file));
  roots[n] = 0;
  qaplet_runtime *r = NULL;
  qaplet_config config = QAPLET_CONFIG_INIT;
  qaplet_m2_config limits = QAPLET_M2_CONFIG_INIT;
  limits.limits.io_block_bytes = 97;
  limits.limits.pump_io_bytes = archive ? 4096 : 1;
  CHECK(!qaplet_create_m2(&config, &limits, &r, NULL));
  qaplet_tcp_client client = {0};
  pthread_mutex_lock(&r->mutex);
  client.owner = qaplet_tcp_m2_locked(r);
  CHECK(!qaplet_tcp_connect(&client.socket, &client.owner, (uint16_t)port));
  pthread_mutex_unlock(&r->mutex);
  static const unsigned char request[] = "GET /hello HTTP/1.1\r\nHost: localhost\r\nConnection: close\r\n\r\n";
  char get[192];
  int len = snprintf(get, sizeof get, "GET /commander/-/commander-15.0.0.tgz HTTP/1.1\r\n"
                     "Host: localhost:%ld\r\nConnection: close\r\n\r\n", port);
  CHECK(len > 0 && (size_t)len < sizeof get);
  qaplet_tls_exchange x = {.hostname=argv[3], .roots=roots, .roots_len=n+1,
    .request=archive ? (const unsigned char *)get : request,
    .request_len=archive ? (size_t)len : sizeof request-1, .response=reply,
    .capacity=archive ? sizeof reply : !strcmp(mode, "limit") ? 8 : 8192,
    .timeout_ms=!strcmp(mode, "deadline") ? 100 : 3000};
  pthread_t thread;
  int cancel = !strcmp(mode, "cancel");
  if (cancel) CHECK(!pthread_create(&thread, NULL, stop, r));
  qaplet_code code = qaplet_tls_run(r, &client, &x);
  if (cancel) CHECK(!pthread_join(thread, NULL));
  printf("status=%d tls=%d verify=%u size=%zu read=%u write=%u %s %s\n",
         code, x.tls_error, x.verify_flags, x.received, x.read_waits, x.write_waits,
         x.version ? x.version : "-", x.cipher ? x.cipher : "-");
  fflush(stdout);
  CHECK(client.socket.fd == -1);
  int result = 0;
  if (archive) {
    CHECK(!code && !x.verify_flags);
    const unsigned char *body;
    size_t size;
    if (qaplet_http_body(reply, x.received, &body, &size)) {
      CHECK(!body && !size);
      result = 41;
    } else {
      unsigned char digest[64];
      char hex[129];
      CHECK(!qaplet_crypto_digest(QAPLET_CRYPTO_SHA512, body, size, digest, sizeof digest));
      for (size_t i = 0; i < sizeof digest; ++i)
        snprintf(hex + i * 2, 3, "%02x", (unsigned)digest[i]);
      if (strcmp(hex, argv[5])) result = 42;
      else CHECK(fwrite(body, 1, size, stdout) == size);
    }
  } else if (!strcmp(mode, "ok")) {
    CHECK(!code && !x.verify_flags && x.received && x.read_waits > x.received && x.write_waits > sizeof request);
    CHECK(fwrite(reply, 1, x.received, stdout) == x.received);
  } else {
    CHECK(!x.received);
    if (!strcmp(mode, "limit")) CHECK(code == QAPLET_RESOURCE_LIMIT);
    else if (!strcmp(mode, "deadline")) CHECK(code == QAPLET_DEADLINE_EXCEEDED);
    else if (cancel) CHECK(code == QAPLET_CANCELLED || code == QAPLET_EXECUTION_STOPPED);
    else if (!strcmp(mode, "cert")) CHECK(code == QAPLET_IO_ERROR && x.verify_flags && x.verify_flags != UINT32_MAX);
    else CHECK(code == QAPLET_IO_ERROR);
  }
  qaplet_drive_result drive = QAPLET_DRIVE_RESULT_INIT;
  CHECK(!qaplet_close(r, NULL));
  CHECK(!qaplet_quiesce(r, 3000, &drive, NULL) && drive.reason == QAPLET_DRIVE_QUIESCENT);
  qaplet_m2_snapshot state = QAPLET_M2_SNAPSHOT_INIT;
  CHECK(!qaplet_get_m2_snapshot(r, &state, NULL));
  CHECK(!state.native_handles && !state.reactor_registrations && !state.native_uncertain_handles);
  CHECK(!qaplet_destroy(r, NULL));
  return result;
}
