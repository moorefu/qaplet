/* Standalone builds. Single owner, one byte over IPv4 loopback. */
#include <arpa/inet.h>
#include <errno.h>
#include <netinet/in.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/socket.h>
#include <unistd.h>
#if defined(RAW)
#include <poll.h>
#elif defined(EVENT)
#include <event2/event.h>
static struct event_base *base;
#else
#include <uv.h>
#define UV_OK(expr) do { int rc_ = (expr); if (rc_ < 0) { \
  fprintf(stderr, "%s: %d %s\n", #expr, rc_, uv_strerror(rc_)); exit(2); } } while (0)
static uv_loop_t loop;
static int closed;
static void on_close(uv_handle_t *h) { closed++; }
#endif

#define CHECK(expr) do { if (!(expr)) { \
  fprintf(stderr, "line %d: %s errno=%d\n", __LINE__, #expr, errno); exit(1); } } while (0)

static int gated, round_no, received;
static void phase(const char *name) {
  printf("phase %d %s\n", round_no, name);
  fflush(stdout);
  if (gated) {
    char ack;
    CHECK(read(STDIN_FILENO, &ack, 1) == 1 && ack == 'x');
  }
}

#ifndef UV_TCP_TEST
static int peer;
static void consume(void) {
  char byte;
  CHECK(recv(peer, &byte, 1, 0) == 1 && byte == 'Q');
  CHECK(++received == 1);
  phase("readable");
}
#ifdef EVENT
static void ready(int fd, short flags, void *data) {
  CHECK(fd == peer && flags == EV_READ);
  consume();
}
#elif !defined(RAW)
static void ready(uv_poll_t *watch, int status, int flags) {
  UV_OK(status);
  CHECK(flags & UV_READABLE);
  consume();
  UV_OK(uv_poll_stop(watch));
  uv_close((uv_handle_t *)watch, on_close);
}
#endif

static void run(void) {
  struct sockaddr_in addr = {.sin_family = AF_INET, .sin_addr.s_addr = htonl(INADDR_LOOPBACK)};
  socklen_t len = sizeof(addr);
  int server = socket(AF_INET, SOCK_STREAM, 0);
  int client = socket(AF_INET, SOCK_STREAM, 0);
  CHECK(server >= 0 && client >= 0);
  CHECK(bind(server, (void *)&addr, len) == 0);
  CHECK(listen(server, 1) == 0);
  CHECK(getsockname(server, (void *)&addr, &len) == 0 && addr.sin_port);
  CHECK(connect(client, (void *)&addr, len) == 0);
  peer = accept(server, NULL, NULL);
  CHECK(peer >= 0);
#if defined(RAW)
  struct pollfd watch = {.fd = peer, .events = POLLIN};
  CHECK(poll(&watch, 1, 0) == 0);
  CHECK(send(client, "Q", 1, 0) == 1);
  CHECK(poll(&watch, 1, 1000) == 1 && (watch.revents & POLLIN));
  consume();
#elif defined(EVENT)
  struct event *watch = event_new(base, peer, EV_READ, ready, NULL);
  CHECK(watch && event_add(watch, NULL) == 0);
  CHECK(event_base_loop(base, EVLOOP_NONBLOCK) >= 0 && !received);
  CHECK(send(client, "Q", 1, 0) == 1);
  CHECK(event_base_loop(base, EVLOOP_ONCE) == 0);
  event_free(watch);
  event_base_free(base);
#else
  uv_poll_t watch;
  UV_OK(uv_poll_init_socket(&loop, &watch, peer));
  UV_OK(uv_poll_start(&watch, UV_READABLE, ready));
  CHECK(uv_run(&loop, UV_RUN_NOWAIT) == 1 && !received);
  CHECK(send(client, "Q", 1, 0) == 1);
  CHECK(uv_run(&loop, UV_RUN_DEFAULT) == 0 && closed == 1);
#endif
  CHECK(close(peer) == 0 && close(client) == 0 && close(server) == 0);
}
#else
static uv_tcp_t server, client, peer;
static uv_write_t request;
static char byte;
static int wrote;

static void allocated(uv_handle_t *h, size_t n, uv_buf_t *buffer) {
  *buffer = uv_buf_init(&byte, 1);
}
static void read_done(uv_stream_t *s, ssize_t n, const uv_buf_t *buffer) {
  if (!n) return;
  UV_OK(n);
  CHECK(n == 1 && byte == 'Q' && ++received == 1);
  phase("readable");
  uv_close((uv_handle_t *)s, on_close);
  uv_close((uv_handle_t *)&server, on_close);
}
static void incoming(uv_stream_t *s, int status) {
  UV_OK(status);
  UV_OK(uv_accept(s, (uv_stream_t *)&peer));
  UV_OK(uv_read_start((uv_stream_t *)&peer, allocated, read_done));
}
static void write_done(uv_write_t *req, int status) {
  UV_OK(status);
  wrote++;
  uv_close((uv_handle_t *)&client, on_close);
}
static void connected(uv_connect_t *req, int status) {
  UV_OK(status);
  uv_buf_t b = uv_buf_init("Q", 1);
  UV_OK(uv_write(&request, req->handle, &b, 1, write_done));
}
static void run(void) {
  struct sockaddr_in addr;
  int len = sizeof(addr);
  uv_connect_t connection;
  wrote = 0;
  UV_OK(uv_ip4_addr("127.0.0.1", 0, &addr));
  UV_OK(uv_tcp_init(&loop, &server));
  UV_OK(uv_tcp_init(&loop, &client));
  UV_OK(uv_tcp_init(&loop, &peer));
  UV_OK(uv_tcp_bind(&server, (void *)&addr, 0));
  UV_OK(uv_listen((uv_stream_t *)&server, 1, incoming));
  UV_OK(uv_tcp_getsockname(&server, (void *)&addr, &len));
  CHECK(addr.sin_port && addr.sin_addr.s_addr == htonl(INADDR_LOOPBACK));
  UV_OK(uv_tcp_connect(&connection, &client, (void *)&addr, connected));
  CHECK(uv_run(&loop, UV_RUN_DEFAULT) == 0);
  CHECK(wrote == 1 && closed == 3);
}
#endif

int main(int argc, char **argv) {
  gated = argc == 2 && !strcmp(argv[1], "--sample");
  phase("before");
  for (round_no = 1; round_no <= 3; round_no++) {
    received = 0;
#if defined(EVENT)
    base = event_base_new();
    CHECK(base);
    printf("libevent=%s backend=%s\n", event_get_version(), event_base_get_method(base));
    CHECK(!strcmp(event_base_get_method(base), "poll"));
#elif !defined(RAW)
    closed = 0;
    UV_OK(uv_loop_init(&loop));
    printf("libuv=%s backend=posix-poll backend_fd=%d\n", uv_version_string(), uv_backend_fd(&loop));
#endif
    phase("initialized");
    run();
    CHECK(received == 1);
#if !defined(EVENT) && !defined(RAW)
    CHECK(!uv_loop_alive(&loop));
    UV_OK(uv_loop_close(&loop));
#endif
    phase("closed");
  }
#ifdef EVENT
  libevent_global_shutdown();
#elif !defined(RAW)
  uv_library_shutdown();
#endif
  phase("shutdown");
  puts("PASS rounds=3");
  return 0;
}
