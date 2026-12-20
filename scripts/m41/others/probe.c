/* Single-owner loopback fixture. One UDP transaction at a time. */
#include <arpa/inet.h>
#include <dirent.h>
#include <errno.h>
#include <netinet/in.h>
#include <poll.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/socket.h>
#include <unistd.h>
#ifdef USE_EV
#include <ev.h>
#endif
#ifdef USE_CA
#include <ares.h>
#endif

#define CHECK(x) do { if (!(x)) { \
  fprintf(stderr, "failed line=%d expr=%s errno=%d\n", __LINE__, #x, errno); \
  exit(1); } } while (0)

static int external;
static int entries(const char *name) {
  DIR *dir = opendir(name);
  CHECK(dir);
  int n = 0;
  struct dirent *de;
  while ((de = readdir(dir)))
    if (de->d_name[0] != '.') n++;
  CHECK(!closedir(dir));
  return n;
}

static void sample(const char *phase) {
  if (external) {
    printf("sample %s\n", phase);
    fflush(stdout);
    char byte;
    CHECK(read(0, &byte, 1) == 1 && byte == '\n');
  } else {
    printf("sample %s threads=%d fds=%d\n", phase,
           entries("/proc/self/task"), entries("/proc/self/fd") - 1);
  }
}

static int server, packets, ticks;
static struct sockaddr_in local;
#ifdef USE_EV
static struct ev_loop *loop;
static ev_io listener;
static void tick(EV_P_ ev_timer *t, int event) {
  CHECK(event == EV_TIMER);
  ticks++;
}
#endif

#ifdef USE_CA
/* Link-only fixture override. Never load the system resolver configuration. */
ares_status_t __wrap_ares_init_by_sysconfig(ares_channel_t *channel) {
  puts("sysconfig=skipped");
  return ARES_SUCCESS;
}

static ares_channel_t *channel;
static int client = -1, watching, adds, removes, callbacks, drop;
static ares_status_t result;
#ifdef USE_EV
static ev_io resolver;
static void process(EV_P_ ev_io *w, int events) {
  CHECK(!(events & EV_ERROR));
  ares_process_fd(channel, events & EV_READ ? w->fd : ARES_SOCKET_BAD,
                   events & EV_WRITE ? w->fd : ARES_SOCKET_BAD);
}
#endif

static void state(void *arg, ares_socket_t fd, int rd, int wr) {
  CHECK(client == -1 || client == fd);
#ifdef USE_EV
  if (client != -1) ev_io_stop(loop, &resolver);
#endif
  if (!rd && !wr) {
    CHECK(client == fd);
    removes++;
    client = -1;
    return;
  }
  if (client == -1) adds++;
  client = fd;
  watching = (rd ? POLLIN : 0) | (wr ? POLLOUT : 0);
#ifdef USE_EV
  ev_io_init(&resolver, process, fd, (rd ? EV_READ : 0) | (wr ? EV_WRITE : 0));
  ev_io_start(loop, &resolver);
#endif
}

static void done(void *arg, ares_status_t status, size_t timeouts,
                 const ares_dns_record_t *record) {
  callbacks++;
  result = status;
  printf("callback=%d status=%d timeouts=%zu\n", callbacks, status, timeouts);
  if (status == ARES_SUCCESS) {
    CHECK(record);
    const ares_dns_rr_t *rr = ares_dns_record_rr_get_const(record, ARES_SECTION_ANSWER, 0);
    CHECK(rr);
    const struct in_addr *a = ares_dns_rr_get_addr(rr, ARES_RR_A_ADDR);
    CHECK(a && ntohl(a->s_addr) == 0x7f00002a);
    puts("m41.test=127.0.0.42");
  }
}
#endif

static void receive_packet(void) {
  unsigned char buf[512];
  struct sockaddr_in peer;
  socklen_t len = sizeof(peer);
  ssize_t n = recvfrom(server, buf, sizeof(buf), 0, (struct sockaddr *)&peer, &len);
  CHECK(n > 0 && peer.sin_addr.s_addr == local.sin_addr.s_addr);
  packets++;
#ifdef USE_CA
  static const unsigned char question[] = {3,'m','4','1',4,'t','e','s','t',0,0,1,0,1};
  static const unsigned char answer[] = {192,12,0,1,0,1,0,0,0,1,0,4,127,0,0,42};
  CHECK(n == 12 + sizeof(question) && !memcmp(buf+12, question, sizeof(question)));
  if (drop) return;
  buf[2] = 0x81;
  buf[3] = 0x80;
  buf[7] = 1;
  memcpy(buf+n, answer, sizeof(answer));
  n += sizeof(answer);
  CHECK(sendto(server, buf, n, 0, (struct sockaddr *)&peer, len) == n);
#else
  CHECK(n == 1 && *buf == 'x');
#endif
}

#ifdef USE_EV
static void ready(EV_P_ ev_io *w, int events) {
  CHECK(events == EV_READ);
  receive_packet();
}
#endif

