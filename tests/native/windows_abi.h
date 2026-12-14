/* SPDX-License-Identifier: MIT */
/* Supplemental modes of native-io. No product API and no external network. */
#include "libc/nt/accounting.h"
#include "libc/nt/memory.h"
#include "libc/nt/process.h"
#include "libc/nt/struct/startupinfo.h"
#include "libc/nt/synchronization.h"
#include "libc/nt/thread.h"
#include "libc/proc/ntspawn.h"
#include "libc/str/str.h"

/* As in sdk_cli_signal.c, avoid files.h pulling the duplicate Sid declaration. */
extern bool32 DuplicateHandle(int64_t, int64_t, int64_t, int64_t *, uint32_t, bool32, uint32_t);

struct address_probe {
  struct sockaddr_in address;
  unsigned char guard[16];
};

static bool loopback_address(struct address_probe *probe, socklen_t length) {
  unsigned char guard[16], zero[8] = {0};
  memset(guard, 0xa5, sizeof(guard));
  return length == sizeof(probe->address) && probe->address.sin_family == AF_INET &&
         probe->address.sin_addr.s_addr == htonl(INADDR_LOOPBACK) && probe->address.sin_port &&
         !memcmp(probe->address.sin_zero, zero, sizeof(zero)) &&
         !memcmp(probe->guard, guard, sizeof(guard));
}

static int socket_addresses(int type) {
  struct address_probe local, remote, source;
  struct sockaddr_in address;
  memset(&address, 0, sizeof(address));
  address.sin_family = AF_INET;
  address.sin_addr.s_addr = htonl(INADDR_LOOPBACK);
  memset(&local, 0xa5, sizeof(local));
  memset(&remote, 0xa5, sizeof(remote));
  memset(&source, 0xa5, sizeof(source));
  socklen_t n = sizeof(address), m = n, k = n;
  int server = socket(AF_INET, type, 0), client = socket(AF_INET, type, 0), peer = -1;
  short events;
  bool ok = server >= 0 && client >= 0 && !bind(server, (void *)&address, n) &&
            !getsockname(server, (void *)&local, &n) && loopback_address(&local, n) &&
            (type != SOCK_STREAM || !listen(server, 1)) &&
            !connect(client, (void *)&local.address, n) &&
            !getsockname(client, (void *)&source, &k) && loopback_address(&source, k);
  if (ok && type == SOCK_STREAM) {
    ok = ready(server, &events, 1000) == 1 &&
         (peer = accept4(server, (void *)&remote, &m, 0)) >= 0;
  } else if (ok) {
    char byte = 0;
    ok = send(client, "U", 1, 0) == 1 && ready(server, &events, 1000) == 1 &&
         recvfrom(server, &byte, 1, 0, (void *)&remote, &m) == 1 && byte == 'U';
  }
  ok = ok && loopback_address(&remote, m) && remote.address.sin_port == source.address.sin_port;
  if (peer >= 0 && !closed(peer)) ok = false;
  if (client >= 0 && !closed(client)) ok = false;
  if (server >= 0 && !closed(server)) ok = false;
  printf("{\"lengths\":[%u,%u,%u],\"ports\":[%u,%u,%u],\"valid\":%d}\n",
         n, k, m, ntohs(local.address.sin_port), ntohs(source.address.sin_port),
         ntohs(remote.address.sin_port), ok);
  return !ok;
}

static pthread_key_t probe_key;
static int destructors;
static void key_cleanup(void *value) {
  if (value == &probe_key) ++destructors;
}
static void *named_worker(void *unused) {
  char16_t *name = 0;
  int error = pthread_setname_np(pthread_self(), "qaplet-abi");
  bool named = !error && GetThreadDescription(GetCurrentThread(), &name) >= 0 &&
               name && !strcmp16(name, u"qaplet-abi");
  if (name && LocalFree(name)) named = false;
  bool isolated = !pthread_getspecific(probe_key) &&
                  !pthread_setspecific(probe_key, &probe_key) &&
                  pthread_getspecific(probe_key) == &probe_key;
  printf("{\"setname\":%d,\"named\":%d,\"isolated\":%d}\n", error, named, isolated);
  return named && isolated ? &probe_key : 0;
}
static int thread_keys(void) {
  pthread_t thread;
  void *value = 0;
  if (pthread_key_create(&probe_key, key_cleanup)) return 1;
  bool ok = !pthread_setspecific(probe_key, &thread) &&
            !pthread_create(&thread, 0, named_worker, 0) && !pthread_join(thread, &value) &&
            value == &probe_key && pthread_getspecific(probe_key) == &thread && destructors == 1;
  int deleted = pthread_key_delete(probe_key);
  printf("{\"destructors\":%d,\"deleted\":%d,\"valid\":%d}\n", destructors, deleted, ok);
  return !ok || deleted;
}

/* Exercise detached spawn and a second generation without a new console.
   Both children must write through their inherited ConPTY handles. */
