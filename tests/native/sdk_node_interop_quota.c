/* SPDX-License-Identifier: MIT */
/* Run the package-only C consumer in a fresh writable directory. */
#include "qaplet.h"
#include <stdio.h>
#include <string.h>

#define CHECK(expr) do { if (!(expr)) { \
  fprintf(stderr, "interop quota line %d: %s\n", __LINE__, #expr); return 1; \
} } while (0)

typedef struct {
  qaplet_snapshot before, rejected;
  unsigned calls;
} observations;

typedef enum { SINGLE_SOURCE, SOURCE_CACHE, MODULE_COUNT, LINK_FAILURE } trial_kind;

static int write_file(const char *path, const char *text) {
  FILE *file = fopen(path, "wb");
  if (!file) return -1;
  size_t length = strlen(text);
  int failed = fwrite(text, 1, length, file) != length;
  return fclose(file) || failed;
}

static qaplet_code checkpoint(qaplet_runtime *runtime, uint64_t call,
                              size_t argc, const qaplet_value *argv, void *opaque) {
  (void)call;
  (void)argv;
  observations *seen = opaque;
  if (argc || seen->calls > 1) return QAPLET_HOST_ERROR;
  if (!seen->calls++) return qaplet_get_snapshot(runtime, &seen->before, NULL);
  qaplet_code code = qaplet_get_snapshot(runtime, &seen->rejected, NULL);
  if (code) return code;
  if (write_file("temporary.cjs", "exports.value = 9;\n") ||
      write_file("preserved.cjs", "exports.value = 8;\n")) return QAPLET_HOST_ERROR;
  return QAPLET_OK;
}

