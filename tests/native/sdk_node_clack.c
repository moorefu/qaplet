/* SPDX-License-Identifier: MIT */
#define _COSMO_SOURCE 1
#include "qaplet.h"
#include "libc/dce.h"
#include "libc/nt/console.h"
#include "libc/nt/process.h"
#include "libc/nt/runtime.h"

#include <inttypes.h>
#include <stdio.h>
#include <string.h>
#include <termios.h>

#define CHECK(test) do { if (!(test)) { fprintf(stderr, "Clack SDK line %d: %s\n", __LINE__, #test); return 1; } } while (0)

typedef struct {
  uint64_t listeners[2], timers[2];
  unsigned observations;
} trace;

static qaplet_code observe(qaplet_runtime *r, uint64_t call, size_t argc,
                           const qaplet_value *argv, void *data) {
  (void)call;
  trace *seen = data;
  unsigned phase = seen->observations;
  if (phase >= 2 || argc != 1 || argv[0].type != QAPLET_VALUE_DOUBLE || argv[0].number != phase)
    return QAPLET_HOST_ERROR;
  qaplet_node_resource_snapshot node = QAPLET_NODE_RESOURCE_SNAPSHOT_INIT;
  qaplet_timer_snapshot timer = QAPLET_TIMER_SNAPSHOT_INIT;
  qaplet_code code = qaplet_get_node_resource_snapshot(r, &node, NULL);
  if (code == QAPLET_OK) code = qaplet_get_timer_snapshot(r, &timer, NULL);
  if (code == QAPLET_OK) {
    seen->listeners[phase] = node.listeners_current;
    seen->timers[phase] = timer.current;
    ++seen->observations;
  }
  return code;
}

static qaplet_code register_observer(qaplet_runtime *r, trace *seen) {
  qaplet_host_export item = QAPLET_HOST_EXPORT_INIT;
  item.name = "observe";
  item.name_length = sizeof("observe") - 1;
  item.kind = QAPLET_HOST_FUNCTION;
  item.function = observe;
  item.userdata = seen;
  qaplet_host_module module = QAPLET_HOST_MODULE_INIT;
  module.name = "host:clack";
  module.name_length = sizeof("host:clack") - 1;
  module.exports = &item;
  module.export_count = 1;
  return qaplet_register_host_module(r, &module, NULL);
}

static int terminal_is_raw(void) {
  if (IsWindows()) {
    uint32_t mode;
    return GetConsoleMode(GetStdHandle(-10), &mode) && !(mode & 7u);
  }
  struct termios mode;
  return tcgetattr(0, &mode) == 0 && !(mode.c_lflag & (ICANON | ISIG | ECHO));
}

static int closed(qaplet_runtime *r, qaplet_code cause) {
  qaplet_m3_snapshot app = QAPLET_M3_SNAPSHOT_INIT;
  qaplet_node_resource_snapshot node = QAPLET_NODE_RESOURCE_SNAPSHOT_INIT;
  qaplet_resource_snapshot native = QAPLET_RESOURCE_SNAPSHOT_INIT;
  qaplet_timer_snapshot timer = QAPLET_TIMER_SNAPSHOT_INIT;
  qaplet_drive_result drive = QAPLET_DRIVE_RESULT_INIT;
  CHECK(qaplet_close(r, NULL) == QAPLET_OK && qaplet_close(r, NULL) == QAPLET_OK);
  CHECK(qaplet_quiesce(r, 5000, &drive, NULL) == QAPLET_OK && drive.reason == QAPLET_DRIVE_QUIESCENT);
  CHECK(qaplet_get_m3_snapshot(r, &app, NULL) == QAPLET_OK && app.lifecycle == QAPLET_CLOSED &&
        app.termination_reason == cause && !app.cleanup_reason && app.native_state == QAPLET_NATIVE_QUIESCENT &&
        !app.native_handles);
  CHECK(qaplet_get_node_resource_snapshot(r, &node, NULL) == QAPLET_OK && !node.listeners_current &&
        !node.backing_current_bytes && !node.stream_objects_current && !node.stream_queued_current_bytes &&
        !node.stream_queued_current_items);
  CHECK(qaplet_get_timer_snapshot(r, &timer, NULL) == QAPLET_OK && !timer.current);
  CHECK(qaplet_get_resource_snapshot(r, &native, NULL) == QAPLET_OK && !native.operations &&
        !native.operation_data_bytes && !native.io_endpoints && !native.io_operations &&
        !native.io_data_bytes && !native.helper_threads && !native.helper_stack_bytes);
  CHECK(qaplet_destroy(r, NULL) == QAPLET_OK);
  return 0;
}

