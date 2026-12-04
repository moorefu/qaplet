/* SPDX-License-Identifier: MIT */
/* An outside-SDK application running on the actual terminal inherited by its host. */
#define _COSMO_SOURCE 1
#include "qaplet.h"
#include "libc/dce.h"
#include "libc/nt/console.h"
#include "libc/nt/runtime.h"
#include <fcntl.h>
#include <stdio.h>
#include <string.h>
#include <termios.h>
#include <unistd.h>

#define CHECK(condition) do { if (!(condition)) { fprintf(stderr, "tty SDK line %d: %s\n", __LINE__, #condition); return 1; } } while (0)
extern int64_t CreateFile(const char16_t *, uint32_t, uint32_t, void *, uint32_t, uint32_t, int64_t);

typedef struct {
  struct termios posix;
  int flags[3];
  uint32_t console[3];
  uint32_t input_cp, output_cp;
} terminal_mode;

typedef struct {
  terminal_mode before, raw;
  int calls, inject, direction_closed;
} terminal_trace;

static int read_mode(terminal_mode *mode) {
  if (IsWindows()) {
    for (int i = 0; i < 3; ++i)
      if (!GetConsoleMode(GetStdHandle(-10-i), &mode->console[i])) return 0;
    mode->input_cp = GetConsoleCP();
    mode->output_cp = GetConsoleOutputCP();
    if (!mode->input_cp || !mode->output_cp) return 0;
  } else {
    if (tcgetattr(0, &mode->posix)) return 0;
    for (int i = 0; i < 3; ++i)
      if ((mode->flags[i] = fcntl(i, F_GETFL)) < 0) return 0;
  }
  return 1;
}

static int same_mode(const terminal_mode *before, const terminal_mode *after) {
  if (IsWindows()) return !memcmp(before->console, after->console, sizeof(before->console)) &&
    before->input_cp == after->input_cp && before->output_cp == after->output_cp;
  const struct termios *a = &before->posix, *b = &after->posix;
  return a->c_iflag == b->c_iflag && a->c_oflag == b->c_oflag && a->c_cflag == b->c_cflag &&
         a->c_lflag == b->c_lflag && !memcmp(a->c_cc, b->c_cc, sizeof(a->c_cc)) &&
         cfgetispeed(a) == cfgetispeed(b) && cfgetospeed(a) == cfgetospeed(b) &&
         !memcmp(before->flags, after->flags, sizeof(before->flags));
}

static void write_mode(FILE *file, const terminal_mode *mode) {
  if (IsWindows()) {
    fprintf(file, "{\"console\":[%u,%u,%u],\"codepages\":[%u,%u]}",
            mode->console[0], mode->console[1], mode->console[2], mode->input_cp, mode->output_cp);
  } else {
    const struct termios *t = &mode->posix;
    fprintf(file, "{\"flags\":[%d,%d,%d],\"termios\":[%u,%u,%u,%u,%u,%u",
            mode->flags[0], mode->flags[1], mode->flags[2], t->c_iflag, t->c_oflag, t->c_cflag,
            t->c_lflag, cfgetispeed(t), cfgetospeed(t));
    for (unsigned i = 0; i < sizeof(t->c_cc); ++i) fprintf(file, ",%u", t->c_cc[i]);
    fputs("]}", file);
  }
}

static int record_modes(const char *route, const terminal_trace *trace, const terminal_mode *after) {
  FILE *file = fopen("tty-sdk-modes.ndjson", "ab");
  if (!file) return 0;
  fprintf(file, "{\"route\":\"%s\",\"before\":", route);
  write_mode(file, &trace->before);
  fputs(",\"raw\":", file);
  write_mode(file, &trace->raw);
  fputs(",\"after\":", file);
  write_mode(file, after);
  fputs("}\n", file);
  return !fclose(file);
}