/* One bounded wait. Recompute the resolver deadline after every event. */
static void step(int ms) {
#ifdef USE_EV
  ev_timer t;
  ev_timer_init(&t, tick, ms / 1000., 0);
  ev_timer_start(loop, &t);
  ev_run(loop, EVRUN_ONCE);
  ev_timer_stop(loop, &t);
#else
  struct pollfd p[] = {{server, POLLIN, 0},
#ifdef USE_CA
                       {client, watching, 0}
#endif
  };
  int n = poll(p, sizeof p / sizeof *p, ms);
  CHECK(n >= 0);
  if (!n) ticks++;
  if (p[0].revents & POLLIN) receive_packet();
#ifdef USE_CA
  if (p[1].revents) {
    CHECK(!(p[1].revents & (POLLERR|POLLNVAL|POLLHUP)));
    ares_process_fd(channel, p[1].revents & POLLIN ? client : ARES_SOCKET_BAD,
                    p[1].revents & POLLOUT ? client : ARES_SOCKET_BAD);
  }
#endif
#endif
}

#ifdef USE_CA
static void query(ares_status_t expected) {
  int before = callbacks;
  drop = expected != ARES_SUCCESS;
  CHECK(ares_query_dnsrec(channel, "m41.test", ARES_CLASS_IN, ARES_REC_TYPE_A,
                          done, NULL, NULL) == ARES_SUCCESS);
  CHECK(client != -1);
  if (expected == ARES_ECANCELLED) {
    /* Sample a live watcher only here. No timeout processing or reply
       is needed before synchronous cancellation, even on a slow pipe. */
    sample("query");
    ares_cancel(channel);
  }
  for (int i = 0; i < 32 && callbacks == before; i++) {
    struct timeval tv;
    CHECK(ares_timeout(channel, NULL, &tv));
    int ms = tv.tv_sec * 1000 + (tv.tv_usec + 999) / 1000;
    CHECK(ms >= 0 && ms <= 2000);
    int prev = ticks;
    step(ms ? ms : 1);
    if (prev != ticks && callbacks == before)
      ares_process_fd(channel, ARES_SOCKET_BAD, ARES_SOCKET_BAD);
  }
  CHECK(callbacks == before + 1 && result == expected);
}
#endif

static void cycle(void) {
  packets = ticks = 0;
  local.sin_port = 0;
#ifdef USE_CA
  adds = removes = callbacks = 0;
#endif
#ifdef USE_EV
  loop = ev_loop_new(EVFLAG_NOENV | EVBACKEND_POLL);
  CHECK(loop && ev_backend(loop) == EVBACKEND_POLL);
  printf("libev=%d.%d backend=poll mask=%u\n", ev_version_major(), ev_version_minor(),
         ev_backend(loop));
#else
  puts("backend=poll direct");
#endif
  sample("loop");
  local.sin_family = AF_INET;
  local.sin_addr.s_addr = htonl(0x7f000001);
  server = socket(AF_INET, SOCK_DGRAM, 0);
  CHECK(server >= 0 && !bind(server, (struct sockaddr *)&local, sizeof(local)));
  socklen_t len = sizeof(local);
  CHECK(!getsockname(server, (struct sockaddr *)&local, &len) && local.sin_port);
#ifdef USE_EV
  ev_io_init(&listener, ready, server, EV_READ);
  ev_io_start(loop, &listener);
#endif
  sample("server");
#ifdef USE_CA
  CHECK(ares_library_init(ARES_LIB_INIT_ALL) == ARES_SUCCESS);
  struct ares_options opts = {0};
  opts.sock_state_cb = state;
  opts.flags = ARES_FLAG_NOSEARCH;
  opts.tries = 1;
  opts.timeout = 120;
  CHECK(!ares_init_options(&channel, &opts, ARES_OPT_SOCK_STATE_CB | ARES_OPT_FLAGS |
                          ARES_OPT_TRIES | ARES_OPT_TIMEOUTMS | ARES_OPT_QUERY_CACHE));
  char target[64];
  snprintf(target, sizeof target, "127.0.0.1:%u", (unsigned)ntohs(local.sin_port));
  CHECK(!ares_set_servers_ports_csv(channel, target));
  char *actual = ares_get_servers_csv(channel);
  CHECK(actual && !strcmp(target, actual));
  printf("cares=%s threadsafe=%d server=%s\n", ares_version(NULL), ares_threadsafety(), actual);
  ares_free_string(actual);
  sample("channel");
  query(ARES_SUCCESS);
  CHECK(packets == 1);
  query(ARES_ETIMEOUT);
  CHECK(packets == 2 && ticks > 0);
  query(ARES_ECANCELLED);
  ares_destroy(channel);
  ares_library_cleanup();
  printf("adds=%d removes=%d callbacks=%d\n", adds, removes, callbacks);
  CHECK(callbacks == 3 && adds && adds == removes && client == -1);
#else
  CHECK(sendto(server, "x", 1, 0, (struct sockaddr *)&local, sizeof(local)) == 1);
  step(500);
  CHECK(packets == 1);
  step(10);
  CHECK(ticks > 0);
#endif
#ifdef USE_EV
  ev_io_stop(loop, &listener);
  ev_loop_destroy(loop);
#endif
  CHECK(!close(server));
  sample("end");
  printf("PASS packets=%d timers=%d\n", packets, ticks);
}

int main(int argc, char **argv) {
  external = argc > 1 && !strcmp(argv[1], "--external");
#ifdef __aarch64__
  puts("cpu=aarch64");
#else
  puts("cpu=x86_64");
#endif
  sample("start");
  for (int i = 0; i < 2; ++i) cycle();
  return 0;
}
