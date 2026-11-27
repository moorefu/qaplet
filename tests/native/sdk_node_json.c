/* SPDX-License-Identifier: MIT */
/* Public SDK only. Fault modes are separate executions of the same consumer. */
#include "qaplet.h"
#include <errno.h>
#include <fcntl.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <unistd.h>

#define CHECK(x) do { if (!(x)) { fprintf(stderr, "JSON public C line %d: %s\n", __LINE__, #x); return 1; } } while (0)

static const size_t fault_bytes = 65537;
static qaplet_runtime *armed_runtime;
static uint64_t source_at_arm, engine_at_arm, handles_at_arm;
static uint64_t native_available_at_arm, backing_at_arm, heap_available_at_arm;
static FILE *held_file, *read_fault_file;
static size_t shortened_bytes;
static qaplet_code stop_result;
static unsigned effects;
enum { NO_FAULT, ALLOCATE, STOP, CLOSE, READ_CLOSE, STREAM, SHORT } fault;
static int armed, reached_fault, shortened_file;

static int target_file(int fd) {
  struct stat status;
  return fstat(fd, &status) == 0 && status.st_size == (off_t)fault_bytes;
}

void *__real_malloc(size_t);
void *__wrap_malloc(size_t size) {
  if (armed && (fault == ALLOCATE || fault == STOP) && size == fault_bytes + 1) {
    qaplet_snapshot snapshot = QAPLET_SNAPSHOT_INIT;
    if (qaplet_get_snapshot(armed_runtime, &snapshot, NULL) == QAPLET_OK &&
        snapshot.source_cache_bytes == source_at_arm + fault_bytes) {
      armed = 0;
      reached_fault = 1;
      if (fault == ALLOCATE) {
        errno = ENOMEM;
        return NULL;
      }
      stop_result = qaplet_request_stop(armed_runtime, NULL);
    }
  }
  return __real_malloc(size);
}

int __real_fclose(FILE *);
int __wrap_fclose(FILE *file) {
  if ((armed && fault == CLOSE && target_file(fileno(file))) || file == read_fault_file) {
    armed = 0;
    reached_fault = 1;
    read_fault_file = NULL;
    held_file = file;
    errno = EINTR;
    return EOF;
  }
  return __real_fclose(file);
}

FILE *__real_fdopen(int, const char *);
FILE *__wrap_fdopen(int fd, const char *mode) {
  if (armed && fault == STREAM && target_file(fd)) {
    armed = 0;
    reached_fault = 1;
    errno = EMFILE;
    return NULL;
  }
  return __real_fdopen(fd, mode);
}

size_t __real_fread(void *, size_t, size_t, FILE *);
size_t __wrap_fread(void *bytes, size_t size, size_t count, FILE *file) {
  if (armed && (fault == READ_CLOSE || fault == SHORT) && target_file(fileno(file))) {
    armed = 0;
    reached_fault = 1;
    if (fault == READ_CLOSE) {
      read_fault_file = file;
      errno = EACCES;
      return 0;
    }
    /* The original reader is still open. The actual OS read sees EOF after
     * a controlled truncation between the size observation and the read. */
    int fd = open("fault.json", O_WRONLY | O_TRUNC);
    if (fd >= 0) {
      ssize_t actual = write(fd, "42", 2);
      shortened_file = close(fd) == 0 && actual == 2;
    }
    shortened_bytes = __real_fread(bytes, size, count, file);
    return shortened_bytes;
  }
  return __real_fread(bytes, size, count, file);
}

int __real_ferror(FILE *);
int __wrap_ferror(FILE *file) {
  return file == read_fault_file || __real_ferror(file);
}

