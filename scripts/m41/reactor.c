/* SPDX-License-Identifier: MIT
 * Manual, loopback only. Both ends are in this process. Timing excludes
 * connection setup and the optional wake producer, includes event dispatch.
 * No code or headers from Redis. "ae" is an indexed ready-list experiment.
 */
#define _GNU_SOURCE
#define _COSMO_SOURCE 1
#include <arpa/inet.h>
#include <stdint.h>
#include <netinet/in.h>
#include <errno.h>
#include <inttypes.h>
#include <poll.h>
#include <pthread.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/resource.h>
#include <sys/socket.h>
#include <time.h>
#include <unistd.h>
#ifdef EPOLL_LT
#ifdef __COSMOPOLITAN__
/* Lab-only Linux UAPI. Pinned libc has syscall stubs but no public epoll header. */
#include "libc/dce.h"
#define EPOLL_CTL_ADD 1
#define EPOLLIN 1
#define EPOLL_CLOEXEC 02000000
struct epoll_event {
  uint32_t events;
  union {uint32_t u32; uint64_t u64;} data;
}
#ifdef __x86_64__
__attribute__((packed))
#endif
;
#ifdef __x86_64__
_Static_assert(sizeof(struct epoll_event)==12,"x86_64");
#else
_Static_assert(sizeof(struct epoll_event)==16,"arm64");
#endif
extern long sys_epoll_create1(int);
extern long sys_epoll_ctl(int, int, int, struct epoll_event *);
extern long sys_epoll_pwait(int, struct epoll_event *, int, int, void *, size_t);
#define epoll_create1 sys_epoll_create1
#define epoll_ctl sys_epoll_ctl
#define epoll_wait(ep,ev,n,ms) sys_epoll_pwait(ep,ev,n,ms,NULL,8)
#else
#include <sys/epoll.h>
#endif
#endif

