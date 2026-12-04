/* SPDX-License-Identifier: MIT */
/* A package-external Node-mode Host using the public Embed SDK. */
#include "qaplet.h"
#include <inttypes.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>

typedef struct {
  FILE *trace;
  unsigned stage;
} host_state;

static const unsigned char event_bytes[] = {0, 255, 17};

static qaplet_code host_report(qaplet_runtime *runtime, uint64_t call, size_t count,
                               const qaplet_value *values, void *opaque) {
  host_state *state = opaque;
  if (count != 1 || values[0].type != QAPLET_VALUE_BYTES ||
      values[0].length != sizeof(event_bytes) ||
      memcmp(values[0].data, event_bytes, sizeof(event_bytes)) || state->stage != 1)
    return QAPLET_HOST_ERROR;
  state->stage++;
  fputs("{\"stage\":\"event-delivered\",\"bytes\":[0,255,17]}\n", state->trace);
  char reply[] = "Host copied";
  qaplet_value result = QAPLET_VALUE_INIT;
  result.type = QAPLET_VALUE_STRING;
  result.data = reply;
  result.length = sizeof(reply) - 1;
  qaplet_code code = qaplet_host_set_result(runtime, call, &result, NULL);
  memset(reply, '?', sizeof(reply));
  return code;
}

static qaplet_code register_module(qaplet_runtime *runtime, host_state *state, const char *route) {
  char output[8];
  snprintf(output, sizeof(output), "%s", route);
  qaplet_host_export exports[] = {QAPLET_HOST_EXPORT_INIT, QAPLET_HOST_EXPORT_INIT};
  exports[0].kind = QAPLET_HOST_CONSTANT;
  exports[0].name = "output";
  exports[0].name_length = sizeof("output") - 1;
  exports[0].value.type = QAPLET_VALUE_STRING;
  exports[0].value.data = output;
  exports[0].value.length = strlen(output);
  exports[1].kind = QAPLET_HOST_FUNCTION;
  exports[1].name = "report";
  exports[1].name_length = sizeof("report") - 1;
  exports[1].function = host_report;
  exports[1].userdata = state;
  qaplet_host_module module = QAPLET_HOST_MODULE_INIT;
  module.name = "host:node-example";
  module.name_length = sizeof("host:node-example") - 1;
  module.exports = exports;
  module.export_count = sizeof(exports) / sizeof(exports[0]);
  qaplet_code code = qaplet_register_host_module(runtime, &module, NULL);
  memset(output, '?', sizeof(output));
  return code;
}

static int save_capabilities(qaplet_runtime *runtime, const char *path) {
  qaplet_result result = QAPLET_RESULT_INIT;
  qaplet_code code = runtime ? qaplet_get_instance_capabilities(runtime, &result, NULL)
                             : qaplet_get_capabilities(&result, NULL);
  if (code != QAPLET_BUFFER_TOO_SMALL || result.type != QAPLET_VALUE_STRING || !result.length)
    return 0;
  size_t size = result.length;
  char *bytes = malloc(size);
  if (!bytes) return 0;
  result.buffer = bytes;
  result.capacity = size;
  code = runtime ? qaplet_get_instance_capabilities(runtime, &result, NULL)
                 : qaplet_get_capabilities(&result, NULL);
  int saved = 0;
  if (code == QAPLET_OK && result.length == size) {
    FILE *file = fopen(path, "wb");
    if (file) {
      saved = fwrite(bytes, 1, size, file) == size;
      if (fclose(file)) saved = 0;
    }
  }
  free(bytes);
  return saved;
}

static _Noreturn void pending_cleanup(FILE *trace) {
  fputs("{\"stage\":\"cleanup-pending\"}\n", trace);
  fflush(trace);
  /* This standalone process cannot continue while it still owns the Runtime. */
  _Exit(EXIT_FAILURE);
}