static qaplet_code arm(qaplet_runtime *runtime, uint64_t call, size_t argc,
                       const qaplet_value *argv, void *data) {
  (void)call; (void)argc; (void)argv; (void)data;
  qaplet_snapshot snapshot = QAPLET_SNAPSHOT_INIT;
  qaplet_code result = qaplet_get_snapshot(runtime, &snapshot, NULL);
  if (result) return result;
  qaplet_node_resource_snapshot resources = QAPLET_NODE_RESOURCE_SNAPSHOT_INIT;
  result = qaplet_get_node_resource_snapshot(runtime, &resources, NULL);
  if (result) return result;
  qaplet_m2_snapshot native = QAPLET_M2_SNAPSHOT_INIT;
  result = qaplet_get_m2_snapshot(runtime, &native, NULL);
  if (result) return result;
  armed_runtime = runtime;
  source_at_arm = snapshot.source_cache_bytes;
  engine_at_arm = snapshot.engine_current_bytes;
  handles_at_arm = native.native_handles;
  native_available_at_arm = snapshot.limits.native_storage_bytes - snapshot.native_current_bytes;
  heap_available_at_arm = snapshot.limits.engine_heap_bytes - snapshot.engine_current_bytes;
  backing_at_arm = resources.backing_current_bytes;
  armed = 1;
  return QAPLET_OK;
}

static qaplet_code mark(qaplet_runtime *runtime, uint64_t call, size_t argc,
                        const qaplet_value *argv, void *data) {
  (void)runtime; (void)call; (void)argc; (void)argv; (void)data;
  ++effects;
  return QAPLET_OK;
}

static qaplet_code register_fault_host(qaplet_runtime *runtime) {
  qaplet_host_export exports[2] = {QAPLET_HOST_EXPORT_INIT, QAPLET_HOST_EXPORT_INIT};
  exports[0].name = "arm";
  exports[0].name_length = 3;
  exports[0].kind = QAPLET_HOST_FUNCTION;
  exports[0].function = arm;
  exports[1].name = "mark";
  exports[1].name_length = 4;
  exports[1].kind = QAPLET_HOST_FUNCTION;
  exports[1].function = mark;
  qaplet_host_module module = QAPLET_HOST_MODULE_INIT;
  module.name = "host:json";
  module.name_length = 9;
  module.exports = exports;
  module.export_count = 2;
  return qaplet_register_host_module(runtime, &module, NULL);
}

static qaplet_m3_config config(void) {
  qaplet_m3_config result = QAPLET_M3_CONFIG_INIT;
  result.stdio[0] = result.stdio[1] = result.stdio[2] = QAPLET_NODE_STDIO_IGNORE;
  return result;
}

static int text_file(const char *name, const char *text) {
  FILE *file = fopen(name, "wb");
  if (!file) return -1;
  size_t length = strlen(text);
  int failed = fwrite(text, 1, length, file) != length;
  return fclose(file) || failed ? -1 : 0;
}

static int json_file(const char *name, size_t length) {
  FILE *file = fopen(name, "wb");
  if (!file) return -1;
  char whitespace[4096];
  memset(whitespace, ' ', sizeof(whitespace));
  int failed = fputs("42", file) == EOF;
  for (size_t rest = length - 2; rest && !failed;) {
    size_t block = rest < sizeof(whitespace) ? rest : sizeof(whitespace);
    failed = fwrite(whitespace, 1, block, file) != block;
    rest -= block;
  }
  return fclose(file) || failed ? -1 : 0;
}

static qaplet_code run(qaplet_runtime *runtime, const char *file) {
  qaplet_progress progress = QAPLET_PROGRESS_INIT;
  qaplet_code code = qaplet_run_entry(runtime, file, strlen(file), &progress, NULL);
  for (unsigned i = 0; !code && progress.phase == QAPLET_PHASE_PENDING && i < 128; ++i)
    code = qaplet_pump(runtime, &progress, NULL);
  if (!code && progress.phase != QAPLET_PHASE_DONE) return QAPLET_BAD_STATE;
  if (code) {
    char message[512] = {0};
    qaplet_diagnostic diagnostic = QAPLET_DIAGNOSTIC_INIT;
    qaplet_result result = QAPLET_RESULT_INIT;
    diagnostic.message = message;
    diagnostic.capacity = sizeof(message);
    qaplet_get_result(runtime, &result, &diagnostic);
    if (code != QAPLET_MEMORY_LIMIT && code != QAPLET_EXECUTION_STOPPED)
      fprintf(stderr, "JSON entry %s returned %u: %.511s\n", file, code, message);
  }
  return code;
}