static int trial(trial_kind kind, uint64_t baseline_modules) {
  static const char application[] =
    "import { checkpoint } from 'host:interop';\n"
    "import { createRequire } from 'node:module';\n"
    "const require = createRequire(import.meta.url);\n"
    "await import('./accepted.cjs');\n"
    "checkpoint();\n"
    "let rejected;\n"
    "try { await import('./rejected.cjs'); } catch (error) { rejected = error; }\n"
    "if (!(rejected instanceof RangeError) || rejected.code !== 'ERR_QAPLET_LIMIT')\n"
    "  throw Error('source admission refusal: ' + rejected?.name + '/' + rejected?.code);\n"
    "checkpoint();\n"
    "if (require('./temporary.cjs').value !== 9 || require('./preserved.cjs').value !== 1)\n"
    "  throw Error('staged source ownership after rollback');\n";
  static const char link_application[] =
    "import { checkpoint } from 'host:interop';\n"
    "import { createRequire } from 'node:module';\n"
    "const require = createRequire(import.meta.url);\n"
    "checkpoint();\n"
    "let rejected;\n"
    "try { await import('./missing.mjs'); } catch (error) { rejected = error; }\n"
    "if (!(rejected instanceof SyntaxError) || globalThis.linkBodyRan)\n"
    "  throw Error('missing named export did not stop graph evaluation');\n"
    "checkpoint();\n"
    "const retained = require('./preserved.cjs');\n"
    "if (retained.value !== 1 || (await import('./preserved.cjs')).default !== retained)\n"
    "  throw Error('link failure lost the successfully staged source');\n";
  static const char accepted[] = "if (false) __exportStar(require('./preserved.cjs'), exports);\n";
  static const char preserved[] = "exports.value = 1;\n";
  static const char rejected[] =
    "if (false) __exportStar(require('./preserved.cjs'), exports);\n"
    "if (false) __exportStar(require('./temporary.cjs'), exports);\n"
    "if (false) __exportStar(require('./large.cjs'), exports);\n";
  static const char temporary[] = "exports.value = 2;\n";
  static const char missing[] = "import { missing } from './preserved.cjs';\nglobalThis.linkBodyRan = true;\n";
  char large[4098];
  size_t large_length = kind == SINGLE_SOURCE ? sizeof(large) - 1 : 128;
  memset(large, ' ', large_length);
  large[large_length] = 0;
  CHECK(!write_file("entry.mjs", kind == LINK_FAILURE ? link_application : application));
  CHECK(!write_file("accepted.cjs", accepted));
  CHECK(!write_file("preserved.cjs", preserved));
  CHECK(!write_file("rejected.cjs", rejected));
  CHECK(!write_file("temporary.cjs", temporary));
  CHECK(!write_file("large.cjs", large));
  CHECK(!write_file("missing.mjs", missing));
  qaplet_m3_config config = QAPLET_M3_CONFIG_INIT;
  config.stdio[0] = config.stdio[1] = config.stdio[2] = QAPLET_NODE_STDIO_IGNORE;
  config.base.limits.source_bytes = 4096;
  if (kind == SOURCE_CACHE)
    config.base.limits.source_cache_bytes = strlen(application) + strlen(accepted) + strlen(preserved) +
      strlen(rejected) + strlen(temporary) + large_length - 1;
  if (kind == MODULE_COUNT) {
    /* Five new identities precede the refusal: the Host module, the entry,
     * the accepted facade, and the accepted and preserved CJS records. */
    config.base.limits.module_count = baseline_modules + 5 + 2;
  }
  qaplet_runtime *runtime = NULL;
  CHECK(qaplet_create_m3(&config, &runtime, NULL) == QAPLET_OK);
  observations seen = {QAPLET_SNAPSHOT_INIT, QAPLET_SNAPSHOT_INIT, 0};
  qaplet_host_export export = QAPLET_HOST_EXPORT_INIT;
  export.name = "checkpoint";
  export.name_length = sizeof("checkpoint") - 1;
  export.kind = QAPLET_HOST_FUNCTION;
  export.function = checkpoint;
  export.userdata = &seen;
  qaplet_host_module host = QAPLET_HOST_MODULE_INIT;
  host.name = "host:interop";
  host.name_length = sizeof("host:interop") - 1;
  host.exports = &export;
  host.export_count = 1;
  CHECK(qaplet_register_host_module(runtime, &host, NULL) == QAPLET_OK);
  qaplet_progress progress = QAPLET_PROGRESS_INIT;
  qaplet_drive_result drive = QAPLET_DRIVE_RESULT_INIT;
  char message[512];
  qaplet_diagnostic diagnostic = QAPLET_DIAGNOSTIC_INIT;
  diagnostic.message = message;
  diagnostic.capacity = sizeof(message);
  qaplet_code code = qaplet_run_entry(runtime, "entry.mjs", sizeof("entry.mjs") - 1, &progress, &diagnostic);
  if (!code) code = qaplet_run(runtime, &drive, &diagnostic);
  if (code) fprintf(stderr, "%s\n", message);
  printf("trial=%d code=%d checks=%u source before=%llu rejected=%llu modules before=%llu rejected=%llu\n",
         kind, code, seen.calls, (unsigned long long)seen.before.source_cache_bytes,
         (unsigned long long)seen.rejected.source_cache_bytes,
         (unsigned long long)seen.before.module_count, (unsigned long long)seen.rejected.module_count);
  CHECK(qaplet_close(runtime, NULL) == QAPLET_OK);
  CHECK(qaplet_quiesce(runtime, 1000, &drive, NULL) == QAPLET_OK && drive.reason == QAPLET_DRIVE_QUIESCENT);
  qaplet_snapshot closed = QAPLET_SNAPSHOT_INIT;
  CHECK(qaplet_get_snapshot(runtime, &closed, NULL) == QAPLET_OK &&
        !closed.source_cache_bytes && !closed.module_count && !closed.engine_current_bytes);
  CHECK(qaplet_destroy(runtime, NULL) == QAPLET_OK);
  CHECK(code == QAPLET_OK && seen.calls == 2 && seen.rejected.termination_reason == QAPLET_OK);
  if (kind == LINK_FAILURE) {
    CHECK(seen.before.source_cache_bytes + strlen(missing) + strlen(preserved) == seen.rejected.source_cache_bytes);
    CHECK(seen.before.module_count + 3 == seen.rejected.module_count);
  } else {
    CHECK(seen.before.source_cache_bytes == seen.rejected.source_cache_bytes);
    CHECK(seen.before.module_count + 1 == seen.rejected.module_count);
  }
  if (kind == MODULE_COUNT) CHECK(seen.before.module_count + 2 == config.base.limits.module_count);
  if (kind == SOURCE_CACHE) CHECK(seen.before.source_cache_bytes == strlen(application) + strlen(accepted) + strlen(preserved));
  return 0;
}

int main(void) {
  qaplet_m3_config config = QAPLET_M3_CONFIG_INIT;
  config.stdio[0] = config.stdio[1] = config.stdio[2] = QAPLET_NODE_STDIO_IGNORE;
  qaplet_runtime *runtime = NULL;
  qaplet_snapshot baseline = QAPLET_SNAPSHOT_INIT;
  CHECK(qaplet_create_m3(&config, &runtime, NULL) == QAPLET_OK);
  CHECK(qaplet_get_snapshot(runtime, &baseline, NULL) == QAPLET_OK);
  CHECK(qaplet_close(runtime, NULL) == QAPLET_OK);
  CHECK(qaplet_destroy(runtime, NULL) == QAPLET_OK);
  CHECK(!trial(SINGLE_SOURCE, baseline.module_count));
  CHECK(!trial(SOURCE_CACHE, baseline.module_count));
  CHECK(!trial(MODULE_COUNT, baseline.module_count));
  CHECK(!trial(LINK_FAILURE, baseline.module_count));
  return 0;
}
