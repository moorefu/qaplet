/* SPDX-License-Identifier: MIT */
#define _COSMO_SOURCE 1
#include "qaplet.h"
#include "libc/dce.h"
#include "libc/nt/events.h"
#include "libc/nt/ipc.h"
#include "libc/nt/nt/file.h"
#include "libc/nt/runtime.h"
#include "libc/nt/struct/filemodeinformation.h"
#include "libc/nt/struct/overlapped.h"
#include <errno.h>
#include <fcntl.h>
#include <stdbool.h>
#include <stdio.h>
#include <string.h>
#include <unistd.h>

extern int64_t CreateFile(const char16_t *, uint32_t, uint32_t, void *, uint32_t, uint32_t, int64_t);
extern bool32 GetOverlappedResult(int64_t, struct NtOverlapped *, uint32_t *, bool32);

#define CHECK(condition) do { if (!(condition)) { fprintf(stderr, "stdio line %d: %s\n", __LINE__, #condition); return 1; } } while (0)

enum route { IGNORE, ATTACH, INPUT, EXIT };
typedef struct { enum route route; unsigned samples; } observation;

static qaplet_code sample(qaplet_runtime *runtime, uint64_t call,
                          size_t count, const qaplet_value *values, void *opaque) {
  (void)call;
  observation *seen = opaque;
  if (count != 1 || values[0].type != QAPLET_VALUE_DOUBLE) return QAPLET_HOST_ERROR;
  double stage = values[0].number;
  if (stage == 2 && seen->route == ATTACH) {
    if (qaplet_post_event(runtime, 1, 0, NULL, 0, NULL) ||
        qaplet_post_event(runtime, 2, 0, NULL, 0, NULL) != QAPLET_QUEUE_FULL) return QAPLET_HOST_ERROR;
    return QAPLET_OK;
  }
  if (stage != seen->samples || stage > 1) return QAPLET_HOST_ERROR;
  qaplet_node_resource_snapshot streams = QAPLET_NODE_RESOURCE_SNAPSHOT_INIT;
  qaplet_resource_snapshot native = QAPLET_RESOURCE_SNAPSHOT_INIT;
  if (qaplet_get_node_resource_snapshot(runtime, &streams, NULL) ||
      qaplet_get_resource_snapshot(runtime, &native, NULL)) return QAPLET_HOST_ERROR;
  if (stage == 0) {
    if (seen->route == IGNORE && (streams.stream_objects_current != 3 || native.operations)) return QAPLET_HOST_ERROR;
    if (seen->route == ATTACH && (streams.stream_objects_current != 1 || streams.stream_queued_current_bytes != 8 ||
        native.operations != 2 || native.operation_data_bytes != 8)) return QAPLET_HOST_ERROR;
    if (seen->route == EXIT && (native.operations != 1 || !native.operation_data_bytes)) return QAPLET_HOST_ERROR;
  }
  seen->samples++;
  return QAPLET_OK;
}

static qaplet_m3_config configuration(void) {
  qaplet_m3_config config = QAPLET_M3_CONFIG_INIT;
  for (int stream = 0; stream < 3; ++stream) config.stdio[stream] = QAPLET_NODE_STDIO_IGNORE;
  return config;
}