static int check_closed(qaplet_runtime *runtime) {
  qaplet_snapshot core = QAPLET_SNAPSHOT_INIT;
  qaplet_node_module_snapshot modules = QAPLET_NODE_MODULE_SNAPSHOT_INIT;
  CHECK(qaplet_get_snapshot(runtime, &core, NULL) == QAPLET_OK);
  CHECK(core.lifecycle == QAPLET_CLOSED && !core.source_cache_bytes && !core.module_count && !core.engine_current_bytes);
  CHECK(qaplet_get_node_module_snapshot(runtime, &modules, NULL) == QAPLET_OK);
  CHECK(!modules.package_scopes_current && !modules.resolver_entries_current && !modules.resolver_current_bytes);
  return 0;
}

static int finish(qaplet_runtime *runtime) {
  qaplet_drive_result drive = QAPLET_DRIVE_RESULT_INIT;
  CHECK(qaplet_close(runtime, NULL) == QAPLET_OK && !check_closed(runtime));
  CHECK(qaplet_quiesce(runtime, 1000, &drive, NULL) == QAPLET_OK && drive.reason == QAPLET_DRIVE_QUIESCENT);
  CHECK(qaplet_destroy(runtime, NULL) == QAPLET_OK);
  return 0;
}

static const char boundary_program[] =
  "const fs=require('node:fs');const json={with:{type:'json'}};"
  "function error(e){if(!(e instanceof RangeError)||e.code!=='ERR_QAPLET_LIMIT')throw Error('wrong limit',{cause:e})}"
  "async function check(){"
  "if(require('./allowed-cjs.json')!==42||(await import('./allowed-esm.json?one',json)).default!==42)throw Error('exact byte limit');"
  "try{require('./excess-cjs.json');throw Error('require accepted excess')}catch(e){error(e)}"
  "try{await import('./excess-esm.json?one',json);throw Error('import accepted excess')}catch(e){error(e)}"
  "fs.writeFileSync('excess-cjs.json','43');fs.writeFileSync('excess-esm.json','47');"
  "if(require('./excess-cjs.json')!==43||(await import('./excess-esm.json?one',json)).default!==47)throw Error('limit poisoned retry');}"
  "check();";

static const char count_program[] =
  "const json={with:{type:'json'}};async function check(){"
  "const query=await import('./value.json?one',json), hash=await import('./value.json#one',json);"
  "if(query.default!==42||hash.default!==42||query===hash)throw Error('suffix identity');"
  "try{await import('./value.json?two',json);throw Error('extra identity accepted')}"
  "catch(e){if(!(e instanceof RangeError)||e.code!=='ERR_QAPLET_LIMIT')throw e;}"
  "if(await import('./value.json?one',json)!==query)throw Error('existing identity lost');}check();";

static const char handles_program[] =
  "const fs=require('node:fs');const json={with:{type:'json'}};async function check(){"
  "const fd=fs.openSync('value.json','r');"
  "try{try{require('./value.json');throw Error('require accepted with no handles')}"
  "catch(e){if(!(e instanceof RangeError)||e.code!=='ERR_QAPLET_LIMIT')throw e;}"
  "try{await import('./value.json?one',json);throw Error('import accepted with no handles')}"
  "catch(e){if(!(e instanceof RangeError)||e.code!=='ERR_QAPLET_LIMIT')throw e;}}finally{fs.closeSync(fd)}"
  "if(require('./value.json')!==42||(await import('./value.json?one',json)).default!==42)throw Error('handle recovery');}check();";