enum { MAX = 4096 };
static int peers[MAX], fired[MAX];
static struct pollfd fds[MAX];
static int n, indexed;
static uint64_t wake;
static uint64_t stamp(void) {
  struct timespec ts;
  if (clock_gettime(CLOCK_MONOTONIC, &ts)) abort();
  return (uint64_t)ts.tv_sec * 1000000000 + ts.tv_nsec;
}
#include "owner.h"
static uint64_t cpu(void) {
  struct rusage r = {0};
  getrusage(RUSAGE_SELF, &r);
  return (r.ru_utime.tv_sec + r.ru_stime.tv_sec) * 1000000ull +
         r.ru_utime.tv_usec + r.ru_stime.tv_usec;
}
static void fail(const char *what) {
  fprintf(stderr, "%s at %d: %s\n", what, n, strerror(errno));
  exit(2);
}
static void notify(int i) {
  if (send(peers[i],"q",1,0)!=1) fail("send");
}
static void *delayed(void *unused) {
  (void)unused;
  usleep(2000);
  wake=stamp();
  notify(n-1);
  return NULL;
}
static void consume(int i) {
  char byte;
  if (recv(fds[i].fd,&byte,1,0)!=1 || byte!='q') fail("recv");
}
#ifdef EPOLL_LT
static int ep;
static struct epoll_event events[MAX];
#endif
static int step(int timeout) {
#ifdef EPOLL_LT
  int k=epoll_wait(ep,events,n,timeout);
  if (k<0) fail("epoll_wait");
  for(int i=0;i<k;i++) consume(events[i].data.u32);
  return k;
#else
  int k=owner_wait(fds,n,timeout), used=0;
  if (k<0) fail("poll");
  if (!k) return 0;
  for(int i=0;i<n;i++) {
    if (!fds[i].revents) continue;
    if (!(fds[i].revents & POLLIN) || (fds[i].revents & (POLLERR|POLLHUP|POLLNVAL)))
      fail("poll state");
    if (fds[i].revents!=POLLIN && !i) {
      static int once;
      if (!once++) fprintf(stderr, "POLLIN=%d revents=%d\n", POLLIN, fds[i].revents);
    }
    if (indexed) fired[used]=i;
    else consume(i);
    used++;
  }
  if (indexed) for(int i=0;i<used;i++) consume(fired[i]);
  if (used!=k) fail("ready count");
  return k;
#endif
}
int main(int argc, char **argv) {
  if (argc!=4) return 2;
  int count=atoi(argv[1]), reps=atoi(argv[2]);
  if (count<1 || count>MAX || reps<2 || reps>1000) return 2;
  const char *backend=argv[3];
#ifdef EPOLL_LT
  if (strcmp(backend,"epoll")) return 2;
  #ifdef __COSMOPOLITAN__
  if (!IsLinux()) return 77;
  #endif
  ep=epoll_create1(EPOLL_CLOEXEC);
  if (ep<0) fail("epoll_create");
#else
  indexed=!strcmp(backend,"ae");
  if (!indexed && strcmp(backend,"poll") && strcmp(backend,"wait")) return 2;
#endif
  struct sockaddr_in addr={.sin_family=AF_INET,.sin_addr.s_addr=htonl(INADDR_LOOPBACK)};
  socklen_t len=sizeof(addr);
  int listener=socket(AF_INET,SOCK_STREAM,0);
  if (listener<0 || bind(listener,(void*)&addr,len) || listen(listener,8) ||
      getsockname(listener,(void*)&addr,&len)) fail("listen");
  uint64_t start=stamp();
  for(;n<count;n++){
    int sender=socket(AF_INET,SOCK_STREAM,0);
    if (sender<0 || connect(sender,(void*)&addr,len)) fail("connect");
    int fd=accept(listener,NULL,NULL);
    if(fd<0) fail("accept");
    peers[n]=sender;
    fds[n]=(struct pollfd){.fd=fd,.events=POLLIN};
#ifdef EPOLL_LT
    struct epoll_event e={.events=EPOLLIN,.data.u32=n};
    if(epoll_ctl(ep,EPOLL_CTL_ADD,fd,&e)) fail("epoll_ctl");
#endif
  }
  uint64_t setup=stamp()-start;
  close(listener);
  if (!strcmp(backend, "wait")) {
    /* A timed empty wait reveals CPU cost hidden by a prompt wake. */
    for (int j=-1; j<reps; ++j) {
      uint64_t c=cpu(), t=stamp();
      if (step(180)) fail("unexpected event");
      uint64_t elapsed=stamp()-t, spent=cpu()-c;
      printf("%d,%d,%" PRIu64 ",%" PRIu64 "\n",n,j,elapsed,spent);
    }
    goto cleanup;
  }
  const char *cases[]={"idle","sparse","all","wake"};
  for(int mode=0;mode<4;mode++) for(int rep=-1;rep<reps;rep++){
    int want=mode==0?0:mode==2?n:1;
    if(mode==1) notify(n-1);
    if(mode==2) for(int i=0;i<n;i++) notify(i);
    pthread_t thread;
    if(mode==3 && pthread_create(&thread,NULL,delayed,NULL)) fail("wake thread");
    uint64_t cost=cpu(), begin=stamp();
    int calls=0, got=0;
    do {
      got+=step(mode==0?0:1000);
      calls++;
    } while(got<want && stamp()-begin<2000000000ull);
    uint64_t end=stamp(), used=cpu()-cost;
    if(mode==3) pthread_join(thread,NULL);
    if(got!=want || (mode==3 && end<wake)) fail("delivery");
    struct rusage r={0};
    getrusage(RUSAGE_SELF,&r);
    printf("%s,%d,%s,%d,%d,%d,%" PRIu64 ",%" PRIu64 ",%" PRIu64 ",%" PRIu64 ",%ld\n",
      backend,n,cases[mode],rep,got,calls,setup,end-begin,mode==3?end-wake:0,used,(long)r.ru_maxrss);
  }
cleanup:
  for(int i=0;i<n;i++) {close(peers[i]);close(fds[i].fd);}
#ifdef EPOLL_LT
  close(ep);
#endif
  return 0;
}
