/* SPDX-License-Identifier: MIT */
/* Local-only APE integration probe. The test owns the listening port and CA. */
#include "tls_client.h"
#include "crypto_provider.h"
#include "tls_memory.h"
#include "http_response.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>

#define CHECK(c) do { if (!(c)) { fprintf(stderr, "TLS line %d: %s\n", __LINE__, #c); exit(1); } } while (0)

static qaplet_snapshot snapshot(qaplet_runtime *r) {
  qaplet_snapshot state = QAPLET_SNAPSHOT_INIT;
  CHECK(!qaplet_get_snapshot(r, &state, NULL));
  return state;
}

static void destroy(qaplet_runtime *r) {
  qaplet_drive_result drive = QAPLET_DRIVE_RESULT_INIT;
  CHECK(!qaplet_close(r, NULL));
  CHECK(!qaplet_quiesce(r, 3000, &drive, NULL) && drive.reason == QAPLET_DRIVE_QUIESCENT);
  qaplet_m2_snapshot state = QAPLET_M2_SNAPSHOT_INIT;
  CHECK(!qaplet_get_m2_snapshot(r, &state, NULL));
  CHECK(!state.native_handles && !state.reactor_registrations && !state.native_uncertain_handles);
  CHECK(!qaplet_destroy(r, NULL));
}

static void *worker(void *unused) {
  (void)unused;
  for (int i = 0; i < 256; ++i) {
    void *p = qaplet_psa_calloc(3, 17);
    CHECK(p && !((uintptr_t)p % _Alignof(max_align_t)));
    qaplet_provider_memory m = qaplet_psa_memory_snapshot();
    CHECK(m.live_bytes >= 51 && m.peak_bytes >= m.live_bytes);
    qaplet_provider_free(p);
  }
  return qaplet_psa_calloc(3, 17);
}

/* Keep synthetic high water out of the real exchange measurements. */
static void audit(qaplet_runtime *a, const unsigned char *roots, size_t size) {
  qaplet_config config = QAPLET_CONFIG_INIT;
  qaplet_m2_config limits = QAPLET_M2_CONFIG_INIT;
  qaplet_runtime *b = NULL;
  CHECK(!qaplet_create_m2(&config, &limits, &b, NULL));
  size_t base_a = snapshot(a).native_current_bytes, base_b = snapshot(b).native_current_bytes;
  CHECK(!qaplet_crypto_init());
  size_t base_psa = qaplet_psa_memory_snapshot().live_bytes;
  CHECK(!qaplet_tls_calloc(1, 1));
  CHECK(!qaplet_tls_memory_swap(a));
  CHECK(!qaplet_psa_calloc(0, 1) && !qaplet_psa_calloc(SIZE_MAX, 2));
  CHECK(!qaplet_tls_calloc(1, SIZE_MAX));
  void *shared = qaplet_psa_calloc(3, 17);
  CHECK(shared && snapshot(a).native_current_bytes == base_a);
  size_t charge = qaplet_psa_memory_snapshot().live_bytes - base_psa;
  CHECK(charge > 51);
  void *local = qaplet_tls_calloc(3, 17);
  CHECK(local && snapshot(a).native_current_bytes == base_a + charge);
  CHECK(qaplet_tls_memory_swap(b) == a);
  pthread_t threads[4];
  void *blocks[4];
  for (int i = 0; i < 4; ++i) CHECK(!pthread_create(&threads[i], NULL, worker, NULL));
  for (int i = 0; i < 4; ++i) CHECK(!pthread_join(threads[i], &blocks[i]) && blocks[i]);
  qaplet_provider_memory m = qaplet_psa_memory_snapshot();
  CHECK(m.live_bytes == base_psa + 5 * charge && m.peak_bytes >= m.live_bytes);
  for (int i = 0; i < 4; ++i) qaplet_provider_free(blocks[i]);
  qaplet_provider_free(shared);
  qaplet_provider_free(local);
  CHECK(qaplet_tls_memory_swap(NULL) == b);
  CHECK(snapshot(a).native_current_bytes == base_a && snapshot(b).native_current_bytes == base_b);
  CHECK(qaplet_psa_memory_snapshot().live_bytes == base_psa);
  CHECK(qaplet_psa_memory_snapshot().peak_bytes >= m.peak_bytes);

  /* Importing the first volatile key grows PSA's process-wide slot table.
   * Measure its retained cost without TLS or a live key. */
  unsigned char digest[32];
  CHECK(!qaplet_crypto_hmac(QAPLET_CRYPTO_SHA256, "a", 1, "b", 1, digest, sizeof digest));
  size_t warm = qaplet_psa_memory_snapshot().live_bytes;
  CHECK(warm >= base_psa);
  CHECK(!qaplet_crypto_hmac(QAPLET_CRYPTO_SHA256, "a", 1, "b", 1, digest, sizeof digest));
  CHECK(qaplet_psa_memory_snapshot().live_bytes == warm);

  qaplet_tls first = {.runtime=a}, second = {.runtime=b};
  CHECK(!qaplet_tls_configure(&first, "localhost", roots, size));
  size_t delta = snapshot(a).native_current_bytes - base_a;
  CHECK(snapshot(a).native_current_bytes > base_a && snapshot(b).native_current_bytes == base_b);
  CHECK(!qaplet_tls_configure(&second, "localhost", roots, size));
  CHECK(snapshot(b).native_current_bytes == base_b + delta);
  size_t shared_pair = qaplet_psa_memory_snapshot().live_bytes;
  qaplet_tls_free(&first);
  CHECK(snapshot(a).native_current_bytes == base_a);
  CHECK(snapshot(b).native_current_bytes == base_b + delta);
  qaplet_tls_free(&second);
  CHECK(snapshot(b).native_current_bytes == base_b);
  CHECK(qaplet_tls_configure(&second, "localhost", (const unsigned char *)"bad", 4));
  qaplet_tls_free(&second);
  CHECK(snapshot(b).native_current_bytes == base_b);
  CHECK(!qaplet_tls_memory_swap(b));
  CHECK(!qaplet_tls_calloc(1, snapshot(b).limits.native_storage_bytes));
  CHECK(qaplet_tls_memory_swap(NULL) == b);
  CHECK(snapshot(b).termination_reason == QAPLET_MEMORY_LIMIT);
  CHECK(snapshot(b).native_current_bytes == base_b);
  destroy(b);
  CHECK(snapshot(a).native_current_bytes == base_a);
  size_t end = qaplet_psa_memory_snapshot().live_bytes;
  CHECK(end == warm);
  printf("charge51=%zu context=%zu configured=%zu psa_init=%zu psa_warm=%zu psa_pair=%zu psa_end=%zu\n",
         charge, sizeof(first), delta, base_psa, warm, shared_pair, end);
}