static int resources(const char *mode) {
  qaplet_m3_config cfg = config();
  qaplet_runtime *runtime = NULL;
  qaplet_snapshot baseline = QAPLET_SNAPSHOT_INIT;
  qaplet_m2_snapshot native = QAPLET_M2_SNAPSHOT_INIT;
  qaplet_node_resource_limits limits = QAPLET_NODE_RESOURCE_LIMITS_INIT;
  CHECK(qaplet_create_m3(&cfg, &runtime, NULL) == QAPLET_OK);
  CHECK(qaplet_get_snapshot(runtime, &baseline, NULL) == QAPLET_OK);
  CHECK(qaplet_get_m2_snapshot(runtime, &native, NULL) == QAPLET_OK);
  CHECK(qaplet_get_node_resource_limits(runtime, &limits, NULL) == QAPLET_OK && limits.json_bytes == 1048576);
  CHECK(!finish(runtime));

  const char *program = boundary_program;
  size_t boundary = 1024;
  limits = (qaplet_node_resource_limits)QAPLET_NODE_RESOURCE_LIMITS_INIT;
  if (!strcmp(mode, "default")) boundary = 1048576;
  else if (!strcmp(mode, "json")) limits.json_bytes = boundary;
  else if (!strcmp(mode, "source")) cfg.base.limits.source_bytes = boundary;
  else if (!strcmp(mode, "cache")) cfg.base.limits.source_cache_bytes = strlen(program) + boundary;
  else if (!strcmp(mode, "count")) {
    cfg.base.limits.module_count = baseline.module_count + 3;
    program = count_program;
  } else {
    CHECK(!strcmp(mode, "handles"));
    cfg.native.limits.native_handles = native.native_handles + 1;
    program = handles_program;
  }
  if (program == boundary_program) {
    CHECK(!json_file("allowed-cjs.json", boundary) && !json_file("allowed-esm.json", boundary));
    CHECK(!json_file("excess-cjs.json", boundary + 1) && !json_file("excess-esm.json", boundary + 1));
  } else CHECK(!json_file("value.json", 2));
  CHECK(!text_file("entry.cjs", program));
  CHECK(qaplet_create_m3_with_resources(&cfg, &limits, &runtime, NULL, NULL) == QAPLET_OK);
  CHECK(qaplet_get_m2_snapshot(runtime, &native, NULL) == QAPLET_OK);
  CHECK(run(runtime, "entry.cjs") == QAPLET_OK);
  qaplet_snapshot after = QAPLET_SNAPSHOT_INIT;
  qaplet_m2_snapshot retired = QAPLET_M2_SNAPSHOT_INIT;
  CHECK(qaplet_get_snapshot(runtime, &after, NULL) == QAPLET_OK);
  CHECK(after.lifecycle == QAPLET_OPEN && after.termination_reason == QAPLET_OK);
  CHECK(after.source_cache_bytes <= strlen(program));
  if (program == count_program) CHECK(after.module_count == cfg.base.limits.module_count);
  CHECK(qaplet_get_m2_snapshot(runtime, &retired, NULL) == QAPLET_OK);
  CHECK(retired.native_handles == native.native_handles && !retired.native_uncertain_handles);
  CHECK(!finish(runtime));
  return 0;
}

static int legacy(void) {
  qaplet_config cfg = QAPLET_CONFIG_INIT;
  qaplet_runtime *runtime = NULL;
  CHECK(!json_file("legacy.json", 2) && !text_file("plain.mjs", "export default 17;"));
  const char program[] =
    "import value from './plain.mjs';if(value!==17)throw Error('legacy ESM');"
    "for(const request of [()=>import('./legacy.json'),()=>import('./legacy.json',{with:{type:'json'}}),"
    "()=>import('./plain.mjs?identity'),()=>import('./plain.mjs#identity')]){"
    "try{await request()}catch(e){continue;}throw Error('legacy loader accepted Node request');}";
  CHECK(!text_file("legacy.mjs", program));
  CHECK(qaplet_create(&cfg, &runtime, NULL) == QAPLET_OK);
  CHECK(run(runtime, "legacy.mjs") == QAPLET_OK);
  CHECK(qaplet_close(runtime, NULL) == QAPLET_OK && qaplet_destroy(runtime, NULL) == QAPLET_OK);
  return 0;
}

