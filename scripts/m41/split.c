/* SPDX-License-Identifier: MIT
 * Out-of-process sender. Only loopback endpoints, no runtime dependencies.
 * Each round trips a request through the last socket in the poll set. */
#define _COSMO_SOURCE 1
#include <arpa/inet.h>
#include <inttypes.h>
#include <netinet/in.h>
#include <poll.h>
#include <stdio.h>
#include <stdlib.h>
#include <sys/socket.h>
#include <time.h>
#include <unistd.h>

static uint64_t stamp(void) {
  struct timespec t;
  if (clock_gettime(CLOCK_MONOTONIC, &t)) abort();
  return (uint64_t)t.tv_sec * 1000000000 + t.tv_nsec;
}

#include "owner.h"

int main(int argc, char **argv) {
  struct pollfd watch[4096];
  if (argc != 4) return 2;
  int n=atoi(argv[1]), port=atoi(argv[2]), repeats=atoi(argv[3]);
  if (n<1 || n>4096 || port<1 || port>65535 || repeats<1 || repeats>1000) return 2;
  struct sockaddr_in addr = {.sin_family=AF_INET, .sin_port=htons(port),
                             .sin_addr.s_addr=htonl(INADDR_LOOPBACK)};
  for (int i=0; i<n; i++) {
    int fd=socket(AF_INET,SOCK_STREAM,0);
    if (fd<0 || connect(fd,(void*)&addr,sizeof(addr))) {
      perror("external peer");
      fprintf(stderr,"admitted=%d\n",i);
      return 3;
    }
    watch[i]=(struct pollfd){.fd=fd,.events=POLLIN};
  }
  int last=watch[n-1].fd;
  for (int j=-1; j<repeats; j++) {
    char buf;
    uint64_t t=stamp();
    if (send(last,"q",1,0)!=1 || owner_wait(watch,n,2000)!=1 ||
        !(watch[n-1].revents&POLLIN) || recv(last,&buf,1,0)!=1 || buf!='q')
      return 4;
    printf("%d,%d,%" PRIu64 "\n",n,j,stamp()-t);
  }
  for (int i=0; i<n; i++) close(watch[i].fd);
  return 0;
}