static qaplet_code check_raw(qaplet_runtime *runtime, uint64_t call, size_t count,
                            const qaplet_value *values, void *opaque) {
  (void)runtime; (void)call; (void)count; (void)values;
  terminal_trace *trace = opaque;
  if (trace->calls++ || !read_mode(&trace->raw)) return QAPLET_HOST_ERROR;
  if (IsWindows()) {
    if ((trace->raw.console[0] & 7u) || !(trace->raw.console[0] & 8u))
      return QAPLET_HOST_ERROR;
    if (trace->inject) {
      /* Send real Unicode KEY_EVENT records to the Console input buffer.
       * Keep both surrogate units separate across the native read boundary. */
      static const char16_t raw_units[] = {0x4e2d, 'e', 0x0301, 0xd83d, 0xde42, 0, 3};
      static const char16_t paste_units[] = u"\x1b[200~\u4e2de\u0301\U0001f642\x1b[201~\r";
      const char16_t *units = trace->inject == 1 ? raw_units : paste_units;
      const size_t length = trace->inject == 1 ? sizeof(raw_units) / sizeof(*units) :
        sizeof(paste_units) / sizeof(*units) - 1;
      for (size_t i = 0; i < length; ++i) {
        struct NtInputRecord record = {0};
        record.EventType = 1;
        record.Event.KeyEvent.bKeyDown = 1;
        record.Event.KeyEvent.wRepeatCount = units[i] ? 1 : 2;
        record.Event.KeyEvent.uChar.UnicodeChar = units[i];
        if (!units[i]) record.Event.KeyEvent.wVirtualKeyCode = 0x26; /* VK_UP */
        uint32_t written = 0;
        if (!WriteConsoleInput(GetStdHandle(-10), &record, 1, &written) || written != 1)
          return QAPLET_HOST_ERROR;
      }
    }
  } else if (trace->raw.posix.c_lflag & (ECHO | ICANON | ISIG)) return QAPLET_HOST_ERROR;
  return QAPLET_OK;
}

static qaplet_code check_direction(qaplet_runtime *runtime, uint64_t call, size_t count,
                                  const qaplet_value *values, void *opaque) {
  (void)call; (void)count; (void)values;
  terminal_trace *trace = opaque;
  terminal_mode current = {0};
  qaplet_m2_snapshot resources = QAPLET_M2_SNAPSHOT_INIT;
  if (trace->direction_closed++ || !read_mode(&current) ||
      qaplet_get_m2_snapshot(runtime, &resources, NULL) || !resources.native_handles)
    return QAPLET_HOST_ERROR;
  /* Joined output still uses the shared file state until application cleanup. */
  memcpy(current.flags, trace->before.flags, sizeof(current.flags));
  return same_mode(&trace->before, &current) ? QAPLET_OK : QAPLET_HOST_ERROR;
}