int main(int argc, char **argv) {
  CHECK(argc == 4);
  const char *entry = argv[1], *route = argv[2], *target = argv[3];
  int stop = !strcmp(route, "host-stop"), close = !strcmp(route, "host-close");
  int limit = !strcmp(route, "timer-limit"), signal = !strcmp(route, "host-signal");
  int exit_code = limit || !strcmp(route, "save-error");
  qaplet_m3_config config = QAPLET_M3_CONFIG_INIT;
  for (int fd = 0; fd < 3; ++fd) config.stdio[fd] = QAPLET_NODE_STDIO_ATTACH;
  const qaplet_string app_args[] = {{argv[0], strlen(argv[0])}, {entry, strlen(entry)}, {target, strlen(target)}};
  const qaplet_string environment[] = {{"TERM=xterm-256color", 19}, {"NO_COLOR=1", 10}};
  config.base.argv = app_args;
  config.base.argc = sizeof(app_args) / sizeof(*app_args);
  config.env = environment;
  config.env_count = sizeof(environment) / sizeof(*environment);
  if (limit) config.native.limits.timers = 1;

  qaplet_runtime *r = NULL;
  qaplet_diagnostic diagnostic = QAPLET_DIAGNOSTIC_INIT;
  char message[512];
  diagnostic.message = message;
  diagnostic.capacity = sizeof(message);
  qaplet_code code = qaplet_create_m3(&config, &r, &diagnostic);
  if (code != QAPLET_OK) fprintf(stderr, "%s\n", message);
  CHECK(code == QAPLET_OK);
  trace seen = {0};
  CHECK(register_observer(r, &seen) == QAPLET_OK);
  qaplet_progress progress = QAPLET_PROGRESS_INIT;
  code = qaplet_run_entry(r, entry, strlen(entry), &progress, &diagnostic);
  if (code != QAPLET_OK) fprintf(stderr, "%s\n", message);
  CHECK(code == QAPLET_OK);

  qaplet_drive_result drive = QAPLET_DRIVE_RESULT_INIT;
  qaplet_m3_snapshot app = QAPLET_M3_SNAPSHOT_INIT;
  qaplet_timer_snapshot timer = QAPLET_TIMER_SNAPSHOT_INIT;
  if (stop || close) {
    CHECK(qaplet_run_once(r, 50, &drive, NULL) == QAPLET_OK && seen.observations == 1);
    CHECK(qaplet_get_m3_snapshot(r, &app, NULL) == QAPLET_OK && app.application == QAPLET_APP_RUNNING);
    CHECK(terminal_is_raw());
    if (stop) {
      CHECK(qaplet_request_stop(r, NULL) == QAPLET_OK);
      CHECK(qaplet_run(r, &drive, NULL) == QAPLET_EXECUTION_STOPPED);
    }
  } else {
    if (signal) {
      while (timer.current < 2) {
        CHECK(qaplet_run_once(r, 25, &drive, NULL) == QAPLET_OK);
        CHECK(qaplet_get_m3_snapshot(r, &app, NULL) == QAPLET_OK && app.application == QAPLET_APP_RUNNING);
        CHECK(qaplet_get_timer_snapshot(r, &timer, NULL) == QAPLET_OK);
      }
      CHECK(qaplet_post_signal(r, QAPLET_SIGNAL_SIGTERM, NULL) == QAPLET_OK);
    }
    code = qaplet_run(r, &drive, &diagnostic);
    if (code != QAPLET_OK) fprintf(stderr, "%s\n", message);
    CHECK(code == QAPLET_OK);
    CHECK(qaplet_get_m3_snapshot(r, &app, NULL) == QAPLET_OK && app.application == QAPLET_APP_FINISHED &&
          app.application_reason == QAPLET_APP_REASON_NATURAL && app.root_settled && app.exit_code == exit_code &&
          !app.termination_reason);
    printf("Clack SDK baseline listeners=%" PRIu64 "/%" PRIu64 " timers=%" PRIu64 "/%" PRIu64 "\n",
           seen.listeners[0], seen.listeners[1], seen.timers[0], seen.timers[1]);
    /* The application compares its live stdio and process subscriptions above.
     * The aggregate also counts unreachable prompt emitters until engine retirement. */
    CHECK(seen.observations == 2 && seen.timers[0] == seen.timers[1]);
  }
  CHECK(!closed(r, stop ? QAPLET_EXECUTION_STOPPED : QAPLET_OK));
  puts("CLACK-SDK-RETIRED");
  if (IsWindows()) {
    fflush(stdout);
    ExitProcess(exit_code);
  }
  return exit_code;
}