/* The owner keeps the handle and its callback userdata valid through both barriers. */
static int retire(qaplet_runtime *runtime, FILE *trace) {
  qaplet_drive_result drive = QAPLET_DRIVE_RESULT_INIT;
  qaplet_resource_snapshot resources = QAPLET_RESOURCE_SNAPSHOT_INIT;
  qaplet_node_resource_snapshot node = QAPLET_NODE_RESOURCE_SNAPSHOT_INIT;
  qaplet_code close_code = qaplet_close(runtime, NULL);
  fprintf(trace, "{\"stage\":\"close\",\"code\":%u}\n", (unsigned)close_code);
  if (close_code) {
    qaplet_snapshot snapshot = QAPLET_SNAPSHOT_INIT;
    if (qaplet_get_snapshot(runtime, &snapshot, NULL) || snapshot.lifecycle != QAPLET_CLOSED)
      pending_cleanup(trace);
  }
  qaplet_code quiesce_code = qaplet_quiesce(runtime, 5000, &drive, NULL);
  fprintf(trace, "{\"stage\":\"quiesce\",\"code\":%u,\"reason\":%u}\n",
          (unsigned)quiesce_code, (unsigned)drive.reason);
  qaplet_code retry_code = QAPLET_OK;
  if (drive.reason == QAPLET_DRIVE_WAIT_TIMEOUT) {
    retry_code = qaplet_quiesce(runtime, 5000, &drive, NULL);
    fprintf(trace, "{\"stage\":\"quiesce-retry\",\"code\":%u,\"reason\":%u}\n",
            (unsigned)retry_code, (unsigned)drive.reason);
  }
  if (drive.reason != QAPLET_DRIVE_QUIESCENT) pending_cleanup(trace);
  int queried = !qaplet_get_resource_snapshot(runtime, &resources, NULL) &&
      !qaplet_get_node_resource_snapshot(runtime, &node, NULL);
  if (queried) {
    fprintf(trace, "{\"stage\":\"retired\",\"operations\":%" PRIu64
            ",\"operation_data_bytes\":%" PRIu64 ",\"io_endpoints\":%" PRIu64
            ",\"helpers\":%" PRIu64 ",\"stream_objects\":%" PRIu64
            ",\"stream_bytes\":%" PRIu64 "}\n", resources.operations, resources.operation_data_bytes,
            resources.io_endpoints, resources.helper_threads, node.stream_objects_current,
            node.stream_queued_current_bytes);
  }
  int saved = save_capabilities(runtime, "instance-closed.json");
  qaplet_code code = qaplet_destroy(runtime, NULL);
  fprintf(trace, "{\"stage\":\"destroy\",\"code\":%u}\n", (unsigned)code);
  if (code) pending_cleanup(trace);
  return !close_code && !quiesce_code && !retry_code && queried && saved && !resources.operations && !resources.operation_data_bytes &&
      !resources.io_endpoints && !resources.helper_threads && !node.stream_objects_current &&
      !node.stream_queued_current_bytes;
}