static int run_case(const char *fixture, const char *route, qaplet_code expected,
                    qaplet_application_reason reason, int readline) {
  terminal_trace trace = {.inject = !strcmp(route, "console-records") ? 1 :
    !strcmp(route, "readline-records") ? 2 : 0};
  terminal_mode after = {0};
  CHECK(read_mode(&trace.before));
  qaplet_m3_config config = QAPLET_M3_CONFIG_INIT;
  for (int i = 0; i < 3; ++i) config.stdio[i] = QAPLET_NODE_STDIO_ATTACH;
  if (expected == QAPLET_DISPATCH_LIMIT) config.base.limits.execution_dispatches = 32;
  config.native.limits.io_block_bytes = 1;
  qaplet_node_resource_limits limits = QAPLET_NODE_RESOURCE_LIMITS_INIT;
  if (!strcmp(route, "limits")) {
    limits.stream_objects = 1;
    limits.stream_side_bytes = 2;
  }
  qaplet_runtime *runtime = NULL;
  CHECK(qaplet_create_m3_with_resources(&config, &limits, &runtime, NULL, NULL) == QAPLET_OK);
  qaplet_runtime *conflict = NULL;
  CHECK(qaplet_create_m3(&config, &conflict, NULL) == QAPLET_BUSY && !conflict);

  qaplet_host_export exports[] = {QAPLET_HOST_EXPORT_INIT, QAPLET_HOST_EXPORT_INIT, QAPLET_HOST_EXPORT_INIT};
  exports[0].name = "checkRaw";
  exports[0].name_length = 8;
  exports[0].kind = QAPLET_HOST_FUNCTION;
  exports[0].function = check_raw;
  exports[0].userdata = &trace;
  exports[1].name = "route";
  exports[1].name_length = 5;
  exports[1].value.type = QAPLET_VALUE_STRING;
  exports[1].value.data = route;
  exports[1].value.length = strlen(route);
  exports[2].name = "checkDirection";
  exports[2].name_length = 14;
  exports[2].kind = QAPLET_HOST_FUNCTION;
  exports[2].function = check_direction;
  exports[2].userdata = &trace;
  qaplet_host_module module = QAPLET_HOST_MODULE_INIT;
  module.name = "host:tty";
  module.name_length = 8;
  module.exports = exports;
  module.export_count = 3;
  CHECK(qaplet_register_host_module(runtime, &module, NULL) == QAPLET_OK);

  char detail[256] = {0};
  qaplet_diagnostic diagnostic = QAPLET_DIAGNOSTIC_INIT;
  diagnostic.message = detail;
  diagnostic.capacity = sizeof(detail);
  qaplet_drive_result drive = QAPLET_DRIVE_RESULT_INIT;
  qaplet_progress progress = QAPLET_PROGRESS_INIT;
  qaplet_code code = qaplet_run_entry(runtime, fixture, strlen(fixture), &progress, &diagnostic);
  if (!code && (reason == QAPLET_APP_REASON_STOP || reason == QAPLET_APP_REASON_CLOSED)) {
    CHECK(qaplet_run_once(runtime, 0, &drive, NULL) == QAPLET_OK);
    qaplet_io_snapshot pending = QAPLET_IO_SNAPSHOT_INIT;
    CHECK(qaplet_get_io_snapshot(runtime, &pending, NULL) == QAPLET_OK &&
          pending.accepted && pending.operations && !pending.completed);
    if (reason == QAPLET_APP_REASON_STOP) CHECK(qaplet_request_stop(runtime, NULL) == QAPLET_OK);
  }
  if (!code && reason != QAPLET_APP_REASON_EXIT && reason != QAPLET_APP_REASON_CLOSED)
    code = qaplet_run(runtime, &drive, &diagnostic);
  if (code != expected) fprintf(stderr, "tty SDK route %s returned %u: %s\n", route, code, detail);
  CHECK(code == expected && trace.calls == 1 && trace.direction_closed == !strcmp(route, "stream-close"));
  if (reason != QAPLET_APP_REASON_CLOSED) {
    qaplet_m3_snapshot app = QAPLET_M3_SNAPSHOT_INIT;
    CHECK(qaplet_get_m3_snapshot(runtime, &app, NULL) == QAPLET_OK && app.application_reason == reason &&
          (reason != QAPLET_APP_REASON_EXIT || app.exit_code == 17) && !app.cleanup_reason);
  }
  /* A terminal Interface starts a real read. The aborting routes can return
   * while its Windows helper is still retiring the cancelled read. */
  if (!strcmp(route, "natural") || (!readline && (!strcmp(route, "exception") ||
      !strcmp(route, "exit") || !strcmp(route, "failed") || !strcmp(route, "limits"))))
    CHECK(read_mode(&after) && same_mode(&trace.before, &after));
  CHECK(qaplet_close(runtime, NULL) == QAPLET_OK && qaplet_close(runtime, NULL) == QAPLET_OK);
  CHECK(qaplet_quiesce(runtime, 5000, &drive, NULL) == QAPLET_OK && drive.reason == QAPLET_DRIVE_QUIESCENT);
  CHECK(read_mode(&after) && same_mode(&trace.before, &after));
  CHECK(record_modes(route, &trace, &after));
  qaplet_resource_snapshot resources = QAPLET_RESOURCE_SNAPSHOT_INIT;
  CHECK(qaplet_get_resource_snapshot(runtime, &resources, NULL) == QAPLET_OK &&
        !resources.operations && !resources.operation_data_bytes && !resources.helper_threads);
  qaplet_m2_snapshot native = QAPLET_M2_SNAPSHOT_INIT;
  CHECK(qaplet_get_m2_snapshot(runtime, &native, NULL) == QAPLET_OK &&
        !native.native_handles && !native.reactor_registrations && !native.native_uncertain_handles);
  qaplet_node_resource_snapshot node = QAPLET_NODE_RESOURCE_SNAPSHOT_INIT;
  CHECK(qaplet_get_node_resource_snapshot(runtime, &node, NULL) == QAPLET_OK &&
        !node.listeners_current && !node.backing_current_bytes && !node.stream_objects_current);
  qaplet_m3_snapshot final = QAPLET_M3_SNAPSHOT_INIT;
  CHECK(qaplet_get_m3_snapshot(runtime, &final, NULL) == QAPLET_OK &&
        final.application_reason == reason && !final.cleanup_reason);
  CHECK(qaplet_destroy(runtime, NULL) == QAPLET_OK);
  if (IsWindows()) {
    const char16_t marker[] = u"tty:sdk:restored\r\n";
    uint32_t len = sizeof(marker) / sizeof(*marker) - 1, written = 0;
    CHECK(WriteConsole(GetStdHandle(-11), marker, len, &written, NULL) && len == written);
  } else {
    CHECK(printf("tty:sdk:restored %s code=%u reason=%u\n", route, code, reason) > 0 && !fflush(stdout));
  }
  return 0;
}