static int controlled(const char *mode) {
  qaplet_m3_config cfg = config();
  qaplet_runtime *runtime = NULL;
  int commonjs = !strncmp(mode, "cjs-", 4);
  int bridge = !strncmp(mode, "bridge-", 7);
  if (commonjs) mode += 4;
  if (bridge) mode += 7;
  if (!strcmp(mode, "allocation")) fault = ALLOCATE;
  else if (!strcmp(mode, "stop")) fault = STOP;
  else if (!strcmp(mode, "close")) fault = CLOSE;
  else if (!strcmp(mode, "read-close")) fault = READ_CLOSE;
  else if (!strcmp(mode, "stream")) fault = STREAM;
  else { CHECK(!strcmp(mode, "short")); fault = SHORT; }
  CHECK(!json_file("fault.json", fault_bytes));
  int wrapped = commonjs || bridge;
  const char *entry = wrapped ? "fault.cjs" : "fault.mjs";
  const char *prefix = wrapped ? "import('host:json').then(async({arm,mark})=>{" : "import{arm,mark}from'host:json';";
  const char *directory = wrapped ? "__dirname" : "import.meta.dirname";
  const char *load = commonjs ? "require('./fault.json')" : bridge ?
    "(await import('./fault.json',options)).default" : "(await import('./fault.json?one',options)).default";
  const char *name = fault == READ_CLOSE ? "EACCES" : fault == STREAM ? "EMFILE" : fault == SHORT ? "EIO" : "EINTR";
  const char *operation = fault == CLOSE ? "close" : fault == STREAM ? "fdopen" : "read";
  int linux_errno = fault == READ_CLOSE ? 13 : fault == STREAM ? 24 : fault == SHORT ? 5 : 4;
  int windows_errno = fault == READ_CLOSE ? 4092 : fault == STREAM ? 4066 : fault == SHORT ? 4070 : 4072;
  char program[4096];
  int written = snprintf(program, sizeof(program),
    "%sconst path=(await import('node:path')).join(%s,'fault.json');const options={with:{type:'json'}};"
    "const cached=()=>%s;arm();let failed=false;"
    "try{%s;}catch(e){failed=true;"
    "if(e.name!=='Error'||e.code!=='%s'||e.errno!==-(process.platform==='win32'?%d:%d)||"
    "e.syscall!=='%s'||e.path!==path||'dest'in e)throw Error('JSON I/O provenance '+"
    "JSON.stringify({name:e.name,code:e.code,errno:e.errno,syscall:e.syscall,path:e.path,expected:path}));}"
    "finally{globalThis.jsonContinuation=new Uint8Array(3*1024*1024)}"
    "if(!failed||cached())throw Error('failed JSON published a cache entry');"
    "if(%d){if((%s)!==42)throw Error('JSON I/O error poisoned retry');"
    "if(%d&&!cached()?.loaded)throw Error('JSON retry did not publish loaded cache');}mark();%s",
    prefix, directory, wrapped ? "require.cache[path]" : "undefined", load, name, windows_errno, linux_errno,
    operation, fault == STREAM || fault == SHORT, load, wrapped, wrapped ? "});" : "");
  CHECK(written > 0 && (size_t)written < sizeof(program) && !text_file(entry, program));
  CHECK(qaplet_create_m3(&cfg, &runtime, NULL) == QAPLET_OK);
  CHECK(register_fault_host(runtime) == QAPLET_OK);
  qaplet_code code = run(runtime, entry);
  armed = 0;
  CHECK(reached_fault);
  if (fault == SHORT) CHECK(shortened_file && shortened_bytes == 2);
  qaplet_snapshot core = QAPLET_SNAPSHOT_INIT;
  qaplet_m2_snapshot native = QAPLET_M2_SNAPSHOT_INIT;
  CHECK(qaplet_get_snapshot(runtime, &core, NULL) == QAPLET_OK);
  CHECK(qaplet_get_m2_snapshot(runtime, &native, NULL) == QAPLET_OK);
  CHECK(core.source_cache_bytes <= source_at_arm && native.native_handles <= handles_at_arm);
  /* The same catch/finally body retains 3 MiB in the recoverable controls.
   * A post-failure Host callback alone cannot witness JS continuation. */
  int continued = core.engine_current_bytes >= engine_at_arm + 1024u * 1024u;
  if (fault == ALLOCATE || fault == STOP) {
    qaplet_code expected = fault == ALLOCATE ? QAPLET_MEMORY_LIMIT : QAPLET_EXECUTION_STOPPED;
    CHECK(code == expected && core.termination_reason == expected && !effects && !continued);
    CHECK(!native.native_uncertain_handles);
    if (fault == STOP) CHECK(stop_result == QAPLET_OK);
    CHECK(qaplet_request_stop(runtime, NULL) == QAPLET_OK);
    CHECK(qaplet_get_snapshot(runtime, &core, NULL) == QAPLET_OK && core.termination_reason == expected);
    return finish(runtime);
  }
  CHECK(code == QAPLET_OK && effects == 1 && !core.termination_reason && continued);
  int native_error = fault == READ_CLOSE ? EACCES : fault == STREAM ? EMFILE : fault == SHORT ? EIO : EINTR;
  char capabilities[4096] = {0}, expected_native[96];
  qaplet_result result = QAPLET_RESULT_INIT;
  result.buffer = capabilities;
  result.capacity = sizeof(capabilities) - 1;
  snprintf(expected_native, sizeof(expected_native), "\"last_native_error\":{\"domain\":\"errno\",\"value\":%d}", native_error);
  CHECK(qaplet_get_instance_capabilities(runtime, &result, NULL) == QAPLET_OK && strstr(capabilities, expected_native));
  if (fault == STREAM || fault == SHORT) {
    CHECK(native.native_handles == handles_at_arm && !native.native_uncertain_handles);
    return finish(runtime);
  }
  qaplet_m2_diagnostic detail = QAPLET_M2_DIAGNOSTIC_INIT;
  CHECK(qaplet_get_m2_diagnostic(runtime, &detail, NULL) == QAPLET_OK);
  CHECK(detail.cleanup_error_domain == QAPLET_ERROR_DOMAIN_ERRNO && detail.cleanup_error == EINTR);
  CHECK(native.native_uncertain_handles == 1);
  CHECK(qaplet_close(runtime, NULL) == QAPLET_IO_ERROR && !check_closed(runtime));
  qaplet_drive_result drive = QAPLET_DRIVE_RESULT_INIT;
  CHECK(qaplet_quiesce(runtime, 0, &drive, NULL) == QAPLET_IO_ERROR && drive.reason != QAPLET_DRIVE_QUIESCENT);
  CHECK(qaplet_destroy(runtime, NULL) == QAPLET_BUSY && held_file && !__real_fclose(held_file));
  CHECK(qaplet_get_m2_snapshot(runtime, &native, NULL) == QAPLET_OK && native.native_uncertain_handles == 1);
  return 0;
}