static int application(qaplet_runtime *runtime, host_state *state, const char *entry,
                       const char *route, int stop) {
  qaplet_m3_snapshot snapshot = QAPLET_M3_SNAPSHOT_INIT;
  if (qaplet_get_m3_snapshot(runtime, &snapshot, NULL) || !save_capabilities(runtime, "instance-open.json") ||
      !save_capabilities(NULL, "static.json") || register_module(runtime, state, route)) return 0;
  fprintf(state->trace, "{\"stage\":\"open\",\"routes\":[%u,%u,%u],\"operations\":%" PRIu64
          ",\"event_slots\":%" PRIu64 ",\"path_bytes\":%" PRIu64 "}\n", snapshot.stdio[0], snapshot.stdio[1],
          snapshot.stdio[2], snapshot.native_limits.operations, snapshot.base_limits.event_queue_slots,
          snapshot.limits.path_bytes);

  qaplet_progress progress = QAPLET_PROGRESS_INIT;
  qaplet_code code = qaplet_run_entry(runtime, entry, strlen(entry), &progress, NULL);
  fprintf(state->trace, "{\"stage\":\"entry\",\"code\":%u,\"phase\":%u}\n",
          (unsigned)code, (unsigned)progress.phase);
  if (code || progress.phase != QAPLET_PHASE_PENDING) return 0;

  unsigned char payload[sizeof(event_bytes)];
  memcpy(payload, event_bytes, sizeof(payload));
  if (qaplet_post_event(runtime, 7, UINT64_MAX, payload, sizeof(payload), NULL)) return 0;
  memset(payload, '?', sizeof(payload));
  state->stage = 1;
  qaplet_diagnostic diagnostic = QAPLET_DIAGNOSTIC_INIT;
  code = qaplet_post_event(runtime, 8, 0, NULL, 0, &diagnostic);
  fprintf(state->trace, "{\"stage\":\"event-accepted\",\"next_code\":%u,\"diagnostic_code\":%u}\n",
          (unsigned)code, (unsigned)diagnostic.code);
  if (code != QAPLET_QUEUE_FULL || diagnostic.code != QAPLET_QUEUE_FULL) return 0;

  qaplet_drive_result drive = QAPLET_DRIVE_RESULT_INIT;
  if (stop && qaplet_request_stop(runtime, NULL)) return 0;
  code = qaplet_run(runtime, &drive, NULL);
  if (qaplet_get_m3_snapshot(runtime, &snapshot, NULL)) return 0;
  fprintf(state->trace, "{\"stage\":\"application\",\"drive_code\":%u,\"reason\":%u,\"exit_code\":%d,"
          "\"root_settled\":%u,\"lifecycle\":%u,\"first_cause\":%u,\"cleanup_reason\":%u}\n", (unsigned)code,
          (unsigned)snapshot.application_reason, snapshot.exit_code, snapshot.root_settled,
          (unsigned)snapshot.lifecycle, (unsigned)snapshot.termination_reason, (unsigned)snapshot.cleanup_reason);
  if (snapshot.application != QAPLET_APP_FINISHED || snapshot.cleanup_reason) return 0;
  if (stop) return state->stage == 1 && code == QAPLET_EXECUTION_STOPPED &&
      snapshot.lifecycle == QAPLET_STOPPED && snapshot.application_reason == QAPLET_APP_REASON_STOP && !snapshot.root_settled &&
      snapshot.termination_reason == QAPLET_EXECUTION_STOPPED;

  qaplet_result result = QAPLET_RESULT_INIT;
  qaplet_code result_code = qaplet_get_result(runtime, &result, NULL);
  fprintf(state->trace, "{\"stage\":\"execution-result\",\"code\":%u,\"type\":%u}\n",
          (unsigned)result_code, (unsigned)result.type);
  return state->stage == 2 && !code && !result_code && result.type == QAPLET_VALUE_UNDEFINED &&
      snapshot.lifecycle == QAPLET_OPEN && snapshot.application_reason == QAPLET_APP_REASON_NATURAL && snapshot.exit_code == 17 &&
      snapshot.root_settled && !snapshot.termination_reason;
}

static int rejected(qaplet_m3_config *config, const char *mode, FILE *trace) {
  qaplet_m3_config bad = *config;
  int unsafe = !strcmp(mode, "unsafe");
  if (!strcmp(mode, "abi")) bad.abi_version++;
  else if (!unsafe) bad.stdio[2] = QAPLET_NODE_STDIO_UNSET;
  qaplet_m2_diagnostic diagnostic = QAPLET_M2_DIAGNOSTIC_INIT;
  qaplet_runtime *runtime = NULL;
  qaplet_code code = qaplet_create_m3_with_diagnostic(&bad, &runtime, &diagnostic, NULL);
  fprintf(trace, "{\"stage\":\"refused\",\"code\":%u,\"primary\":%u,\"domain\":%u,\"native_error\":%d,"
          "\"rollback\":%u,\"native_state\":%u,\"cleanup_reason\":%u,\"runtime_returned\":%d}\n",
          (unsigned)code, (unsigned)diagnostic.primary_reason, diagnostic.primary_error_domain,
          diagnostic.primary_error, (unsigned)diagnostic.creation_rollback, (unsigned)diagnostic.native_state,
          (unsigned)diagnostic.cleanup_reason, runtime != NULL);
  if (runtime) {
    retire(runtime, trace);
    return 0;
  }
  if (unsafe) return code == QAPLET_UNSUPPORTED && diagnostic.primary_reason == code &&
      (diagnostic.primary_error_domain == QAPLET_ERROR_DOMAIN_NONE) == (diagnostic.primary_error == 0) &&
      !diagnostic.cleanup_reason && diagnostic.creation_rollback == QAPLET_ROLLBACK_COMPLETE &&
      diagnostic.native_state == QAPLET_NATIVE_QUIESCENT;
  return code == (!strcmp(mode, "abi") ? QAPLET_ABI_MISMATCH : QAPLET_INVALID_ARGUMENT);
}