static void trace_session(const char *mode, const char *stage, int value) {
  int error = errno;
  uint32_t winerr = GetLastError();
  FILE *log = fopen("session.log", "a");
  if (!log) return;
  fprintf(log, "%s %s=%d errno=%d winerr=%u pid=%d console=%lld stdout=%lld\n",
          mode, stage, value, error, winerr, getpid(), (long long)GetConsoleWindow(),
          (long long)GetStdHandle(-11));
  fclose(log);
}

static int session_child(char *self, char *mode, short flags) {
  pid_t pid;
  posix_spawnattr_t attr;
  char *args[] = {self, mode, 0};
  if (posix_spawnattr_init(&attr)) return 1;
  int error = posix_spawnattr_setflags(&attr, flags);
  if (!error) error = posix_spawn(&pid, self, 0, &attr, args, environ);
  trace_session(mode, "spawn", error);
  posix_spawnattr_destroy(&attr);
  if (error) return 2;
  int status;
  if (wait_bounded(pid, &status, 300) != pid) {
    kill(pid, SIGKILL);
    wait_bounded(pid, &status, 100);
    return 3;
  }
  trace_session(mode, "wait", status);
  return WIFEXITED(status) ? WEXITSTATUS(status) : 4;
}
/* An attached ConPTY process may still inherit the runner's redirected
   standard handles. Give the session leader explicit, checked console I/O. */
static int console_leader(char *self) {
  struct NtStartupInfo startup = {.cb = sizeof(startup), .dwFlags = 0x100};
  struct NtProcessInformation child = {0};
  char *args[] = {self, "--win-leader", 0};
  char16_t command[32768];
  uint32_t mode, status = 99;
  if (!GetConsoleWindow() || mkntcmdline(command, args, 32768) >= 32768) return 1;
  for (int i = 0; i < 3; ++i) {
    int64_t fd = CreateFile(i ? u"CONOUT$" : u"CONIN$", kNtGenericRead | kNtGenericWrite,
                            kNtFileShareRead | kNtFileShareWrite, 0, kNtOpenExisting, 0, 0);
    if (fd == -1) goto done;
    bool ok = GetConsoleMode(fd, &mode) &&
              DuplicateHandle(-1, fd, -1, &startup.stdiofds[i], 0, 1, 2);
    if (!CloseHandle(fd) || !ok) goto done;
  }
  if (!CreateProcess(0, command, 0, 0, 1, 0, 0, 0, &startup, &child)) goto done;
  if (WaitForSingleObject(child.hProcess, 10000) != 0) {
    TerminateProcess(child.hProcess, 98);
    WaitForSingleObject(child.hProcess, 1000);
  } else if (!GetExitCodeProcess(child.hProcess, &status)) status = 99;
  trace_session("--win-leader", "native_exit", status);
  if (!CloseHandle(child.hThread)) status = 99;
  if (!CloseHandle(child.hProcess)) status = 99;
done:
  for (int i = 0; i < 3; ++i)
    if (startup.stdiofds[i] && !CloseHandle(startup.stdiofds[i])) status = 99;
  return status != 0;
}

static int windows_abi(char *self, char *mode) {
  if (!strcmp(mode, "--win-rename")) {
    errno = 0;
    int rc = renameat(AT_FDCWD, "new.tmp", AT_FDCWD, "target.dat");
    int error = errno;
    printf("{\"rc\":%d,\"errno\":%d}\n", rc, rc ? error : 0);
    return 0;
  }
  if (!strcmp(mode, "--win-tcp")) return socket_addresses(SOCK_STREAM);
  if (!strcmp(mode, "--win-udp")) return socket_addresses(SOCK_DGRAM);
  if (!strcmp(mode, "--win-thread")) return thread_keys();
  if (!strcmp(mode, "--win-console")) return console_leader(self);
  if (!strcmp(mode, "--win-pipe"))
    return session_child(self, "--win-detached", POSIX_SPAWN_SETSID);
  if (!strcmp(mode, "--win-leader")) {
    if (!GetConsoleWindow() || puts("QAPLET-LEADER") < 0 || fflush(stdout)) return 6;
    return session_child(self, "--win-detached", POSIX_SPAWN_SETSID);
  }
  if (!strcmp(mode, "--win-detached") || !strcmp(mode, "--win-grandchild")) {
    bool first = !strcmp(mode, "--win-detached");
    const char *line = first ? "QAPLET-DETACHED\n" : "QAPLET-GRANDCHILD\n";
    trace_session(mode, "attached", !!GetConsoleWindow());
    if (GetConsoleWindow()) return 7;
    errno = 0;
    int sent = write(1, line, strlen(line));
    trace_session(mode, "write", sent);
    if (sent < 0) {
      /* Diagnostic only. A native retry can never turn failed write() into a pass. */
      uint32_t n = 0;
      bool ok = WriteFile(GetStdHandle(-11), line, strlen(line), &n, 0);
      trace_session(mode, "WriteFile", ok ? (int)n : -1);
    }
    int child = first ? session_child(self, "--win-grandchild", 0) : 0;
    return sent != strlen(line) ? 5 : child;
  }
  return 99;
}
