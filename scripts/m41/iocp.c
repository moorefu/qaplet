/* SPDX-License-Identifier: MIT
 * Windows completion notification using a real accepted loopback socket.
 * Never attach an IOCP to a descriptor owned by the Qaplet event loop.
 */
#define _COSMO_SOURCE 1
#include <stdio.h>
#include <unistd.h>
#include <arpa/inet.h>
#include <stdint.h>
#include <netinet/in.h>
#include <sys/socket.h>
#include "libc/dce.h"
#ifdef __x86_64__
#include "libc/nt/runtime.h"
#include "libc/nt/winsock.h"
#include "libc/nt/iocp.h"
#include "libc/nt/struct/iovec.h"
#include "libc/nt/struct/overlapped.h"
/* 5.1.0 headers declare __sys_*_nt but the linked imports are __imp_*. */
__msabi extern typeof(__sys_bind_nt) *const __imp_bind;
__msabi extern typeof(__sys_listen_nt) *const __imp_listen;
__msabi extern typeof(__sys_getsockname_nt) *const __imp_getsockname;
__msabi extern typeof(__sys_closesocket_nt) *const __imp_closesocket;
static int probe(void) {
  struct sockaddr_in addr={.sin_family=AF_INET,.sin_addr.s_addr=htonl(INADDR_LOOPBACK)}, remote;
  uint32_t len=sizeof(addr), bytes=0, flags=0;
  int32_t remote_len=sizeof(remote);
  uint64_t id=0;
  struct NtOverlapped *answer=NULL;
  static struct NtOverlapped ov;
  static char received;
  struct NtIovec buf={1,&received};
  int client=socket(AF_INET,SOCK_STREAM,0), status=1;
  int64_t port=CreateIoCompletionPort(-1,0,0,1);
  uint64_t listener=WSASocket(AF_INET,SOCK_STREAM,0,NULL,0,1);
  int64_t peer=-1;
  if (!port || client<0 || listener==UINT64_MAX) goto out;
  if(!PostQueuedCompletionStatus(port,7,42,NULL) ||
     !GetQueuedCompletionStatus(port,&bytes,&id,&answer,1000) ||
     id!=42 || bytes!=7 || answer) goto out;
  puts("post/get OK");
  if (__imp_bind(listener,&addr,len) || __imp_listen(listener,1) ||
      __imp_getsockname(listener,&addr,&len) || connect(client,(void*)&addr,len)) goto out;
  peer=WSAAccept(listener,(void*)&remote,&remote_len,NULL,NULL);
  if (peer==-1 || CreateIoCompletionPort(peer,port,99,1)!=port) goto out;
  if (WSARecv(peer,&buf,1,NULL,&flags,&ov,NULL)!=-1 || WSAGetLastError()!=997) goto out;
  if(send(client,"x",1,0)!=1 || !GetQueuedCompletionStatus(port,&bytes,&id,&answer,1500)
     || bytes!=1 || id!=99 || answer!=&ov || received!='x') goto out;
  puts("pending WSARecv completion OK");
  status=0;
out:
  if(status) fprintf(stderr,"IOCP failed wsa=%d\n",WSAGetLastError());
  if(peer!=-1) __imp_closesocket(peer);
  if(client>=0) close(client);
  if(listener!=UINT64_MAX) __imp_closesocket(listener);
  if(port) CloseHandle(port);
  return status;
}
#endif
int main(void) {
#ifdef __x86_64__
  if(IsWindows()) return probe();
#endif
  puts("not-run: requires Windows x64");
  return 77;
}
