/* SPDX-License-Identifier: MIT */
/* Both package-external cycle hosts retain this translation unit. C9 only
 * includes the Darwin observer, without the Node workload or its entry point. */
#ifndef QAPLET_DARWIN_OBSERVER_ONLY
/* Built from a public, sealed SDK outside the checkout. */
#define _COSMO_SOURCE 1
#include "qaplet.h"

#include <dirent.h>
#include <errno.h>
#include <inttypes.h>
#include <limits.h>
#include <pthread.h>
#include <signal.h>
#include <stdatomic.h>
#include <stdbool.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/resource.h>
#include <sys/stat.h>
#include <sys/wait.h>
#include <time.h>
#include <unistd.h>
#include "libc/dce.h"
#include "libc/nt/dll.h"
#include "libc/nt/process.h"
#include "libc/nt/runtime.h"
#include "libc/nt/struct/unicodestring.h"
#include "libc/nt/synchronization.h"
#if defined(__x86_64__)
#include "libc/nt/errors.h"
#include "libc/nt/events.h"
#include "libc/thread/tls.h"
#endif

#define CYCLE(test) do { \
  if (!(test)) { fprintf(stderr, "Node endurance line %d: %s (errno=%d)\n", __LINE__, #test, errno); return 1; } \
} while (0)

enum { slots = 8, payload_bytes = 32, finish_event = 255, work_bytes = 65536 };
enum { normal, cancelled, file_error, simple };
enum { timer_mark = 1, stdio_mark = 2, file_mark = 4, child_mark = 8, batch_mark = 16 };
enum { active_ms = 120000, dispatch_limit = 500000, mixed_batch_spacing_ms = 1000 };
static const char seed[] = "node soak\0bytes\n";
static FILE *progress_file, *barriers;
static const char *fixture, *self, *loader;
static unsigned last_id, stdout_writes;

typedef struct {
  qaplet_runtime *runtime;
  pthread_t owner;
  pthread_mutex_t mutex;
  pthread_cond_t condition;
  atomic_bool entered;
  bool release, returned, copied;
  unsigned id, next_event, batch_marks, outcome, hooks, callbacks, batches;
  int child_pid;
  int64_t child_handle;
  bool ready, finished;
  off_t stdout_before;
} application;

typedef struct {
  uint64_t handles, reactor, uncertain, tokens, timers, referenced_timers;
  uint64_t operations, data, endpoints, io_operations, io_data, io_results, io_handoffs;
  uint64_t workers, worker_stack, work_operations, work_queued, work_running, work_results, work_handoffs, work_data;
  uint64_t helpers, helper_stack, processes, process_refs, process_results, process_helpers;
  uint64_t stream_bytes, stream_items;
} resources;

typedef struct {
  resources resource;
  qaplet_m3_snapshot app;
  qaplet_snapshot core;
  qaplet_node_execution_snapshot execution;
  qaplet_node_resource_snapshot node;
  uint64_t waits;
} observation;

#if defined(__x86_64__)
/* ProcessHandleInformation is a per-process ntdll ABI. Keep it diagnostic so
 * an unavailable or changing ABI cannot alter the resource gate.
 * https://github.com/winsiderss/systeminformer/blob/master/phnt/include/ntpsapi.h
 */
enum { windows_handle_info = 51, windows_object_type_info = 2,
       windows_handle_limit = 512, windows_handle_log_limit = 16,
       windows_owner_event_slots = sizeof(((struct CosmoTib *)0)->tib_events) / sizeof(intptr_t) };
typedef struct {
  uintptr_t slot, handle_count, pointer_count;
  uint32_t access, type, attributes, reserved;
} windows_handle_entry;
typedef struct {
  uintptr_t count, reserved;
  windows_handle_entry entries[windows_handle_limit];
} windows_handle_inventory;
_Static_assert(sizeof(windows_handle_entry) == 40, "NT handle table entry ABI");

static struct {
  unsigned pid,tid;
  int32_t (__msabi *get_handles)(int64_t,uint32_t *);
  int64_t (__msabi *snapshot_threads)(uint32_t,uint32_t);
  int32_t (__msabi *first)(int64_t,void *);
  int32_t (__msabi *next)(int64_t,void *);
  uint32_t (__msabi *last_error)(void);
  void (__msabi *set_error)(uint32_t);
  int32_t (__msabi *query_process)(int64_t, int, void *, uint32_t, uint32_t *);
  int32_t (__msabi *query_object)(int64_t, int, void *, uint32_t, uint32_t *);
  windows_handle_inventory baseline;
} windows_observer;

static bool windows_capture_handles(windows_handle_inventory *inventory, bool report_failure) {
  if (!windows_observer.query_process) return false;
  uint32_t bytes = 0;
  int32_t status = windows_observer.query_process(GetCurrentProcess(), windows_handle_info,
                                                  inventory, sizeof(*inventory), &bytes);
  if (status || !inventory->count || inventory->count > windows_handle_limit ||
      bytes != offsetof(windows_handle_inventory, entries) + inventory->count * sizeof(inventory->entries[0])) {
    if (report_failure)
      fprintf(stderr, "Node endurance Windows handle inventory: post-destroy unavailable status=0x%08" PRIx32
                      " bytes=%" PRIu32 "\n", (uint32_t)status, bytes);
    inventory->count = 0;
    return false;
  }
  return true;
}

static void windows_handle_type(const windows_handle_entry *entry, char name[64]) {
  /* ObjectTypeInformation carries the kernel's type label. Never request an
   * object name, which can expose a file path or other private data. */
  union { struct NtUnicodeString type; uint64_t buffer[64]; } info;
  if (!windows_observer.query_object ||
      windows_observer.query_object(entry->slot, windows_object_type_info, &info, sizeof(info), NULL)) return;
  uintptr_t begin = (uintptr_t)&info, text = (uintptr_t)info.type.Data;
  size_t bytes = info.type.Length, length = bytes / sizeof(char16_t);
  if (!length || length >= 64 || bytes % sizeof(char16_t) || text < begin ||
      text - begin > sizeof(info) - bytes) return;
  for (size_t i = 0; i < length; ++i) {
    char16_t ch = info.type.Data[i];
    if (!((ch >= 'A' && ch <= 'Z') || (ch >= 'a' && ch <= 'z') ||
          (ch >= '0' && ch <= '9') || ch == ' ')) return;
  }
  for (size_t i = 0; i < length; ++i) name[i] = (char)info.type.Data[i];
  name[length] = '\0';
}

static const char *windows_event_cache_field(const intptr_t *owner_events, uintptr_t slot) {
  if (!owner_events) return " owner_tls_cache=unavailable";
  for (size_t i = 0; i < windows_owner_event_slots; ++i) {
    if ((uintptr_t)owner_events[i] == slot) return " owner_tls_cache=present";
  }
  return " owner_tls_cache=absent";
}

static void windows_print_handle_changes(const windows_handle_inventory *before,
                                         const windows_handle_inventory *after, bool added,
                                         const intptr_t *owner_events) {
  size_t changes = 0;
  for (size_t i = 0; i < after->count; ++i) {
    const windows_handle_entry *entry = &after->entries[i];
    size_t j = 0;
    for (; j < before->count; ++j) {
      const windows_handle_entry *previous = &before->entries[j];
      if (entry->slot == previous->slot && entry->type == previous->type &&
          entry->access == previous->access && entry->attributes == previous->attributes) break;
    }
    if (j < before->count || changes++ >= windows_handle_log_limit) continue;
    char name[64] = "unknown";
    if (added) windows_handle_type(entry, name);
    const char *cache = !strcmp(name, "Event") ? windows_event_cache_field(owner_events, entry->slot) : "";
    fprintf(stderr, "Node endurance Windows handle inventory: %s slot=0x%" PRIxPTR
                    " type=%s type_index=%" PRIu32 " access=0x%" PRIx32 "%s\n",
            added ? "added" : "removed", entry->slot, name, entry->type, entry->access, cache);
  }
  if (changes > windows_handle_log_limit)
    fprintf(stderr, "Node endurance Windows handle inventory: %zu additional %s slots\n",
            changes - windows_handle_log_limit, added ? "added" : "removed");
}
#endif

static uint32_t warm_owner_event_cache(void) {
#if defined(__x86_64__)
  if (IsWindows()) {
    /* Warm the Host owner's bounded Cosmopolitan I/O cache before the fixed
     * process baseline. Hold every slot at once so libc cannot reuse the first
     * Event for the next acquisition. CloseEventTls hands them back to libc. */
    if (!__tls_enabled) return kNtErrorInvalidState;
    const struct CosmoTib *owner = __get_tls_privileged();
    size_t cached = 0;
    for (size_t i = 0; i < windows_owner_event_slots; ++i)
      if (owner->tib_events[i]) ++cached;

    intptr_t events[windows_owner_event_slots];
    size_t acquired = 0;
    for (; acquired < windows_owner_event_slots; ++acquired) {
      events[acquired] = CreateEventTls();
      if (!events[acquired]) break;
    }
    bool complete = acquired == windows_owner_event_slots;
    uint32_t error = complete ? 0 : GetLastError();
    for (size_t i = 0; i < acquired; ++i) {
      /* The pinned libc drains cached Events before creating any new ones. */
      if (complete || i < cached) {
        CloseEventTls(events[i]);
      } else if (!CloseHandle(events[i])) {
        error = GetLastError();
      }
    }
    if (!complete) return error ? error : kNtErrorGenFailure;
  }
#endif
  return 0;
}

static void capture_handle_baseline(void) {
#if defined(__x86_64__)
  if (IsWindows()) (void)windows_capture_handles(&windows_observer.baseline, false);
#endif
}

static void report_handle_delta(void) {
#if defined(__x86_64__)
  if (IsWindows()) {
    /* The locked Cosmopolitan libc caches Windows events in the current
     * thread's TIB. Snapshot before writing any diagnostic output, which may
     * itself use an event. Membership here describes the owner thread only. */
    intptr_t owner_events[windows_owner_event_slots];
    const struct CosmoTib *owner = __tls_enabled ? __get_tls_privileged() : NULL;
    if (owner) memcpy(owner_events, owner->tib_events, sizeof(owner_events));
    const windows_handle_inventory *baseline = &windows_observer.baseline;
    if (!baseline->count) {
      fputs("Node endurance Windows handle inventory: baseline unavailable\n", stderr);
      return;
    }
    windows_handle_inventory failed = {0};
    if (!windows_capture_handles(&failed, true)) return;
    fprintf(stderr, "Node endurance Windows handle inventory: baseline_slots=%zu post_destroy_slots=%zu\n",
            (size_t)baseline->count, (size_t)failed.count);
    windows_print_handle_changes(baseline, &failed, true, owner ? owner_events : NULL);
    windows_print_handle_changes(&failed, baseline, false, NULL);
  }
#endif
}

#endif /* !QAPLET_DARWIN_OBSERVER_ONLY */

/* Cosmopolitan cannot call libproc on x86-64 Darwin. Its APE loader has no
 * dyld support. Use the XNU proc_info and thread_selfid syscall ABI on both
 * Darwin slices so the same post-destroy barrier is measured on each.
 * https://github.com/apple-oss-distributions/xnu/blob/main/bsd/kern/syscalls.master
 * https://github.com/apple-oss-distributions/xnu/blob/main/bsd/sys/proc_info_private.h
 */
enum { xnu_proc_info = 336, xnu_thread_selfid = 372, xnu_pidinfo = 2,
       xnu_list_fds = 1, xnu_task_info = 4, xnu_list_thread_ids = 28, xnu_sample_limit = 256 };
struct darwin_task_info {
  uint64_t virtual_size, resident_size, time_fields[4];
  int32_t task_fields[12];
};
_Static_assert(sizeof(struct darwin_task_info) == 96, "XNU proc_taskinfo ABI");
static struct {
  uint64_t owner, cpu_microseconds, rss_bytes;
  struct { int32_t fd; uint32_t type; } fds[xnu_sample_limit];
  uint64_t tids[xnu_sample_limit];
} darwin_observer;

static int64_t darwin_call(long number, long a, long b, long c, long d, void *buffer, long size) {
#if defined(__x86_64__)
  long result = 0x2000000 | number;
  register long arg4 asm("r10") = d;
  register void *arg5 asm("r8") = buffer;
  register long arg6 asm("r9") = size;
  /* XNU also uses rdx for a second return value. */
  asm volatile("syscall\n\tjnc 1f\n\tneg %%rax\n1:"
               : "+a"(result), "+d"(c) : "D"(a), "S"(b), "r"(arg4), "r"(arg5), "r"(arg6)
               : "rcx", "r11", "cc", "memory");
  return result;
#elif defined(__aarch64__)
  register long arg0 asm("x0") = a;
  register long arg1 asm("x1") = b;
  register long arg2 asm("x2") = c;
  register long arg3 asm("x3") = d;
  register void *arg4 asm("x4") = buffer;
  register long arg5 asm("x5") = size;
  register long syscall_number asm("x16") = number;
  asm volatile("svc #0x80\n\tb.cc 1f\n\tneg x0, x0\n1:"
               : "+r"(arg0), "+r"(arg1) : "r"(arg2), "r"(arg3), "r"(arg4), "r"(arg5), "r"(syscall_number)
               : "cc", "memory");
  return arg0;
#else
#error Unsupported Darwin observation architecture
#endif
}

static int64_t darwin_pidinfo(int flavor, void *buffer, size_t size) {
  int64_t bytes = darwin_call(xnu_proc_info, xnu_pidinfo, getpid(), flavor, 0, buffer, size);
  if (bytes < 0) errno = (int)-bytes;
  return bytes;
}

static int darwin_initialize_observer(void) {
  CYCLE(IsXnu());
  int64_t owner = darwin_call(xnu_thread_selfid, 0, 0, 0, 0, NULL, 0);
  CYCLE(owner > 0);
  darwin_observer.owner = owner;
  return 0;
}

static int darwin_resources(uint64_t *handles, uint64_t *threads) {
  CYCLE(IsXnu());
  int64_t fd_bytes = darwin_pidinfo(xnu_list_fds, darwin_observer.fds, sizeof(darwin_observer.fds));
  int64_t thread_bytes = darwin_pidinfo(xnu_list_thread_ids, darwin_observer.tids, sizeof(darwin_observer.tids));
  size_t fd_stride = sizeof(darwin_observer.fds[0]), thread_stride = sizeof(darwin_observer.tids[0]);
  CYCLE(fd_bytes > 0 && (uint64_t)fd_bytes < sizeof(darwin_observer.fds) && !(fd_bytes % fd_stride));
  CYCLE(thread_bytes > 0 && (uint64_t)thread_bytes < sizeof(darwin_observer.tids) && !(thread_bytes % thread_stride));
  *handles = fd_bytes / fd_stride;
  *threads = thread_bytes / thread_stride;
  bool owner_found = false;
  for (size_t i = 0; i < *threads; ++i) owner_found |= darwin_observer.tids[i] == darwin_observer.owner;
  CYCLE(owner_found);
  struct darwin_task_info task = {0};
  struct rusage usage;
  CYCLE(darwin_pidinfo(xnu_task_info, &task, sizeof(task)) == sizeof(task) && task.resident_size > 0);
  CYCLE(!getrusage(RUSAGE_SELF, &usage));
  darwin_observer.rss_bytes = task.resident_size;
  darwin_observer.cpu_microseconds = ((uint64_t)usage.ru_utime.tv_sec + usage.ru_stime.tv_sec) * 1000000 +
      usage.ru_utime.tv_usec + usage.ru_stime.tv_usec;
  return 0;
}

#ifndef QAPLET_DARWIN_OBSERVER_ONLY

static int initialize_observer(void) {
#if defined(__x86_64__)
  if(IsWindows()) {
    /* Borrow the already-loaded module once: no LoadLibrary references and
     * no FreeLibrary on this borrowed handle. All observation APIs are cached. */
    int64_t kernel=GetModuleHandleW(u"kernel32.dll");CYCLE(kernel);
    uint32_t (__msabi *pid)(void)=(void *)GetProcAddress(kernel,"GetCurrentProcessId");
    uint32_t (__msabi *tid)(void)=(void *)GetProcAddress(kernel,"GetCurrentThreadId");
    windows_observer.get_handles=(void *)GetProcAddress(kernel,"GetProcessHandleCount");
    windows_observer.snapshot_threads=(void *)GetProcAddress(kernel,"CreateToolhelp32Snapshot");
    windows_observer.first=(void *)GetProcAddress(kernel,"Thread32First");
    windows_observer.next=(void *)GetProcAddress(kernel,"Thread32Next");
    windows_observer.last_error=(void *)GetProcAddress(kernel,"GetLastError");
    windows_observer.set_error=(void *)GetProcAddress(kernel,"SetLastError");
    int64_t ntdll = GetModuleHandleW(u"ntdll.dll");
    if (ntdll) {
      windows_observer.query_process = (void *)GetProcAddress(ntdll, "NtQueryInformationProcess");
      windows_observer.query_object = (void *)GetProcAddress(ntdll, "NtQueryObject");
    }
    CYCLE(pid && tid && windows_observer.get_handles && windows_observer.snapshot_threads && windows_observer.first &&
          windows_observer.next && windows_observer.last_error && windows_observer.set_error);
    windows_observer.pid=pid();windows_observer.tid=tid();CYCLE(windows_observer.pid && windows_observer.tid);
    return 0;
  }
#endif
  if (IsXnu()) return darwin_initialize_observer();
  CYCLE(IsLinux());
  return 0;
}
static unsigned native_pid(void) {
#if defined(__x86_64__)
  if(IsWindows())return windows_observer.pid;
#endif
  return getpid();
}
static uint64_t native_tid(void) {
#if defined(__x86_64__)
  if(IsWindows())return windows_observer.tid;
#endif
  if (IsXnu()) return darwin_observer.owner;
  return getpid(); /* The fixture owner is the process main thread. */
}
static int os_resources(uint64_t *handles,uint64_t *threads) {
  *handles=*threads=0;
#if defined(__x86_64__)
  if(IsWindows()) {
    struct { uint32_t size,usage,id,owner;int32_t base,delta;uint32_t flags; } entry={0};
    entry.size=sizeof(entry);int64_t snap=windows_observer.snapshot_threads(4,0);CYCLE(snap!=-1);
    int more=windows_observer.first(snap,&entry);
    if(!more) { uint32_t error=windows_observer.last_error();(void)CloseHandle(snap);fprintf(stderr,"Node endurance observer: Thread32First failed native_error=%u\n",error);return 1; }
    do {
      if(entry.owner==windows_observer.pid)++*threads;
      entry.size=sizeof(entry);windows_observer.set_error(0);more=windows_observer.next(snap,&entry);
    } while(more);
    uint32_t error=windows_observer.last_error();int closed=CloseHandle(snap);
    if(error!=18) { fprintf(stderr,"Node endurance observer: Thread32Next incomplete native_error=%u\n",error);return 1; }
    CYCLE(closed && *threads);uint32_t count=0;CYCLE(windows_observer.get_handles(GetCurrentProcess(),&count));*handles=count;
    return 0;
  }
#endif
  if(IsLinux()) {
    const char *paths[]={"/proc/self/fd","/proc/self/task"};uint64_t *counts[]={handles,threads};
    for(unsigned i=0;i<2;++i) {
      DIR *dir=opendir(paths[i]);CYCLE(dir);struct dirent *entry;int error=0;
      for(;;) {
        errno=0;entry=readdir(dir);if(!entry){error=errno;break;}
        if(strcmp(entry->d_name,".") && strcmp(entry->d_name,".."))++*counts[i];
      }
      int closed=closedir(dir);
      if(error) { fprintf(stderr,"Node endurance observer: readdir incomplete path=%s errno=%d\n",paths[i],error);return 1; }
      CYCLE(!closed && *counts[i]);
    }
    return 0;
  }
  return darwin_resources(handles, threads);
}

static void darwin_resource_fields(uint64_t handles, uint64_t threads) {
  if (!IsXnu()) return;
  fputs(",\"file_descriptors\":[", barriers);
  for (size_t i = 0; i < handles; ++i)
    fprintf(barriers, "%s%" PRId32, i ? "," : "", darwin_observer.fds[i].fd);
  fputs("],\"native_thread_ids\":[", barriers);
  for (size_t i = 0; i < threads; ++i)
    fprintf(barriers, "%s%" PRIu64, i ? "," : "", darwin_observer.tids[i]);
  fprintf(barriers, "],\"rss_bytes\":%" PRIu64 ",\"cpu_microseconds\":%" PRIu64,
          darwin_observer.rss_bytes, darwin_observer.cpu_microseconds);
}

static uint64_t monotonic_ms(void) {
#if defined(__x86_64__)
  if (IsXnu()) {
    /* XNU gettimeofday's third argument returns mach_absolute_time, in
     * nanoseconds on x86-64. Use the kernel clock for Host elapsed evidence.
     * https://github.com/apple-oss-distributions/xnu/blob/xnu-11417.140.69/bsd/kern/kern_time.c
     * https://github.com/apple-oss-distributions/xnu/blob/xnu-11417.140.69/osfmk/i386/rtclock.c
     */
    enum { xnu_gettimeofday = 116 };
    uint64_t nanoseconds = 0;
    int64_t result = darwin_call(xnu_gettimeofday, 0, 0, (intptr_t)&nanoseconds, 0, NULL, 0);
    if (result || !nanoseconds) {
      fprintf(stderr, "Node endurance clock: XNU gettimeofday failed result=%" PRId64 "\n", result);
      abort();
    }
    return nanoseconds / 1000000;
  }
#endif
  struct timespec t;
  if (clock_gettime(CLOCK_MONOTONIC, &t)) abort();
  return (uint64_t)t.tv_sec * 1000 + (uint64_t)t.tv_nsec / 1000000;
}

static qaplet_string string(const char *s) {
  return (qaplet_string){s, strlen(s)};
}

static bool same(const qaplet_value *value, const char *text) {
  return value->type == QAPLET_VALUE_STRING && value->length == strlen(text) &&
         !memcmp(value->data, text, value->length);
}

static qaplet_code mark(qaplet_runtime *runtime, uint64_t call, size_t argc,
                        const qaplet_value *argv, void *userdata) {
  (void)call;
  application *a = userdata;
  if (runtime != a->runtime || !pthread_equal(a->owner, pthread_self()) || argc != 3 ||
      argv[1].type != QAPLET_VALUE_DOUBLE || argv[1].number != a->id ||
      argv[2].type != QAPLET_VALUE_DOUBLE) return QAPLET_HOST_ERROR;
  ++a->callbacks;
  double observed = argv[2].number;
  const qaplet_value *name = &argv[0];
  if (same(name, "ready") && !a->ready && !observed) {
    a->ready = true;
    return QAPLET_OK;
  }
  if (!a->ready) return QAPLET_HOST_ERROR;
  if (same(name, "finish") && !a->finished && observed + 1 == a->next_event) {
    a->finished = true;
    return QAPLET_OK;
  }
  if (a->finished && observed == a->next_event) {
    if (same(name, "beforeExit") && a->hooks == 0) {
      a->hooks = 1;
      return QAPLET_OK;
    }
    if (same(name, "exit") && a->hooks == 1) {
      a->hooks = 2;
      return QAPLET_OK;
    }
  }
  if (same(name, "child-pid") && !a->child_pid && observed > 1 && observed <= INT_MAX) {
    a->child_pid = (int)observed;
    if (IsWindows()) {
      a->child_handle = OpenProcess(0x100000, false, a->child_pid);
      if (!a->child_handle || WaitForSingleObject(a->child_handle, 0) != 258) return QAPLET_HOST_ERROR;
    } else if (kill(a->child_pid, 0)) return QAPLET_HOST_ERROR;
    return QAPLET_OK;
  }
  if (observed + 1 != a->next_event || a->finished) return QAPLET_HOST_ERROR;
  unsigned bit = 0;
  if (same(name, "timer")) bit = timer_mark;
  if (same(name, "stdio")) {
    struct stat output;
    if (fstat(STDOUT_FILENO, &output) || output.st_size != a->stdout_before + (off_t)sizeof("stdio\n") - 1)
      return QAPLET_HOST_ERROR;
    bit = stdio_mark;
  }
  if (same(name, a->outcome == file_error ? "file-error" : "file")) bit = file_mark;
  if (same(name, "child")) bit = child_mark;
  if (same(name, "batch") && a->batch_marks == (timer_mark | stdio_mark | file_mark | child_mark)) bit = batch_mark;
  if (!bit || (a->batch_marks & bit)) return QAPLET_HOST_ERROR;
  a->batch_marks |= bit;
  return QAPLET_OK;
}

static qaplet_code echo(qaplet_work_context *context, const void *data, size_t length,
                        qaplet_work_output *output, void *userdata) {
  (void)context;
  (void)userdata;
  if (length != 1 || output->capacity != 1) return QAPLET_HOST_ERROR;
  memcpy(output->data, data, length);
  output->length = length;
  return QAPLET_OK;
}

static qaplet_code held(qaplet_work_context *context, const void *data, size_t length,
                        qaplet_work_output *output, void *userdata) {
  application *a = userdata;
  pthread_mutex_lock(&a->mutex);
  atomic_store(&a->entered, true);
  while (!a->release) pthread_cond_wait(&a->condition, &a->mutex);
  a->copied = qaplet_work_cancelled(context) && length == 1 &&
              *(const unsigned char *)data == 17 && output->capacity == work_bytes;
  a->returned = true;
  pthread_mutex_unlock(&a->mutex);
  return QAPLET_OK;
}

static int bindings(application *a) {
  qaplet_host_export export = QAPLET_HOST_EXPORT_INIT;
  export.name = "mark";
  export.name_length = 4;
  export.kind = QAPLET_HOST_FUNCTION;
  export.function = mark;
  export.userdata = a;
  qaplet_host_module module = QAPLET_HOST_MODULE_INIT;
  module.name = "host:endurance";
  module.name_length = 14;
  module.exports = &export;
  module.export_count = 1;
  CYCLE(!qaplet_register_host_module(a->runtime, &module, NULL));

  qaplet_work_handler work = QAPLET_WORK_HANDLER_INIT;
  work.name = "echo";
  work.name_length = 4;
  work.function = echo;
  work.input_bytes = 1;
  work.output_bytes = 1;
  CYCLE(!qaplet_register_work_handler(a->runtime, &work, NULL));
  work.name = "held";
  work.function = held;
  work.userdata = a;
  work.output_bytes = work_bytes;
  CYCLE(!qaplet_register_work_handler(a->runtime, &work, NULL));
  return 0;
}

static int snapshot(application *a, observation *o) {
  qaplet_runtime *r = a->runtime;
  qaplet_m2_snapshot m = QAPLET_M2_SNAPSHOT_INIT;
  qaplet_m2_diagnostic d = QAPLET_M2_DIAGNOSTIC_INIT;
  qaplet_resource_snapshot s = QAPLET_RESOURCE_SNAPSHOT_INIT;
  qaplet_timer_snapshot timer = QAPLET_TIMER_SNAPSHOT_INIT;
  qaplet_process_snapshot p = QAPLET_PROCESS_SNAPSHOT_INIT;
  qaplet_io_snapshot io = QAPLET_IO_SNAPSHOT_INIT;
  qaplet_work_snapshot w = QAPLET_WORK_SNAPSHOT_INIT;
  o->app = (qaplet_m3_snapshot)QAPLET_M3_SNAPSHOT_INIT;
  o->core = (qaplet_snapshot)QAPLET_SNAPSHOT_INIT;
  o->execution = (qaplet_node_execution_snapshot)QAPLET_NODE_EXECUTION_SNAPSHOT_INIT;
  o->node = (qaplet_node_resource_snapshot)QAPLET_NODE_RESOURCE_SNAPSHOT_INIT;
  CYCLE(!qaplet_get_m3_snapshot(r, &o->app, NULL) && !qaplet_get_snapshot(r, &o->core, NULL));
  CYCLE(!qaplet_get_node_execution_snapshot(r, &o->execution, NULL));
  CYCLE(!qaplet_get_node_resource_snapshot(r, &o->node, NULL));
  CYCLE(!qaplet_get_m2_snapshot(r, &m, NULL) && !qaplet_get_m2_diagnostic(r, &d, NULL));
  CYCLE(!qaplet_get_resource_snapshot(r, &s, NULL) && !qaplet_get_timer_snapshot(r, &timer, NULL));
  CYCLE(!qaplet_get_process_snapshot(r, &p, NULL) && !qaplet_get_io_snapshot(r, &io, NULL));
  CYCLE(!qaplet_get_work_snapshot(r, &w, NULL));
  CYCLE(!d.primary_reason && !d.cleanup_reason && !d.control_error_domain && !d.control_error &&
        !d.native_uncertain_handles && !o->app.termination_reason && !o->app.cleanup_reason);
  o->resource = (resources){
    .handles = m.native_handles, .reactor = m.reactor_registrations, .uncertain = m.native_uncertain_handles,
    .tokens = m.keepalive_tokens, .timers = timer.current, .referenced_timers = timer.referenced,
    .operations = s.operations, .data = s.operation_data_bytes, .endpoints = s.io_endpoints,
    .io_operations = s.io_operations, .io_data = s.io_data_bytes, .io_results = io.retained_results,
    .io_handoffs = io.pending_handoffs, .workers = w.worker_threads, .worker_stack = w.worker_stack_bytes,
    .work_operations = w.operations, .work_queued = w.queued, .work_running = w.running,
    .work_results = w.retained_results, .work_handoffs = w.pending_handoffs, .work_data = w.data_bytes,
    .helpers = s.helper_threads, .helper_stack = s.helper_stack_bytes, .processes = p.processes,
    .process_refs = p.referenced, .process_results = p.retained_results, .process_helpers = p.helper_threads,
    .stream_bytes = o->node.stream_queued_current_bytes, .stream_items = o->node.stream_queued_current_items,
  };
  o->waits = m.wait_calls;
  return 0;
}

static void barrier(const char *type, const char *phase, const application *a, const observation *o);

static int stable_open(application *a, observation *o, unsigned tokens, const resources *baseline) {
  CYCLE(!snapshot(a, o));
  CYCLE(o->app.lifecycle == QAPLET_OPEN && o->app.application == QAPLET_APP_RUNNING &&
        o->app.application_reason == QAPLET_APP_REASON_NONE && !o->app.root_settled);
  CYCLE(o->execution.application_started && o->execution.ledger_active && !o->execution.total_timeout_ms &&
        o->execution.active_timeout_ms == active_ms && o->execution.dispatch_limit == dispatch_limit);
  CYCLE(o->core.events_accepted == o->core.events_consumed && !o->core.events_dropped && !o->core.queue_depth);
  resources *r = &o->resource;
  bool resources_retired = r->tokens == tokens && !r->timers && !r->referenced_timers && !r->uncertain &&
        !r->operations && !r->data && !r->io_operations && !r->io_data && !r->io_handoffs && !r->io_results &&
        !r->work_operations && !r->work_queued && !r->work_running && !r->work_results && !r->work_handoffs &&
        !r->work_data && !r->processes && !r->process_refs && !r->process_results && !r->process_helpers &&
        !r->stream_bytes && !r->stream_items;
  bool baseline_matches = !baseline || !memcmp(r, baseline, sizeof(*r));
  if (!resources_retired || !baseline_matches) {
    barrier("failed-open", resources_retired ? "baseline" : "resources", a, o);
    fprintf(barriers, ",\"expected_tokens\":%u,\"batch\":%u}\n", tokens, a->batches);
    fflush(barriers);
  }
  CYCLE(resources_retired);
  CYCLE(baseline_matches);
  return 0;
}

static void identity_fields(FILE *f, const application *a) {
  fprintf(f, ",\"application_id\":%u,\"process_id\":%u,\"owner_thread_id\":%" PRIu64, a ? a->id : 0,
          native_pid(), native_tid());
}

static void observed_fields(FILE *f, const observation *o) {
  const resources *r = &o->resource;
  fprintf(f, ",\"lifecycle\":%u,\"application\":%u,\"application_reason\":%u,\"exit_code\":%d"
             ",\"root_settled\":%u,\"native_state\":%u,\"primary\":%u,\"cleanup\":%u"
             ",\"started\":%u,\"ledger\":%u",
          o->app.lifecycle, o->app.application, o->app.application_reason, o->app.exit_code,
          o->app.root_settled, o->app.native_state, o->app.termination_reason, o->app.cleanup_reason,
          o->execution.application_started, o->execution.ledger_active);
#define FIELD(name, value) fprintf(f, ",\"" name "\":%" PRIu64, (uint64_t)(value))
  FIELD("active_ms", o->execution.active_timeout_ms);
  FIELD("dispatch_limit", o->execution.dispatch_limit);
  FIELD("total_timeout_ms", o->execution.total_timeout_ms);
  FIELD("dispatches", o->core.execution_dispatches);
  FIELD("waits", o->waits);
  FIELD("engine", o->core.engine_current_bytes);
  FIELD("native_bytes", o->core.native_current_bytes);
  FIELD("queue", o->core.queue_depth);
  FIELD("accepted", o->core.events_accepted);
  FIELD("rejected", o->core.events_rejected);
  FIELD("consumed", o->core.events_consumed);
  FIELD("dropped", o->core.events_dropped);
  FIELD("stream_objects", o->node.stream_objects_current);
  FIELD("stream_objects_peak", o->node.stream_objects_peak);
  FIELD("backing_bytes", o->node.backing_current_bytes);
  FIELD("backing_peak", o->node.backing_peak_bytes);
#define RESOURCE(key) FIELD(#key, r->key)
  RESOURCE(handles); RESOURCE(reactor); RESOURCE(uncertain); RESOURCE(tokens);
  RESOURCE(timers); RESOURCE(referenced_timers); RESOURCE(operations); RESOURCE(data);
  RESOURCE(endpoints); RESOURCE(io_operations); RESOURCE(io_data); RESOURCE(io_results); RESOURCE(io_handoffs);
  RESOURCE(workers); RESOURCE(worker_stack); RESOURCE(work_operations); RESOURCE(work_queued);
  RESOURCE(work_running); RESOURCE(work_results); RESOURCE(work_handoffs); RESOURCE(work_data);
  RESOURCE(helpers); RESOURCE(helper_stack); RESOURCE(processes); RESOURCE(process_refs);
  RESOURCE(process_results); RESOURCE(process_helpers); RESOURCE(stream_bytes); RESOURCE(stream_items);
#undef RESOURCE
#undef FIELD
}


static void progress(const char *type, const char *phase, const application *a,
                     unsigned requested, unsigned completed, uint64_t elapsed_ms) {
  fprintf(progress_file, "{\"type\":\"%s\",\"phase\":\"%s\",\"at_ms\":%" PRIu64
                        ",\"requested\":%u,\"completed\":%u,\"elapsed_ms\":%" PRIu64,
          type, phase, monotonic_ms(), requested, completed, elapsed_ms);
  identity_fields(progress_file, a);
  fputs("}\n", progress_file);
  fflush(progress_file);
}

static void barrier(const char *type, const char *phase, const application *a, const observation *o) {
  fprintf(barriers, "{\"type\":\"%s\",\"phase\":\"%s\",\"at_ms\":%" PRIu64,
          type, phase, monotonic_ms());
  identity_fields(barriers, a);
  observed_fields(barriers, o);
}

static int create(application *a) {
  a->owner = pthread_self();
  a->id = ++last_id;
  atomic_init(&a->entered, false);
  CYCLE(!pthread_mutex_init(&a->mutex, NULL) && !pthread_cond_init(&a->condition, NULL));
  char id[32];
  snprintf(id, sizeof(id), "%u", a->id);
  bool use_loader = strcmp(loader, "-") != 0;
  qaplet_string args[] = {string(id), string(use_loader ? loader : self),
                          string(use_loader ? self : "--child"), string("--child")};
  qaplet_m3_config config = QAPLET_M3_CONFIG_INIT;
  config.base.argc = use_loader ? 4 : 3;
  config.base.argv = args;
  config.base.limits.event_queue_slots = slots;
  config.base.limits.event_payload_bytes = payload_bytes;
  config.base.limits.execution_timeout_ms = active_ms;
  config.base.limits.execution_dispatches = dispatch_limit;
  config.native.limits.operation_data_bytes = work_bytes + 1;
  config.native.limits.io_block_bytes = 32768;
  config.stdio[0] = config.stdio[2] = QAPLET_NODE_STDIO_IGNORE;
  config.stdio[1] = QAPLET_NODE_STDIO_ATTACH;
  qaplet_node_execution_config execution = QAPLET_NODE_EXECUTION_CONFIG_INIT;
  CYCLE(!qaplet_create_m3_with_execution(&config, NULL, &execution, &a->runtime, NULL, NULL));
  CYCLE(!bindings(a));
  CYCLE(qaplet_post_event(a->runtime, 0, 0, NULL, 0, NULL) == QAPLET_NO_HANDLER);
  char message[1024] = {0};
  qaplet_diagnostic diagnostic = QAPLET_DIAGNOSTIC_INIT;
  diagnostic.message = message;
  diagnostic.capacity = sizeof(message);
  qaplet_progress entry = QAPLET_PROGRESS_INIT;
  qaplet_code code = qaplet_run_entry(a->runtime, fixture, strlen(fixture), &entry, &diagnostic);
  if (code) fprintf(stderr, "Node endurance entry code=%d message=%s\n", code, message);
  CYCLE(!code && a->ready && entry.phase == QAPLET_PHASE_PENDING);
  return 0;
}

static int step(application *a, uint64_t wait_ms, qaplet_drive_result *drive) {
  char message[1024] = {0};
  qaplet_diagnostic d = QAPLET_DIAGNOSTIC_INIT;
  d.message = message;
  d.capacity = sizeof(message);
  qaplet_code code = qaplet_run_once(a->runtime, wait_ms, drive, &d);
  if (code) fprintf(stderr, "Node endurance drive code=%d message=%s\n", code, message);
  CYCLE(!code && !drive->code);
  return 0;
}

static int post(application *a, unsigned type) {
  unsigned char payload[payload_bytes];
  for (unsigned i = 0; i < sizeof(payload); ++i) payload[i] = a->next_event + i;
  CYCLE(!qaplet_post_event(a->runtime, type, a->next_event, payload, sizeof(payload), NULL));
  memset(payload, 0xff, sizeof(payload));
  ++a->next_event;
  return 0;
}

static int retire_child(application *a) {
  CYCLE(a->child_pid > 1);
  if (IsWindows()) {
    CYCLE(a->child_handle && WaitForSingleObject(a->child_handle, 2000) == 0);
    CYCLE(CloseHandle(a->child_handle));
    a->child_handle = 0;
  } else {
    CYCLE(kill(a->child_pid, 0) == -1 && errno == ESRCH);
    int status;
    CYCLE(waitpid(a->child_pid, &status, WNOHANG) == -1 && errno == ECHILD);
  }
  a->child_pid = 0;
  return 0;
}

static int batch_retirement_pending(application *a, const resources *baseline) {
  qaplet_process_snapshot child = QAPLET_PROCESS_SNAPSHOT_INIT;
  qaplet_io_snapshot io = QAPLET_IO_SNAPSHOT_INIT;
  if (qaplet_get_process_snapshot(a->runtime, &child, NULL) ||
      qaplet_get_io_snapshot(a->runtime, &io, NULL))
    return -1;
  if (child.processes != child.helper_threads || child.referenced || child.retained_results ||
      io.pending_handoffs || io.operations != io.retained_results || io.operations > io.helper_threads)
    return 0;
  /* A child close callback can detach its pipes after this drive's I/O
   * collection. Let the owner collect those endpoints before we compare
   * the OPEN snapshot. The deadline and all resource checks stay fixed. */
  return child.helper_threads || io.operations || (baseline && io.endpoints > baseline->endpoints);
}

static int drive_batch_retirement(application *a, uint64_t deadline, const resources *baseline) {
  int pending = batch_retirement_pending(a, baseline);
  if (pending <= 0) return pending < 0;

  /* A released child or a completed I/O handoff can still own an OS helper.
   * Keep the owner reactor able to wait while it attempts the physical join. */
  qaplet_keepalive token = QAPLET_KEEPALIVE_INIT;
  CYCLE(!qaplet_keepalive_create(a->runtime, &token, NULL));
  while (pending > 0) {
    uint64_t now = monotonic_ms();
    if (now >= deadline) break;
    uint64_t remaining = deadline - now;
    qaplet_drive_result drive = QAPLET_DRIVE_RESULT_INIT;
    if (step(a, remaining < 20 ? remaining : 20, &drive)) {
      pending = -1;
      break;
    }
    pending = batch_retirement_pending(a, baseline);
  }
  CYCLE(!qaplet_keepalive_release(a->runtime, &token, NULL));
  /* The OPEN gate rejects any helpers or extra endpoints still retained. */
  return pending < 0;
}

static int check_file(void) {
  FILE *file = fopen("output.bin", "rb");
  CYCLE(file);
  char output[sizeof(seed)];
  size_t count = fread(output, 1, sizeof(output), file);
  CYCLE(!fclose(file) && count == sizeof(seed) - 1 && !memcmp(output, seed, count));
  return 0;
}

static int cancel_work(application *a) {
  qaplet_runtime *r = a->runtime;
  qaplet_work_task task = QAPLET_WORK_TASK_INIT, refused = QAPLET_WORK_TASK_INIT;
  atomic_store(&a->entered, false);
  a->release = a->returned = a->copied = false;
  unsigned char data = 17;
  CYCLE(!qaplet_work_submit(r, "held", 4, &data, 1, &task, NULL));
  data = 0;
  uint64_t deadline = monotonic_ms() + 5000;
  while (!atomic_load(&a->entered) && monotonic_ms() < deadline) usleep(100);
  CYCLE(atomic_load(&a->entered) && !qaplet_work_cancel(r, &task, NULL));
  qaplet_work_status status = QAPLET_WORK_STATUS_INIT;
  qaplet_resource_snapshot charged = QAPLET_RESOURCE_SNAPSHOT_INIT;
  CYCLE(!qaplet_get_work_status(r, &task, &status, NULL) && status.state == QAPLET_WORK_CANCELLED &&
        status.code == QAPLET_CANCELLED && status.physical_pending);
  CYCLE(!qaplet_get_resource_snapshot(r, &charged, NULL) && charged.operations == 1 &&
        charged.operation_data_bytes == work_bytes + 1);
  CYCLE(qaplet_work_submit(r, "echo", 4, &data, 1, &refused, NULL) == QAPLET_RESOURCE_LIMIT &&
        !refused.runtime_id && !refused.slot && !refused.generation);
  barrier("retained", "cancel", a, &(observation){0});
  fprintf(barriers, ",\"batch\":%u,\"work_code\":%u,\"physical_pending\":%" PRIu64
                    ",\"pending_handoff\":%" PRIu64 ",\"charged_operations\":%" PRIu64
                    ",\"charged_bytes\":%" PRIu64 ",\"competing_code\":24}\n",
          a->batches + 1, status.code, status.physical_pending, status.pending_handoff,
          charged.operations, charged.operation_data_bytes);
  pthread_mutex_lock(&a->mutex);
  a->release = true;
  pthread_cond_signal(&a->condition);
  pthread_mutex_unlock(&a->mutex);
  do {
    qaplet_drive_result drive = QAPLET_DRIVE_RESULT_INIT;
    CYCLE(!step(a, 20, &drive));
    CYCLE(!qaplet_get_work_status(r, &task, &status, NULL));
  } while ((status.physical_pending || status.pending_handoff) && monotonic_ms() < deadline);
  CYCLE(!status.physical_pending && !status.pending_handoff && a->returned && a->copied);
  CYCLE(!qaplet_work_release(r, &task, NULL));
  return 0;
}

static int batch(application *a, unsigned outcome, unsigned tokens, const resources *baseline) {
  qaplet_runtime *r = a->runtime;
  a->outcome = outcome;
  a->batch_marks = 0;
  unsigned next = a->next_event;
  uint64_t start = monotonic_ms();
  if (outcome == cancelled) CYCLE(!cancel_work(a));
  struct stat stdout_stat;
  CYCLE(!fstat(STDOUT_FILENO, &stdout_stat) && S_ISREG(stdout_stat.st_mode));
  a->stdout_before = stdout_stat.st_size;

  unsigned char data[payload_bytes + 1] = {17};
  qaplet_work_task task = QAPLET_WORK_TASK_INIT;
  CYCLE(!qaplet_work_submit(r, "echo", 4, data, 1, &task, NULL));
  data[0] = 0;
  CYCLE(qaplet_post_event(r, 0, next, data, sizeof(data), NULL) == QAPLET_PAYLOAD_TOO_LARGE);
  for (unsigned i = 0; i < slots; ++i) CYCLE(!post(a, i == slots - 1 && outcome == file_error ? slots : i));
  CYCLE(qaplet_post_event(r, slots, a->next_event, data, payload_bytes, NULL) == QAPLET_QUEUE_FULL);
  qaplet_snapshot queued = QAPLET_SNAPSHOT_INIT;
  CYCLE(!qaplet_get_snapshot(r, &queued, NULL) && queued.queue_depth == slots && queued.events_consumed == next);
  qaplet_work_status work = QAPLET_WORK_STATUS_INIT;
  uint64_t deadline = monotonic_ms() + 5000;
  do {
    CYCLE(!qaplet_get_work_status(r, &task, &work, NULL));
    if (work.state == QAPLET_WORK_SUCCEEDED && !work.physical_pending) break;
    usleep(100);
  } while (monotonic_ms() < deadline);
  CYCLE(work.state == QAPLET_WORK_SUCCEEDED && work.pending_handoff && !work.physical_pending);
  CYCLE(qaplet_work_cancel(r, &task, NULL) == QAPLET_ALREADY_COMPLETED);

  do {
    qaplet_drive_result drive = QAPLET_DRIVE_RESULT_INIT;
    CYCLE(!step(a, 20, &drive));
  } while (!(a->batch_marks & batch_mark) && monotonic_ms() < deadline);
  CYCLE(a->batch_marks == 31 && !retire_child(a));
  CYCLE(!qaplet_get_work_status(r, &task, &work, NULL) && !work.pending_handoff && !work.physical_pending);
  unsigned char output = 0;
  qaplet_work_result result = QAPLET_WORK_RESULT_INIT;
  result.buffer = &output;
  result.capacity = 1;
  CYCLE(!qaplet_work_copy_result(r, &task, &result, NULL) &&
        result.state == QAPLET_WORK_SUCCEEDED && result.length == 1 && output == 17);
  CYCLE(!qaplet_work_release(r, &task, NULL));
  if (outcome != file_error) CYCLE(!check_file());
  ++stdout_writes;
  ++a->batches;
  observation o;
  CYCLE(!drive_batch_retirement(a, deadline, baseline));
  CYCLE(!stable_open(a, &o, tokens, baseline) && o.core.events_consumed == next + slots);
  barrier("batch", outcome == cancelled ? "cancel" : outcome == file_error ? "error" : "load", a, &o);
  fprintf(barriers, ",\"batch\":%u,\"previous_events\":%u,\"elapsed_ms\":%" PRIu64
                    ",\"marks\":%u,\"bounded_queue\":%u,\"reliable_handoff\":1,\"child_retired\":1}\n",
          a->batches, next, monotonic_ms() - start, a->batch_marks, slots);
  return 0;
}

static int finish(application *a, qaplet_keepalive *token) {
  qaplet_runtime *r = a->runtime;
  CYCLE(!post(a, finish_event));
  if (token) {
    observation o;
    qaplet_drive_result drive = QAPLET_DRIVE_RESULT_INIT;
    CYCLE(!step(a, 0, &drive) && !snapshot(a, &o));
    CYCLE(a->finished && o.app.lifecycle == QAPLET_OPEN && o.app.application == QAPLET_APP_RUNNING &&
          o.app.root_settled && o.resource.tokens == 1);
    barrier("root-settled", "finish", a, &o);
    fputs("}\n", barriers);
    CYCLE(!qaplet_keepalive_release(r, token, NULL));
  }
  qaplet_drive_result drive = QAPLET_DRIVE_RESULT_INIT;
  CYCLE(!qaplet_run(r, &drive, NULL));
  observation o;
  CYCLE(!snapshot(a, &o));
  CYCLE(a->finished && a->hooks == 2 && o.app.lifecycle == QAPLET_OPEN &&
        o.app.application == QAPLET_APP_FINISHED && o.app.application_reason == QAPLET_APP_REASON_NATURAL &&
        o.app.root_settled && !o.app.exit_code && !o.resource.tokens);
  barrier("finished", "finish", a, &o);
  fputs(",\"hooks\":[\"beforeExit\",\"exit\"]}\n", barriers);
  return 0;
}

static int close_destroy(application *a) {
  qaplet_runtime *r = a->runtime;
  unsigned callbacks = a->callbacks;
  CYCLE(!qaplet_close(r, NULL) && !qaplet_close(r, NULL));
  CYCLE(qaplet_post_event(r, 0, 0, NULL, 0, NULL) == QAPLET_BAD_STATE);
  qaplet_drive_result drive = QAPLET_DRIVE_RESULT_INIT;
  CYCLE(!qaplet_quiesce(r, 5000, &drive, NULL) && drive.reason == QAPLET_DRIVE_QUIESCENT);
  observation o;
  resources zero = {0};
  CYCLE(!snapshot(a, &o));
  CYCLE(o.app.lifecycle == QAPLET_CLOSED && o.app.native_state == QAPLET_NATIVE_QUIESCENT &&
        !o.core.engine_current_bytes && !o.core.queue_depth &&
        !memcmp(&o.resource, &zero, sizeof(zero)) && a->callbacks == callbacks);
  barrier("quiescent", "cleanup", a, &o);
  fputs("}\n", barriers);
  CYCLE(!qaplet_destroy(r, NULL));
  CYCLE(!pthread_cond_destroy(&a->condition) && !pthread_mutex_destroy(&a->mutex));
  return 0;
}

static int cycle(unsigned outcome, bool warmup, unsigned index, uint64_t *baseline) {
  uint64_t start = monotonic_ms();
  application a = {0};
  CYCLE(!create(&a));
  if (outcome != simple) CYCLE(!batch(&a, outcome, 0, NULL));
  CYCLE(!finish(&a, NULL) && !close_destroy(&a));
  uint64_t handles, threads;
  CYCLE(!os_resources(&handles, &threads));
  if (baseline && !(handles <= baseline[0] && threads <= baseline[1])) {
    if (handles > baseline[0]) report_handle_delta();
    fprintf(stderr, "Node endurance cycle %u: post-destroy handles=%" PRIu64 " baseline_handles=%" PRIu64
                    " threads=%" PRIu64 " baseline_threads=%" PRIu64 "\n",
            index, handles, baseline[0], threads, baseline[1]);
    return 1;
  }
  fprintf(barriers, "{\"type\":\"cycle\",\"phase\":\"%s\",\"index\":%u,\"outcome\":%u"
                    ",\"handles\":%" PRIu64 ",\"threads\":%" PRIu64 ",\"elapsed_ms\":%" PRIu64,
          warmup ? "warmup" : "measured", index, outcome, handles, threads, monotonic_ms() - start);
  identity_fields(barriers, &a);
  darwin_resource_fields(handles, threads);
  fputs("}\n", barriers);
  return 0;
}


static int idle_wait(application *a, unsigned wait_ms, const resources *baseline, unsigned round) {
  observation before, after;
  CYCLE(!stable_open(a, &before, 1, baseline));
  qaplet_drive_result drive = QAPLET_DRIVE_RESULT_INIT;
  uint64_t start = monotonic_ms();
  CYCLE(!step(a, wait_ms, &drive));
  uint64_t end = monotonic_ms();
  CYCLE(!stable_open(a, &after, 1, baseline));
  CYCLE(drive.reason == QAPLET_DRIVE_WAIT_TIMEOUT && !drive.progressed &&
        after.waits > before.waits && end - start + 10 >= wait_ms);
  barrier("wait", "idle", a, &after);
  fprintf(barriers, ",\"round\":%u,\"start_ms\":%" PRIu64 ",\"end_ms\":%" PRIu64
                    ",\"requested_ms\":%u,\"waits_before\":%" PRIu64
                    ",\"drive_reason\":%u,\"drive_progressed\":%u,\"drive_code\":%u}\n",
          round, start, end, wait_ms, before.waits, drive.reason, drive.progressed, drive.code);
  return 0;
}

static int soak(unsigned seconds, unsigned phase_ms, uint64_t *baseline) {
  application a = {0};
  CYCLE(!create(&a));
  qaplet_keepalive token = QAPLET_KEEPALIVE_INIT;
  CYCLE(!qaplet_keepalive_create(a.runtime, &token, NULL));
  for (unsigned i = 0; i < 3; ++i) CYCLE(!batch(&a, i, 1, NULL));
  observation o;
  CYCLE(!stable_open(&a, &o, 1, NULL));
  resources fixed = o.resource;
  barrier("open", "baseline", &a, &o);
  uint64_t start = monotonic_ms();
  fprintf(barriers, ",\"start_ms\":%" PRIu64 ",\"phase_ms\":%u,\"warmup_batches\":%u}\n",
          start, phase_ms, a.batches);
  CYCLE(!fflush(barriers));
  unsigned round = 0;
  do {
    static const char *const phases[] = {"idle", "load", "cancel"};
    ++round;
    for (unsigned phase = 0; phase < 3; ++phase) {
      uint64_t phase_start = monotonic_ms();
      unsigned previous = a.batches;
      progress("progress", phases[phase], &a, seconds, round, phase_start - start);
      if (!phase) {
        CYCLE(!idle_wait(&a, phase_ms, &fixed, round));
      } else {
        uint64_t phase_end = phase_start + phase_ms;
        do {
          uint64_t next = monotonic_ms() + mixed_batch_spacing_ms;
          if (next > phase_end) next = phase_end;
          unsigned kind = phase == 2 ? cancelled : a.batches % 2 ? normal : file_error;
          CYCLE(!batch(&a, kind, 1, &fixed));
          uint64_t after = monotonic_ms();
          if (after < next) {
            qaplet_drive_result drive = QAPLET_DRIVE_RESULT_INIT;
            CYCLE(!step(&a, next - after, &drive));
            CYCLE(drive.reason == QAPLET_DRIVE_WAIT_TIMEOUT && !drive.progressed);
          }
        } while (monotonic_ms() < phase_end);
      }
      CYCLE(!stable_open(&a, &o, 1, &fixed));
      barrier("phase", phases[phase], &a, &o);
      fprintf(barriers, ",\"round\":%u,\"start_ms\":%" PRIu64 ",\"end_ms\":%" PRIu64
                        ",\"batches\":%u}\n", round, phase_start, monotonic_ms(), a.batches - previous);
      CYCLE(!fflush(barriers));
    }
  } while (monotonic_ms() - start < (uint64_t)seconds * 1000);
  uint64_t end = monotonic_ms();
  CYCLE(!stable_open(&a, &o, 1, &fixed));
  barrier("open-end", "finish", &a, &o);
  fprintf(barriers, ",\"end_ms\":%" PRIu64 ",\"rounds\":%u,\"batches\":%u}\n", end, round, a.batches);
  CYCLE(!finish(&a, &token) && !close_destroy(&a));
  uint64_t handles, threads;
  CYCLE(!os_resources(&handles, &threads));
  if (handles > baseline[0]) report_handle_delta();
  CYCLE(handles <= baseline[0] && threads <= baseline[1]);
  fprintf(barriers, "{\"type\":\"destroyed\",\"handles\":%" PRIu64 ",\"threads\":%" PRIu64,
          handles, threads);
  identity_fields(barriers, &a);
  fputs("}\n", barriers);
  progress("final", "complete", &a, seconds, round, end - start);
  return 0;
}

static int integer(const char *text, unsigned *result) {
  char *end;
  unsigned long n = strtoul(text, &end, 10);
  CYCLE(*text && !*end && n <= 100000);
  *result = n;
  return 0;
}

int main(int argc, char **argv) {
  if (argc == 2 && !strcmp(argv[1], "--child")) {
    if (getchar() != EOF || ferror(stdin)) return 2;
    return puts("child") < 0;
  }
  CYCLE(argc == 7 && !strncmp(argv[1], "path=", 5) && !strncmp(argv[2], "path=", 5));
  fixture = argv[1] + 5;
  self = argv[2] + 5;
  loader = argv[3];
  bool only_lifecycle = !strcmp(argv[4], "lifecycle"), measure_soak = !strcmp(argv[4], "soak");
  CYCLE(only_lifecycle || measure_soak || !strcmp(argv[4], "mixed"));
  unsigned requested, phase_ms;
  CYCLE(!integer(argv[5], &requested) && requested && !integer(argv[6], &phase_ms));
  CYCLE(measure_soak ? !IsXnu() && phase_ms >= 100 && phase_ms <= 10000 : phase_ms == 0);
  CYCLE(!initialize_observer());

  progress_file = fopen("progress.ndjson", "wb");
  barriers = fopen("barriers.ndjson", "wb");
  struct stat output;
  CYCLE(progress_file && barriers && !fstat(STDOUT_FILENO, &output) && S_ISREG(output.st_mode) && !output.st_size);
  progress("ready", argv[4], NULL, requested, 0, 0);
  uint64_t start = monotonic_ms();
  for (unsigned i = 0; i < 3; ++i) CYCLE(!cycle(only_lifecycle ? simple : i, true, i + 1, NULL));
  uint32_t cache_error = warm_owner_event_cache();
  if (cache_error) {
    fprintf(stderr, "Node endurance Windows Event cache warmup failed native_error=%" PRIu32 "\n", cache_error);
    return 1;
  }
  uint64_t baseline[2];
  CYCLE(!os_resources(&baseline[0], &baseline[1]));
  capture_handle_baseline();
  const char *resource_source = IsWindows() ? "GetProcessHandleCount+Toolhelp32Threads" :
      IsLinux() ? "/proc/self/fd+/proc/self/task" : "XNU proc_info(PROC_PIDLISTFDS+PROC_PIDLISTTHREADIDS+PROC_PIDTASKINFO)";
  fprintf(barriers, "{\"type\":\"os-baseline\",\"source\":\"%s\",\"handles\":%" PRIu64 ",\"threads\":%" PRIu64,
          resource_source, baseline[0], baseline[1]);
  if (IsXnu()) identity_fields(barriers, NULL);
  darwin_resource_fields(baseline[0], baseline[1]);
  fputs("}\n", barriers);
  if (measure_soak) {
    CYCLE(!soak(requested, phase_ms, baseline));
  } else {
    for (unsigned i = 0; i < requested; ++i) {
      CYCLE(!cycle(only_lifecycle ? simple : i % 3, false, i + 1, baseline));
      if ((i + 1) % 100 == 0) {
        CYCLE(!fflush(barriers));
        progress("progress", argv[4], NULL, requested, i + 1, monotonic_ms() - start);
      }
    }
    progress("final", "complete", NULL, requested, requested, monotonic_ms() - start);
  }
  CYCLE(!fstat(STDOUT_FILENO, &output) && output.st_size == (off_t)stdout_writes * (sizeof("stdio\n") - 1));
  CYCLE(!fclose(barriers) && !fclose(progress_file));
  return 0;
}
#endif /* !QAPLET_DARWIN_OBSERVER_ONLY */