static void *stop(void *arg) {
  usleep(120000);
  CHECK(!qaplet_request_stop(arg, NULL));
  return NULL;
}

int main(int argc, char **argv) {
  int memory = argc == 3 && !strcmp(argv[1], "--memory");
  CHECK(memory || argc == 5 || argc == 6);
  int archive = argc == 6;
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
  if (memory) {
    audit(r, roots, n + 1);
    destroy(r);
    return 0;
  }
  CHECK(archive == !strcmp(argv[4], "archive"));
  char *end;
  long port = strtol(argv[1], &end, 10);
  CHECK(!*end && port > 0 && port <= 65535);
  const char *mode = argv[4];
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
  qaplet_snapshot before = snapshot(r);
  size_t psa_before = qaplet_psa_memory_snapshot().live_bytes;
  pthread_t thread;
  int cancel = !strcmp(mode, "cancel");
  if (cancel) CHECK(!pthread_create(&thread, NULL, stop, r));
  qaplet_code code = qaplet_tls_run(r, &client, &x);
  if (cancel) CHECK(!pthread_join(thread, NULL));
  qaplet_snapshot after = snapshot(r);
  qaplet_provider_memory psa = qaplet_psa_memory_snapshot();
  size_t expected = before.native_current_bytes;
  /* A stop observed at a pump checkpoint also retires Loop storage.
   * Compare that case with a stopped runtime that never used TLS. */
  if (cancel && r->loop_closed) {
    qaplet_runtime *control = NULL;
    qaplet_progress progress = QAPLET_PROGRESS_INIT;
    CHECK(!qaplet_create_m2(&config, &limits, &control, NULL));
    CHECK(!qaplet_request_stop(control, NULL));
    CHECK(qaplet_pump(control, &progress, NULL) == QAPLET_EXECUTION_STOPPED);
    CHECK(control->loop_closed);
    expected = snapshot(control).native_current_bytes;
    destroy(control);
  }
  CHECK(after.native_current_bytes == expected);
  CHECK(psa.peak_bytes >= psa.live_bytes);
  if (!code) CHECK(psa.peak_bytes);
  printf("status=%d tls=%d verify=%u size=%zu read=%u write=%u %s %s "
         "native_before=%zu native_expected=%zu native_end=%zu native_peak=%zu psa_before=%zu psa_end=%zu psa_peak=%zu\n",
         code, x.tls_error, x.verify_flags, x.received, x.read_waits, x.write_waits,
         x.version ? x.version : "-", x.cipher ? x.cipher : "-", (size_t)before.native_current_bytes,
         expected, (size_t)after.native_current_bytes, (size_t)after.native_peak_bytes,
         psa_before, psa.live_bytes, psa.peak_bytes);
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
  destroy(r);
  return result;
}