static int run(const char *fixture, const char *route, qaplet_code expected,
               qaplet_application_reason reason) {
  return run_case(fixture, route, expected, reason, 0);
}

static int refused_registration(void) {
  terminal_mode before = {0}, after = {0};
  CHECK(read_mode(&before));
  qaplet_m3_config config = QAPLET_M3_CONFIG_INIT;
  for (int i = 0; i < 3; ++i) config.stdio[i] = QAPLET_NODE_STDIO_ATTACH;
  config.native.limits.reactor_registrations = 2;
  qaplet_runtime *runtime = NULL;
  CHECK(qaplet_create_m3(&config, &runtime, NULL) == QAPLET_RESOURCE_LIMIT);
  if (runtime) {
    qaplet_drive_result drive = QAPLET_DRIVE_RESULT_INIT;
    CHECK(qaplet_quiesce(runtime, 5000, &drive, NULL) == QAPLET_OK &&
          drive.reason == QAPLET_DRIVE_QUIESCENT && qaplet_destroy(runtime, NULL) == QAPLET_OK);
  }
  CHECK(read_mode(&after) && same_mode(&before, &after));
  return 0;
}

static int measure_handle_quota(qaplet_runtime *runtime, unsigned streams, qaplet_m2_snapshot *live) {
  for (unsigned i = 0; i < streams; ++i) {
    qaplet_io_endpoint endpoint = QAPLET_IO_ENDPOINT_INIT;
    qaplet_stdio_info info = QAPLET_STDIO_INFO_INIT;
    CHECK(qaplet_stdio_get(runtime, i, &endpoint, &info, NULL) == QAPLET_OK && endpoint.generation &&
          info.attached && info.kind == (IsWindows() ? QAPLET_STDIO_CONSOLE : QAPLET_STDIO_TTY));
  }
  CHECK(qaplet_get_m2_snapshot(runtime, live, NULL) == QAPLET_OK);
  qaplet_drive_result drive = QAPLET_DRIVE_RESULT_INIT;
  qaplet_m2_snapshot closed = QAPLET_M2_SNAPSHOT_INIT;
  qaplet_resource_snapshot resources = QAPLET_RESOURCE_SNAPSHOT_INIT;
  CHECK(qaplet_close(runtime, NULL) == QAPLET_OK &&
        qaplet_quiesce(runtime, 5000, &drive, NULL) == QAPLET_OK && drive.reason == QAPLET_DRIVE_QUIESCENT &&
        qaplet_get_m2_snapshot(runtime, &closed, NULL) == QAPLET_OK &&
        !closed.native_handles && !closed.reactor_registrations && !closed.native_uncertain_handles &&
        qaplet_get_resource_snapshot(runtime, &resources, NULL) == QAPLET_OK &&
        !resources.io_endpoints && !resources.operations && !resources.helper_threads &&
        qaplet_destroy(runtime, NULL) == QAPLET_OK);
  return 0;
}

