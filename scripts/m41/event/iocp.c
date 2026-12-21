/* Windows-only feasibility control. No libuv or libevent API is involved. */
#include <arpa/inet.h>
#include <netinet/in.h>
#include <stdio.h>
#include <stdlib.h>
#include <sys/socket.h>
#include <unistd.h>
#include "libc/dce.h"
#include "libc/nt/iocp.h"
#include "libc/nt/runtime.h"
#include "libc/nt/winsock.h"
#include "libc/nt/struct/iovec.h"

#define REQUIRE(expr) do { if (!(expr)) { \
  fprintf(stderr, "%s failed, last_error=%u\n", #expr, GetLastError()); \
  _Exit(1); } } while (0)

int main(void) {
#if !defined(__x86_64__)
  return 77;
#else
  /* This snapshot declares __sys_closesocket_nt but exports only the import. */
  extern int (__attribute__((ms_abi)) *__imp_closesocket)(uint64_t);
  if (!IsWindows()) return 77;
  struct sockaddr_in addr = {.sin_family = AF_INET, .sin_addr.s_addr = htonl(INADDR_LOOPBACK)};
  socklen_t len = sizeof(addr);
  int server = socket(AF_INET, SOCK_STREAM, 0);
  REQUIRE(server >= 0 && bind(server, (void *)&addr, len) == 0);
  REQUIRE(listen(server, 1) == 0);
  REQUIRE(getsockname(server, (void *)&addr, &len) == 0 && addr.sin_port);
  uint64_t client = WSASocket(AF_INET, SOCK_STREAM, IPPROTO_TCP, NULL, 0,
                              kNtWsaFlagOverlapped | kNtWsaFlagNoHandleInherit);
  REQUIRE(client != UINT64_MAX);
  REQUIRE(WSAConnect(client, (void *)&addr, len, NULL, NULL, NULL, NULL) == 0);
  int peer = accept(server, NULL, NULL);
  REQUIRE(peer >= 0);
  int64_t port = CreateIoCompletionPort(client, 0, 42, 1);
  REQUIRE(port != 0);
  char byte = 0;
  struct NtIovec buf = {1, &byte};
  struct NtOverlapped op = {0}, *done = NULL;
  uint32_t flags = 0, count = 0;
  uint64_t key = 0;
  REQUIRE(WSARecv(client, &buf, 1, NULL, &flags, &op, NULL) == -1);
  REQUIRE(WSAGetLastError() == 997); /* WSA_IO_PENDING */
  REQUIRE(send(peer, "Q", 1, 0) == 1);
  REQUIRE(GetQueuedCompletionStatus(port, &count, &key, &done, 2000));
  REQUIRE(done == &op && count == 1 && key == 42 && byte == 'Q');
  REQUIRE(__imp_closesocket(client) == 0);
  REQUIRE(CloseHandle(port));
  REQUIRE(close(peer) == 0 && close(server) == 0);
  puts("PASS native WSASocket WSARecv=pending IOCP key=42 count=1");
  return 0;
#endif
}