static int run(const char *fixture, enum route route) {
  qaplet_m3_config config = configuration();
  if (route == ATTACH || route == EXIT) config.stdio[1] = QAPLET_NODE_STDIO_ATTACH;
  if (route == INPUT) config.stdio[0] = QAPLET_NODE_STDIO_ATTACH;
  config.native.limits.operations = route == INPUT ? 1 : 2;
  config.native.limits.io_block_bytes = 3;
  config.base.limits.event_queue_slots = 1;
  qaplet_node_resource_limits limits = QAPLET_NODE_RESOURCE_LIMITS_INIT;
  limits.stream_objects = route == IGNORE ? 3 : 1;
  qaplet_runtime *runtime = NULL;
  CHECK(qaplet_create_m3_with_resources(&config, &limits, &runtime, NULL, NULL) == QAPLET_OK);

  observation seen = {.route = route};
  qaplet_host_export item = QAPLET_HOST_EXPORT_INIT;
  item.name = "sample";
  item.name_length = sizeof("sample") - 1;
  item.kind = QAPLET_HOST_FUNCTION;
  item.function = sample;
  item.userdata = &seen;
  qaplet_host_module module = QAPLET_HOST_MODULE_INIT;
  module.name = "host:stdio";
  module.name_length = sizeof("host:stdio") - 1;
  module.exports = &item;
  module.export_count = 1;
  CHECK(qaplet_register_host_module(runtime, &module, NULL) == QAPLET_OK);

  char text[256];
  qaplet_diagnostic diagnostic = QAPLET_DIAGNOSTIC_INIT;
  diagnostic.message = text;
  diagnostic.capacity = sizeof(text);
  qaplet_progress progress = QAPLET_PROGRESS_INIT;
  qaplet_drive_result drive = QAPLET_DRIVE_RESULT_INIT;
  qaplet_code code = qaplet_run_entry(runtime, fixture, strlen(fixture), &progress, &diagnostic);
  if (!code && route != EXIT) code = qaplet_run(runtime, &drive, &diagnostic);
  if (code) fprintf(stderr, "fixture code %u: %s\n", (unsigned)code, text);
  CHECK(!code && seen.samples == 2);
  qaplet_m3_snapshot app = QAPLET_M3_SNAPSHOT_INIT;
  CHECK(qaplet_get_m3_snapshot(runtime, &app, NULL) == QAPLET_OK && app.application == QAPLET_APP_FINISHED &&
        app.application_reason == (route == EXIT ? QAPLET_APP_REASON_EXIT : QAPLET_APP_REASON_NATURAL) &&
        app.exit_code == (route == EXIT ? 17 : 0) && !app.termination_reason && !app.cleanup_reason);
  qaplet_io_snapshot io = QAPLET_IO_SNAPSHOT_INIT;
  CHECK(qaplet_get_io_snapshot(runtime, &io, NULL) == QAPLET_OK);
  if (route == EXIT) CHECK(io.accepted == 2 && io.cancelled == 2 && !io.completed && !io.transferred_bytes);
  if (route == ATTACH) CHECK(io.accepted == 2 && io.completed == 2 && !io.cancelled && io.transferred_bytes == 8);
  if (route == INPUT) CHECK(io.accepted > 1 && io.completed == io.accepted && !io.cancelled && io.transferred_bytes == 10);
  CHECK(qaplet_close(runtime, NULL) == QAPLET_OK);
  CHECK(qaplet_close(runtime, NULL) == QAPLET_OK);
  CHECK(qaplet_quiesce(runtime, 5000, &drive, NULL) == QAPLET_OK && drive.reason == QAPLET_DRIVE_QUIESCENT);
  qaplet_resource_snapshot native = QAPLET_RESOURCE_SNAPSHOT_INIT;
  qaplet_node_resource_snapshot streams = QAPLET_NODE_RESOURCE_SNAPSHOT_INIT;
  CHECK(qaplet_get_resource_snapshot(runtime, &native, NULL) == QAPLET_OK &&
        !native.operations && !native.operation_data_bytes && !native.helper_threads);
  CHECK(qaplet_get_node_resource_snapshot(runtime, &streams, NULL) == QAPLET_OK &&
        !streams.stream_objects_current && !streams.stream_queued_current_bytes);
  CHECK(seen.samples == 2 && qaplet_destroy(runtime, NULL) == QAPLET_OK);
  return 0;
}

static int rejected_stdout(uint32_t domain, int error) {
  qaplet_m3_config config = configuration();
  config.stdio[1] = QAPLET_NODE_STDIO_ATTACH;
  qaplet_runtime *runtime = NULL;
  qaplet_m2_diagnostic detail = QAPLET_M2_DIAGNOSTIC_INIT;
  CHECK(qaplet_create_m3_with_diagnostic(&config, &runtime, &detail, NULL) == QAPLET_UNSUPPORTED && !runtime);
  CHECK(detail.primary_reason == QAPLET_UNSUPPORTED && detail.primary_error_domain == domain &&
        detail.primary_error == error && !detail.cleanup_reason &&
        detail.creation_rollback == QAPLET_ROLLBACK_COMPLETE && detail.native_state == QAPLET_NATIVE_QUIESCENT);
  return 0;
}

static const char pipe_bytes[] = "A\0\xc3\xa9\xff\nB\nH";

static int borrowed_posix_pipe(const char *fixture) {
  int pair[2], saved = dup(STDOUT_FILENO);
  CHECK(saved >= 0 && !pipe(pair));
  int flags = fcntl(pair[1], F_GETFL);
  CHECK(flags >= 0 && !fcntl(pair[1], F_SETFL, flags | O_NONBLOCK));
  CHECK(dup2(pair[0], STDOUT_FILENO) == STDOUT_FILENO);
  CHECK(!rejected_stdout(QAPLET_ERROR_DOMAIN_ERRNO, EBADF));
  CHECK(dup2(pair[1], STDOUT_FILENO) == STDOUT_FILENO);
  CHECK(!run(fixture, ATTACH));
  CHECK(fcntl(STDOUT_FILENO, F_GETFL) == (flags | O_NONBLOCK));
  CHECK(write(STDOUT_FILENO, "H", 1) == 1);
  CHECK(dup2(saved, STDOUT_FILENO) == STDOUT_FILENO && !close(saved) && !close(pair[1]));
  char bytes[sizeof(pipe_bytes)];
  size_t total = 0;
  ssize_t actual;
  while ((actual = read(pair[0], bytes + total, sizeof(bytes) - total)) > 0) {
    total += actual;
    CHECK(total < sizeof(bytes));
  }
  CHECK(actual == 0 && total == sizeof(pipe_bytes) - 1 && !memcmp(bytes, pipe_bytes, total));
  CHECK(!close(pair[0]));
  return 0;
}

