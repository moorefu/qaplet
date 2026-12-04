/* SPDX-License-Identifier: MIT */
/* Package-external Windows execFile contract, with a controlled native wait return. */
#define _COSMO_SOURCE 1
#include "qaplet.h"
#include <fcntl.h>
#include <limits.h>
#include <pthread.h>
#include <stdatomic.h>
#include <stdbool.h>
#include <stdio.h>
#include <string.h>
#include <time.h>
#include <unistd.h>
#include "libc/dce.h"
#include "libc/nt/accounting.h"
#include "libc/nt/process.h"
#include "libc/nt/runtime.h"
#include "libc/nt/synchronization.h"

#define CHECK(test) do { \
  if (!(test)) { fprintf(stderr, "Windows execFile Host line %d: %s\n", __LINE__, #test); return 1; } \
} while (0)

enum { WAIT_SIGNALED = 0, WAIT_TIMED_OUT = 258 };
enum { SYNCHRONIZE_PROCESS = 0x100000, QUERY_PROCESS = 0x1000 };
enum { WAIT_UNARMED, WAIT_HELD, WAIT_RELEASED };

static pthread_mutex_t gate = PTHREAD_MUTEX_INITIALIZER;
static pthread_cond_t released = PTHREAD_COND_INITIALIZER;
static atomic_uint child_pid;
static atomic_uint wait_stage;

uint32_t __real_WaitForSingleObject(int64_t, uint32_t);
uint32_t __wrap_WaitForSingleObject(int64_t handle, uint32_t timeout) {
  /* Keep the SDK wait executor parked after the kernel signals the owned
   * process, but before returning the unchanged result to the SDK. */
  uint32_t result = __real_WaitForSingleObject(handle, timeout);
  if (result == WAIT_SIGNALED && timeout == UINT32_MAX && IsWindows()) {
    unsigned pid = atomic_load(&child_pid);
    uint32_t error = GetLastError();
    if (pid && GetProcessId(handle) == pid) {
      pthread_mutex_lock(&gate);
      atomic_store(&wait_stage, WAIT_HELD);
      while (atomic_load(&wait_stage) == WAIT_HELD) pthread_cond_wait(&released, &gate);
      pthread_mutex_unlock(&gate);
    }
    SetLastError(error);
  }
  return result;
}

typedef struct {
  const char *route;
  int64_t child;
  unsigned callbacks;
  bool completed;
} observation;

static qaplet_code observe(qaplet_runtime *runtime, uint64_t call, size_t count,
                           const qaplet_value *values, void *userdata) {
  (void)runtime;
  (void)call;
  observation *seen = userdata;
  if (count != 1 || values[0].type != QAPLET_VALUE_DOUBLE) return QAPLET_HOST_ERROR;
  double value = values[0].number;
  if (value == -1) {
    if (!seen->child || ++seen->callbacks != 1) return QAPLET_HOST_ERROR;
    printf("%s abort calls=1 cause=ABORT_ERR stdout=R stderr=0 admission=ERR_QAPLET_LIMIT\n", seen->route);
  } else if (value == -2) {
    if (strcmp(seen->route, "continue") || seen->completed || seen->callbacks != 1 ||
        atomic_load(&wait_stage) != WAIT_RELEASED) return QAPLET_HOST_ERROR;
    seen->completed = true;
    printf("%s callback remained single; exit and close SIGKILL\n", seen->route);
  } else {
    if (seen->child || !(value > 1 && value <= INT_MAX) || value != (unsigned)value ||
        value == getpid()) return QAPLET_HOST_ERROR;
    unsigned pid = (unsigned)value;
    seen->child = OpenProcess(SYNCHRONIZE_PROCESS | QUERY_PROCESS, false, pid);
    if (!seen->child || WaitForSingleObject(seen->child, 0) != WAIT_TIMED_OUT) return QAPLET_HOST_ERROR;
    atomic_store(&child_pid, pid);
    printf("%s child live backend=win32 pid=%u SIGTERM=unsupported\n", seen->route, pid);
  }
  return QAPLET_OK;
}

static const char source[] =
    "import {execFile, spawn} from 'node:child_process';\n"
    "import {observe} from 'host:held';\n"
    "const [file, mode]=process.argv;\n"
    "const controller=new AbortController(), reason={first: true};\n"
    "let calls=0, exits=0;\n"
    "const child=execFile(file,[mode],{signal:controller.signal,encoding:'buffer'},(error,out,err)=>{\n"
    "  if(++calls!==1||error?.name!=='AbortError'||error.code!=='ABORT_ERR'||error.cause!==reason||\n"
    "     !Buffer.isBuffer(out)||out.toString()!=='R'||!Buffer.isBuffer(err)||err.length!==0||!child.killed)\n"
    "    throw Error('Abort callback, first cause or partial output');\n"
    "  let limit;try{spawn(file,[mode],{stdio:'ignore'})}catch(e){limit=e}\n"
    "  if(!(limit instanceof RangeError)||limit.code!=='ERR_QAPLET_LIMIT')throw Error('held child slot');\n"
    "  observe(-1);\n"
    "});\n"
    "child.on('error',error=>{if(error?.cause!==reason)throw error});\n"
    "child.stdout.once('data',data=>{\n"
    "  if(data.toString()!=='R')throw Error('native readiness byte');\n"
    "  let unsupported;try{child.kill('SIGTERM')}catch(e){unsupported=e}\n"
    "  if(unsupported?.code!=='ERR_QAPLET_UNSUPPORTED')throw Error('Windows SIGTERM');\n"
    "  observe(child.pid);\n"
    "  controller.abort(reason);\n"
    "  controller.abort({first:false});\n"
    "});\n"
    "await new Promise(resolve=>{\n"
    "  child.on('exit',(code,signal)=>{\n"
    "    if(++exits!==1||calls!==1||code!==null||signal!=='SIGKILL')throw Error('native SIGKILL exit');\n"
    "  });\n"
    "  child.on('close',(code,signal)=>{\n"
    "    if(exits!==1||calls!==1||code!==null||signal!=='SIGKILL')throw Error('native SIGKILL close');\n"
    "    observe(-2);resolve();\n"
    "  });\n"
    "});\n";

static double milliseconds(void) {
  struct timespec now;
  if (clock_gettime(CLOCK_MONOTONIC, &now)) return -1;
  return now.tv_sec * 1000.0 + now.tv_nsec / 1000000.0;
}

static int process_held(qaplet_runtime *runtime, const observation *seen, bool closing) {
  qaplet_process_snapshot process = QAPLET_PROCESS_SNAPSHOT_INIT;
  CHECK(atomic_load(&wait_stage) == WAIT_HELD && !seen->completed);
  CHECK(!qaplet_get_process_snapshot(runtime, &process, NULL) && process.accepted == 1 &&
        !process.completed && process.processes == 1 && process.helper_threads == 1 &&
        process.helper_stack_bytes > 0 && process.retained_results == (closing ? 0 : 1));
  return 0;
}

static int wait_while_open(qaplet_runtime *runtime, const observation *seen, qaplet_diagnostic *diagnostic) {
  const unsigned waits[] = {0, 10};
  double deadline = milliseconds() + 5000;
  for (unsigned i = 0; i < sizeof(waits) / sizeof(*waits); ++i) {
    qaplet_drive_result drive = QAPLET_DRIVE_RESULT_INIT;
    do {
      qaplet_code code = qaplet_run_once(runtime, waits[i], &drive, diagnostic);
      if (code) fprintf(stderr, "held drive=%u %s\n", code, diagnostic->message);
      CHECK(!code && (drive.reason == QAPLET_DRIVE_PROGRESS || drive.reason == QAPLET_DRIVE_WAIT_TIMEOUT));
    } while (drive.reason != QAPLET_DRIVE_WAIT_TIMEOUT && milliseconds() < deadline);
    CHECK(drive.reason == QAPLET_DRIVE_WAIT_TIMEOUT && !process_held(runtime, seen, false));
    printf("%s drive wait=%u reason=%u\n", seen->route, waits[i], drive.reason);
  }
  return 0;
}

static int verify_close(qaplet_runtime *runtime, const observation *seen) {
  const unsigned waits[] = {0, 100};
  for (unsigned i = 0; i < sizeof(waits) / sizeof(*waits); ++i) {
    qaplet_drive_result drive = QAPLET_DRIVE_RESULT_INIT;
    qaplet_m2_snapshot snapshot = QAPLET_M2_SNAPSHOT_INIT;
    double start = milliseconds();
    qaplet_code code = qaplet_quiesce(runtime, waits[i], &drive, NULL);
    double end = milliseconds();
    CHECK(start >= 0 && end >= start && !code && drive.reason == QAPLET_DRIVE_WAIT_TIMEOUT);
    qaplet_code destroy = qaplet_destroy(runtime, NULL);
    CHECK(destroy == QAPLET_BUSY && !qaplet_get_m2_snapshot(runtime, &snapshot, NULL) &&
          snapshot.lifecycle == QAPLET_CLOSED && snapshot.native_state == QAPLET_NATIVE_CLEANING &&
          snapshot.native_handles > 0 && !snapshot.engine_current_bytes &&
          !snapshot.termination_reason && !snapshot.cleanup_reason && !process_held(runtime, seen, true));
    printf("%s quiesce wait=%u elapsed_ms=%.3f reason=%u destroy=%u native=cleaning helpers=1\n",
           seen->route, waits[i], end - start, drive.reason, destroy);
  }
  return 0;
}

static int check_retirement(qaplet_runtime *runtime) {
  qaplet_drive_result drive = QAPLET_DRIVE_RESULT_INIT;
  qaplet_process_snapshot process = QAPLET_PROCESS_SNAPSHOT_INIT;
  qaplet_io_snapshot io = QAPLET_IO_SNAPSHOT_INIT;
  qaplet_m2_snapshot snapshot = QAPLET_M2_SNAPSHOT_INIT;
  CHECK(!qaplet_quiesce(runtime, 5000, &drive, NULL) && drive.reason == QAPLET_DRIVE_QUIESCENT);
  CHECK(!qaplet_get_process_snapshot(runtime, &process, NULL) && process.accepted == 1 &&
        !process.processes && !process.retained_results && !process.helper_threads && !process.helper_stack_bytes);
  CHECK(!qaplet_get_io_snapshot(runtime, &io, NULL) && !io.endpoints && !io.pending_handoffs &&
        !io.shared_operations && !io.shared_data_bytes && !io.helper_threads && !io.helper_stack_bytes);
  CHECK(!qaplet_get_m2_snapshot(runtime, &snapshot, NULL) && snapshot.native_state == QAPLET_NATIVE_QUIESCENT &&
        !snapshot.native_handles && !snapshot.native_uncertain_handles && !snapshot.engine_current_bytes &&
        !snapshot.reactor_registrations && !snapshot.termination_reason && !snapshot.cleanup_reason);
  CHECK(!qaplet_destroy(runtime, NULL));
  return 0;
}

static int route(const char *program, const char *entry, bool closing) {
  atomic_store(&child_pid, 0);
  atomic_store(&wait_stage, WAIT_UNARMED);
  observation seen = {.route = closing ? "close" : "continue"};
  qaplet_string argv[] = {{program, strlen(program)}, {"--hang", 6}};
  qaplet_m3_config config = QAPLET_M3_CONFIG_INIT;
  config.base.argv = argv;
  config.base.argc = sizeof(argv) / sizeof(*argv);
  config.native.limits.processes = 1;
  config.stdio[0] = config.stdio[1] = config.stdio[2] = QAPLET_NODE_STDIO_IGNORE;
  qaplet_runtime *runtime = NULL;
  CHECK(!qaplet_create_m3(&config, &runtime, NULL));

  qaplet_host_export event = QAPLET_HOST_EXPORT_INIT;
  event.name = "observe";
  event.name_length = 7;
  event.kind = QAPLET_HOST_FUNCTION;
  event.function = observe;
  event.userdata = &seen;
  qaplet_host_module host = QAPLET_HOST_MODULE_INIT;
  host.name = "host:held";
  host.name_length = 9;
  host.exports = &event;
  host.export_count = 1;
  CHECK(!qaplet_register_host_module(runtime, &host, NULL));

  char message[512] = {0};
  qaplet_diagnostic diagnostic = QAPLET_DIAGNOSTIC_INIT;
  diagnostic.message = message;
  diagnostic.capacity = sizeof(message);
  qaplet_progress progress = QAPLET_PROGRESS_INIT;
  qaplet_drive_result drive = QAPLET_DRIVE_RESULT_INIT;
  qaplet_code code = qaplet_run_entry(runtime, entry, strlen(entry), &progress, &diagnostic);
  double deadline = milliseconds() + 5000;
  while (!code && !seen.callbacks && milliseconds() < deadline)
    code = qaplet_run_once(runtime, 10, &drive, &diagnostic);
  if (code) fprintf(stderr, "entry/Abort code=%u %s\n", code, message);
  CHECK(!code && seen.callbacks == 1 && seen.child);
  while (atomic_load(&wait_stage) != WAIT_HELD && milliseconds() < deadline) usleep(1000);
  CHECK(!process_held(runtime, &seen, false));

  uint32_t exit_code = 0;
  CHECK(WaitForSingleObject(seen.child, 0) == WAIT_SIGNALED &&
        GetExitCodeProcess(seen.child, &exit_code) && exit_code == 1);
  printf("%s process exited code=%u wait_executor=held processes=1 retained=1 helpers=1\n", seen.route, exit_code);
  CHECK(!wait_while_open(runtime, &seen, &diagnostic));
  if (closing) {
    CHECK(!qaplet_close(runtime, NULL) && !qaplet_close(runtime, NULL));
    CHECK(!verify_close(runtime, &seen));
  }

  printf("%s wait executor released\n", seen.route);
  pthread_mutex_lock(&gate);
  atomic_store(&wait_stage, WAIT_RELEASED);
  pthread_cond_broadcast(&released);
  pthread_mutex_unlock(&gate);
  if (!closing) {
    code = qaplet_run(runtime, &drive, &diagnostic);
    if (code) fprintf(stderr, "post-wait drive=%u %s\n", code, message);
    CHECK(!code && drive.phase == QAPLET_PHASE_DONE && seen.completed);
    CHECK(!qaplet_close(runtime, NULL));
  }
  CHECK(!check_retirement(runtime) && CloseHandle(seen.child));
  CHECK(seen.callbacks == 1 && seen.completed != closing);
  printf("%s destroy=0 native=quiescent child_handles=0 processes=0 shared_io=0\n", seen.route);
  return 0;
}

int main(int argc, char **argv) {
  CHECK(IsWindows() && argc == 4 && !strcmp(argv[1], "--m3-execfile-held-win32") &&
        !strncmp(argv[2], "path=", 5) && !strncmp(argv[3], "path=", 5));
  int module = open("execfile.mjs", O_WRONLY | O_CREAT | O_EXCL | O_CLOEXEC, 0600);
  CHECK(module >= 0 && write(module, source, sizeof(source) - 1) == sizeof(source) - 1 && !close(module));
  CHECK(!route(argv[2] + 5, argv[3] + 5, false) && !route(argv[2] + 5, argv[3] + 5, true));
  CHECK(!unlink("execfile.mjs"));
  return 0;
}