static int verify_native_handle_refusal(void) {
  terminal_mode before = {0}, after_refusal = {0}, after_retry = {0};
  CHECK(read_mode(&before));
  if (IsWindows()) CHECK(before.input_cp == 437 && before.output_cp == 1252);
  qaplet_m3_config config = QAPLET_M3_CONFIG_INIT;
  config.stdio[0] = config.stdio[1] = QAPLET_NODE_STDIO_ATTACH;
  config.stdio[2] = QAPLET_NODE_STDIO_IGNORE;
  config.native.limits.reactor_registrations = 16;
  qaplet_runtime *runtime = NULL;
  qaplet_m2_snapshot two = QAPLET_M2_SNAPSHOT_INIT, three = QAPLET_M2_SNAPSHOT_INIT;
  CHECK(qaplet_create_m3(&config, &runtime, NULL) == QAPLET_OK && !measure_handle_quota(runtime, 2, &two));
  CHECK(read_mode(&after_refusal) && same_mode(&before, &after_refusal));

  config.stdio[2] = QAPLET_NODE_STDIO_ATTACH;
  config.native.limits.native_handles = two.native_handles;
  qaplet_m2_diagnostic detail = QAPLET_M2_DIAGNOSTIC_INIT;
  CHECK(qaplet_create_m3_with_diagnostic(&config, &runtime, &detail, NULL) == QAPLET_RESOURCE_LIMIT &&
        !runtime && detail.primary_reason == QAPLET_RESOURCE_LIMIT &&
        detail.creation_rollback == QAPLET_ROLLBACK_COMPLETE && detail.native_state == QAPLET_NATIVE_QUIESCENT &&
        !detail.cleanup_reason && !detail.native_uncertain_handles);
  CHECK(read_mode(&after_refusal) && same_mode(&before, &after_refusal));

  ++config.native.limits.native_handles;
  CHECK(qaplet_create_m3(&config, &runtime, NULL) == QAPLET_OK && !measure_handle_quota(runtime, 3, &three));
  CHECK(three.native_handles == two.native_handles + 1 && three.reactor_registrations == two.reactor_registrations + 1 &&
        three.reactor_registrations < config.native.limits.reactor_registrations);
  CHECK(read_mode(&after_retry) && same_mode(&before, &after_retry));

  FILE *file = fopen("tty-sdk-native-handle-limit.json", "wb");
  CHECK(file);
  fprintf(file, "{\"native_handle_limit\":%llu,\"retry_handles\":%llu,\"registration_limit\":%llu,"
                "\"retry_registrations\":%llu,\"refusal\":%u,\"rollback\":%u,\"before\":",
          (unsigned long long)two.native_handles, (unsigned long long)three.native_handles,
          (unsigned long long)config.native.limits.reactor_registrations,
          (unsigned long long)three.reactor_registrations, detail.primary_reason, detail.creation_rollback);
  write_mode(file, &before);
  fputs(",\"after_refusal\":", file);
  write_mode(file, &after_refusal);
  fputs(",\"after_retry\":", file);
  write_mode(file, &after_retry);
  fputs("}\n", file);
  CHECK(!fclose(file));
  return 0;
}

static int refused_native_handle(void) {
  if (!IsWindows()) return verify_native_handle_refusal();
  terminal_mode inherited = {0}, restored = {0};
  CHECK(read_mode(&inherited));
  int input_set = SetConsoleCP(437);
  int output_set = SetConsoleOutputCP(1252);
  int result = 1;
  if (input_set && output_set) result = verify_native_handle_refusal();
  else fprintf(stderr, "tty SDK failed to prepare the quota probe code pages\n");

  int input_restored = SetConsoleCP(inherited.input_cp);
  int output_restored = SetConsoleOutputCP(inherited.output_cp);
  int readback = read_mode(&restored);
  CHECK(input_restored && output_restored && readback && same_mode(&inherited, &restored));
  return result;
}