static int borrowed_windows_pipe(const char *fixture) {
  char name[128];
  char16_t native_name[128];
  snprintf(name, sizeof(name), "\\\\.\\pipe\\qaplet-node-stdio-%d", getpid());
  for (size_t i = 0; i <= strlen(name); ++i) native_name[i] = (unsigned char)name[i];
  const uint32_t overlapped_duplex = 3 | 0x40000000u;
  int64_t writer = CreateNamedPipe(native_name, overlapped_duplex, 8, 1, 4096, 4096, 0, NULL);
  CHECK(writer != -1);
  int64_t reader = CreateFile(native_name, 0x80000000u, 0, NULL, 3, 0, 0);
  CHECK(reader != -1);
  struct NtOverlapped connected = {0};
  CHECK(ConnectNamedPipe(writer, &connected) || GetLastError() == 535);
  int64_t saved = GetStdHandle(-11);
  CHECK(SetStdHandle(-11, 0));
  CHECK(!rejected_stdout(QAPLET_ERROR_DOMAIN_WIN32, 6)); /* ERROR_INVALID_HANDLE */
  CHECK(SetStdHandle(-11, reader));
  CHECK(!rejected_stdout(QAPLET_ERROR_DOMAIN_WIN32, 5)); /* ERROR_ACCESS_DENIED */
  struct NtIoStatusBlock status = {0};
  struct NtFileModeInformation before = {0}, after = {0};
  CHECK((int32_t)NtQueryInformationFile(writer, &status, &before, sizeof(before), kNtFileModeInformation) >= 0);
  CHECK(SetStdHandle(-11, writer) && !run(fixture, ATTACH));
  CHECK(GetStdHandle(-11) == writer);
  CHECK((int32_t)NtQueryInformationFile(writer, &status, &after, sizeof(after), kNtFileModeInformation) >= 0);
  CHECK(before.Mode == after.Mode);
  uint32_t actual;
  struct NtOverlapped own_write = {.hEvent = CreateEvent(NULL, true, false, NULL)};
  CHECK(own_write.hEvent);
  bool32 wrote = WriteFile(writer, "H", 1, &actual, &own_write);
  if (!wrote && GetLastError() == 997) wrote = GetOverlappedResult(writer, &own_write, &actual, true);
  CHECK(wrote && actual == 1);
  char bytes[sizeof(pipe_bytes)];
  uint32_t available = 0;
  CHECK(PeekNamedPipe(reader, NULL, 0, NULL, &available, NULL) && available == sizeof(pipe_bytes) - 1);
  size_t total = 0;
  while (total < available) {
    CHECK(ReadFile(reader, bytes + total, available - total, &actual, NULL) && actual);
    total += actual;
  }
  CHECK(total == sizeof(pipe_bytes) - 1 && !memcmp(bytes, pipe_bytes, total));
  CHECK(SetStdHandle(-11, saved) && CloseHandle(own_write.hEvent) && CloseHandle(writer) && CloseHandle(reader));
  return 0;
}

int main(int argc, char **argv) {
  if (argc == 3 && !strcmp(argv[1], "--borrowed-pipe")) {
    CHECK(!(IsWindows() ? borrowed_windows_pipe(argv[2]) : borrowed_posix_pipe(argv[2])));
    puts("borrowed stdout pipe bytes, Host reuse and flags verified; wrong-direction refused");
    return 0;
  }
  CHECK(argc == 5);
  int flags = fcntl(STDOUT_FILENO, F_GETFL);
  CHECK(flags >= 0);
  qaplet_m3_config config = configuration();
  config.stdio[2] = QAPLET_NODE_STDIO_UNSET;
  qaplet_runtime *runtime = NULL;
  CHECK(qaplet_create_m3(&config, &runtime, NULL) == QAPLET_INVALID_ARGUMENT && !runtime);
  config = configuration();
  config.stdio[0] = config.stdio[1] = QAPLET_NODE_STDIO_ATTACH;
  config.native.limits.reactor_registrations = 2;
  qaplet_m2_diagnostic detail = QAPLET_M2_DIAGNOSTIC_INIT;
  CHECK(qaplet_create_m3_with_diagnostic(&config, &runtime, &detail, NULL) == QAPLET_RESOURCE_LIMIT && !runtime &&
        detail.creation_rollback == QAPLET_ROLLBACK_COMPLETE && detail.native_state == QAPLET_NATIVE_QUIESCENT);
  CHECK(!run(argv[1], IGNORE));
  CHECK(!run(argv[2], ATTACH));
  CHECK(!run(argv[3], EXIT));
  CHECK(!run(argv[4], INPUT));
  CHECK(fcntl(STDOUT_FILENO, F_GETFL) == flags);
  /* The Host C library can track its own cursor. Check the actual file extent
   * and position the Host cursor before using the surviving descriptor. */
  CHECK(lseek(STDOUT_FILENO, 0, SEEK_END) == 8);
  CHECK(write(STDOUT_FILENO, "borrowed handle intact\n", 23) == 23);
  return 0;
}