static int heap_pressure(void) {
  const size_t offered = 1024u * 1024u;
  qaplet_m3_config cfg = config();
  qaplet_runtime *runtime = NULL;
  qaplet_snapshot baseline = QAPLET_SNAPSHOT_INIT;
  CHECK(qaplet_create_m3(&cfg, &runtime, NULL) == QAPLET_OK);
  CHECK(qaplet_get_snapshot(runtime, &baseline, NULL) == QAPLET_OK);
  CHECK(!finish(runtime));

  const char small[] = "import value from './small.json' with {type:'json'};if(value!==42)throw Error('JSON under heap cap');";
  const char pressure[] = "import{arm,mark}from'host:json';import value from './small.json' with {type:'json'};"
    "if(value!==42)throw Error('JSON under heap cap');mark();arm();"
    "try{await import('./pressure.json?heap',{with:{type:'json'}})}catch{mark()}mark();";
  CHECK(!json_file("small.json", 2) && !json_file("pressure.json", offered));
  CHECK(!text_file("small.mjs", small) && !text_file("pressure.mjs", pressure));
  cfg.base.limits.engine_heap_bytes = baseline.engine_peak_bytes + 128u * 1024u;
  CHECK(qaplet_create_m3(&cfg, &runtime, NULL) == QAPLET_OK && register_fault_host(runtime) == QAPLET_OK);
  qaplet_node_resource_limits limits = QAPLET_NODE_RESOURCE_LIMITS_INIT;
  CHECK(qaplet_get_node_resource_limits(runtime, &limits, NULL) == QAPLET_OK && offered == limits.json_bytes);
  CHECK(run(runtime, "pressure.mjs") == QAPLET_MEMORY_LIMIT);
  armed = 0;
  qaplet_snapshot after = QAPLET_SNAPSHOT_INIT;
  CHECK(qaplet_get_snapshot(runtime, &after, NULL) == QAPLET_OK);
  CHECK(after.lifecycle == QAPLET_FAILED && after.termination_reason == QAPLET_MEMORY_LIMIT);
  if (effects != 1 || heap_available_at_arm >= offered)
    fprintf(stderr, "JSON heap precondition: effects=%u available=%llu offered=%zu heap=%llu peak=%llu source=%llu\n",
            effects, (unsigned long long)heap_available_at_arm, offered,
            (unsigned long long)after.limits.engine_heap_bytes, (unsigned long long)after.engine_peak_bytes,
            (unsigned long long)source_at_arm);
  CHECK(effects == 1 && heap_available_at_arm < offered);
  CHECK(offered < after.limits.source_bytes && offered + source_at_arm < after.limits.source_cache_bytes);
  CHECK(qaplet_request_stop(runtime, NULL) == QAPLET_OK);
  CHECK(qaplet_get_snapshot(runtime, &after, NULL) == QAPLET_OK && after.termination_reason == QAPLET_MEMORY_LIMIT);
  CHECK(!finish(runtime));

  CHECK(qaplet_create_m3(&cfg, &runtime, NULL) == QAPLET_OK);
  CHECK(run(runtime, "small.mjs") == QAPLET_OK && !finish(runtime));
  return 0;
}