int main(int argc, char **argv) {
  int readline = argc == 3 && !strcmp(argv[2], "--readline");
  int transport = argc == 3 && IsWindows() &&
                  (!strcmp(argv[2], "console-transport") || !strcmp(argv[2], "console-raw"));
  if (argc != 2 && !transport && !readline) return 2;
  int64_t original[3] = {0}, input = 0, output = 0;
  if (IsWindows()) {
    for (int i = 0; i < 3; ++i) original[i] = GetStdHandle(-10-i);
    input = CreateFile(u"CONIN$", 0xc0000000u, 3, NULL, 3, 0, 0);
    output = CreateFile(u"CONOUT$", 0xc0000000u, 3, NULL, 3, 0, 0);
    CHECK(input != -1 && output != -1 && SetStdHandle(-10, input) &&
          SetStdHandle(-11, output) && SetStdHandle(-12, output));
  }
  int result;
  if (transport) {
    result = run(argv[1], argv[2], QAPLET_OK, QAPLET_APP_REASON_NATURAL);
  } else if (readline) {
    result = run_case(argv[1], "natural", QAPLET_OK, QAPLET_APP_REASON_NATURAL, 1) ||
      run_case(argv[1], "raw-rollback", QAPLET_OK, QAPLET_APP_REASON_NATURAL, 1) ||
      run_case(argv[1], "exception", QAPLET_JS_EXCEPTION, QAPLET_APP_REASON_EXCEPTION, 1) ||
      run_case(argv[1], "exit", QAPLET_OK, QAPLET_APP_REASON_EXIT, 1) ||
      run_case(argv[1], "stop", QAPLET_EXECUTION_STOPPED, QAPLET_APP_REASON_STOP, 1) ||
      run_case(argv[1], "failed", QAPLET_DISPATCH_LIMIT, QAPLET_APP_REASON_CORE_FAILURE, 1) ||
      run_case(argv[1], "close", QAPLET_OK, QAPLET_APP_REASON_CLOSED, 1);
    if (!result && IsWindows())
      result = run_case(argv[1], "readline-records", QAPLET_OK, QAPLET_APP_REASON_NATURAL, 1);
  } else {
    result = refused_registration() || refused_native_handle() ||
      run(argv[1], "natural", QAPLET_OK, QAPLET_APP_REASON_NATURAL) ||
      run(argv[1], "exception", QAPLET_JS_EXCEPTION, QAPLET_APP_REASON_EXCEPTION) ||
      run(argv[1], "exit", QAPLET_OK, QAPLET_APP_REASON_EXIT) ||
      run(argv[1], "stop", QAPLET_EXECUTION_STOPPED, QAPLET_APP_REASON_STOP) ||
      run(argv[1], "failed", QAPLET_DISPATCH_LIMIT, QAPLET_APP_REASON_CORE_FAILURE) ||
      run(argv[1], "close", QAPLET_OK, QAPLET_APP_REASON_CLOSED) ||
      run(argv[1], "stream-close", QAPLET_OK, QAPLET_APP_REASON_NATURAL) ||
      run(argv[1], "limits", QAPLET_OK, QAPLET_APP_REASON_NATURAL);
    if (!result && IsWindows())
      result = run(argv[1], "console-records", QAPLET_OK, QAPLET_APP_REASON_NATURAL) ||
               run(argv[1], "console-resize", QAPLET_OK, QAPLET_APP_REASON_NATURAL);
  }
  if (IsWindows()) {
    for (int i = 0; i < 3; ++i) CHECK(SetStdHandle(-10-i, original[i]));
    CHECK(CloseHandle(input) && CloseHandle(output));
  }
  return result;
}