static int original_input_survives(void) {
  char sample[4];
  /* Native file duplicates may share the offset. Reposition after quiescence. */
  return lseek(STDIN_FILENO, 0, SEEK_SET) == 0 && read(STDIN_FILENO, sample, sizeof(sample)) == sizeof(sample);
}

static int original_outputs_survive(void) {
  const char marker[] = "Host after destroy\n";
  return lseek(STDOUT_FILENO, 0, SEEK_END) >= 0 && write(STDOUT_FILENO, marker, sizeof(marker)-1) == sizeof(marker)-1 &&
      lseek(STDERR_FILENO, 0, SEEK_END) >= 0 && write(STDERR_FILENO, marker, sizeof(marker)-1) == sizeof(marker)-1;
}

int main(int argc, char **argv) {
  if (argc != 3) {
    fputs("usage: application-node.com ENTRY stdout|stderr|stop|abi|unset|unsafe\n", stderr);
    return 2;
  }
  const char *mode = argv[2];
  int error_output = !strcmp(mode, "stderr");
  int stop = !strcmp(mode, "stop");
  int unsafe = !strcmp(mode, "unsafe");
  int negative = unsafe || !strcmp(mode, "abi") || !strcmp(mode, "unset");
  if (!error_output && !stop && !negative && strcmp(mode, "stdout")) return 2;
  FILE *trace = fopen("host.jsonl", "wb");
  if (!trace) return 2;
  host_state state = {.trace = trace};
  qaplet_m3_config config = QAPLET_M3_CONFIG_INIT;
  config.stdio[0] = error_output ? QAPLET_NODE_STDIO_IGNORE : QAPLET_NODE_STDIO_ATTACH;
  config.stdio[1] = error_output ? QAPLET_NODE_STDIO_IGNORE : QAPLET_NODE_STDIO_ATTACH;
  config.stdio[2] = error_output ? QAPLET_NODE_STDIO_ATTACH : QAPLET_NODE_STDIO_IGNORE;
  config.base.limits.event_queue_slots = 1;
  config.native.limits.operations = 2;
  int success = !negative || rejected(&config, mode, trace);
  if (success && unsafe) {
    success = original_input_survives();
    if (success) fputs("{\"stage\":\"rollback-input-survived\"}\n", trace);
  }
  if (success) {
    if (unsafe) config.stdio[1] = QAPLET_NODE_STDIO_IGNORE;
    qaplet_runtime *runtime = NULL;
    qaplet_code code = qaplet_create_m3(&config, &runtime, NULL);
    fprintf(trace, "{\"stage\":\"create\",\"code\":%u}\n", (unsigned)code);
    success = code == QAPLET_OK && (negative || application(runtime, &state, argv[1], error_output ? "stderr" : "stdout", stop));
    if (runtime && !retire(runtime, trace)) success = 0;
    if (success) success = original_input_survives() && (unsafe || original_outputs_survive());
    if (success) fputs("{\"stage\":\"host-survived\"}\n", trace);
  }
  if (fclose(trace)) success = 0;
  return success ? 0 : 1;
}