static int native_pressure(void) {
  qaplet_m3_config cfg = config();
  cfg.native.limits.operation_data_bytes = cfg.native.limits.process_data_bytes = 4096;
  cfg.native.limits.io_block_bytes = 1024;
  cfg.native.limits.work_input_bytes = cfg.native.limits.work_output_bytes = 1024;
  qaplet_runtime *runtime = NULL;
  qaplet_snapshot baseline = QAPLET_SNAPSHOT_INIT;
  CHECK(qaplet_create_m3(&cfg, &runtime, NULL) == QAPLET_OK);
  CHECK(qaplet_get_snapshot(runtime, &baseline, NULL) == QAPLET_OK && !finish(runtime));
  cfg.base.limits.native_storage_bytes = baseline.native_peak_bytes + 256u * 1024u;

  /* The request path needs more native bytes than the measured residual
   * capacity. Live Buffer provenance is checked through the public snapshot. */
  char target[182];
  memset(target, 'x', sizeof(target) - sizeof(".json"));
  memcpy(target + sizeof(target) - sizeof(".json"), ".json", sizeof(".json"));
  CHECK(!json_file(target, 2) && !json_file("before.json", 2));
  const char program[] =
    "import{arm,mark}from'host:json';const options={with:{type:'json'}};"
    "const initial=await import('./before.json?kept',options);if(initial.default!==42)throw Error('first JSON');"
    "const held=[];let exhausted=false;"
    "try{for(let i=0;i<65536;i++)held.push(Buffer.alloc(1));}"
    "catch(e){if(!(e instanceof RangeError)||e.code!=='ERR_QAPLET_LIMIT')throw e;exhausted=true;}"
    "if(!exhausted)throw Error('did not reach native limit');arm();"
    "const target='./'+'x'.repeat(176)+'.json?held';"
    "try{await import(target,options);throw Error('accepted with native storage occupied')}"
    "catch(e){if(!(e instanceof RangeError)||e.code!=='ERR_QAPLET_LIMIT')throw e;}"
    "held.length=0;if((await import(target,options)).default!==42)throw Error('native limit did not recover');"
    "if(await import('./before.json?kept',options)!==initial)throw Error('existing JSON job lost');mark();";
  CHECK(strlen(target) == 181 && !text_file("native.mjs", program));
  CHECK(qaplet_create_m3(&cfg, &runtime, NULL) == QAPLET_OK && register_fault_host(runtime) == QAPLET_OK);
  CHECK(run(runtime, "native.mjs") == QAPLET_OK);
  armed = 0;
  qaplet_snapshot after = QAPLET_SNAPSHOT_INIT;
  qaplet_node_resource_snapshot retired = QAPLET_NODE_RESOURCE_SNAPSHOT_INIT;
  CHECK(qaplet_get_snapshot(runtime, &after, NULL) == QAPLET_OK && after.lifecycle == QAPLET_OPEN && !after.termination_reason);
  CHECK(effects == 1 && backing_at_arm && native_available_at_arm < strlen(target));
  CHECK(qaplet_get_node_resource_snapshot(runtime, &retired, NULL) == QAPLET_OK && !retired.backing_current_bytes);
  CHECK(!finish(runtime));
  return 0;
}

int main(int argc, char **argv) {
  CHECK(argc == 2);
  const char *mode = argv[1];
  int result;
  if (!strcmp(mode, "legacy")) result = legacy();
  else if (!strcmp(mode, "allocation") || !strcmp(mode, "stop") || !strcmp(mode, "close") ||
           !strncmp(mode, "cjs-", 4) || !strncmp(mode, "bridge-", 7)) result = controlled(mode);
  else if (!strcmp(mode, "heap")) result = heap_pressure();
  else if (!strcmp(mode, "native")) result = native_pressure();
  else result = resources(mode);
  if (!result) puts("JSON public C: pass");
  return result;
}
