/* SPDX-License-Identifier: MIT */
#ifndef QAPLET_RUNTIME_INTERNAL_H
#define QAPLET_RUNTIME_INTERNAL_H
#include "qaplet.h"
#include "quickjs.h"
#ifdef QAPLET_NODE_CRYPTO
#include "builtin_factory.h"
#endif
#if defined(QAPLET_M4_TLS) && defined(QAPLET_PSA_PROVIDER) && \
    defined(QAPLET_NODE_CRYPTO) && defined(QAPLET_TCP_M2)
#define QAPLET_NET_SOCKET 1
#endif
#include "node_execution.h"
#include <pthread.h>
#include <stdatomic.h>

typedef union qaplet_allocation qaplet_allocation;
typedef struct qaplet_rejection qaplet_rejection;
typedef struct qaplet_module qaplet_module;
typedef struct qaplet_module_alias qaplet_module_alias;
typedef struct qaplet_cjs_state qaplet_cjs_state;
typedef struct qaplet_package_snapshot qaplet_package_snapshot;
typedef struct qaplet_host_record qaplet_host_record;
typedef struct qaplet_process_pool qaplet_process_pool;
typedef struct qaplet_io_pool qaplet_io_pool;

typedef struct qaplet_work_pool qaplet_work_pool;
typedef struct qaplet_timer_slot qaplet_timer_slot;
typedef struct qaplet_node_timer_token qaplet_node_timer_token;
typedef struct { uint64_t generation; int active; } qaplet_keepalive_slot;
typedef struct { qaplet_notify_function function; void *userdata; } qaplet_notification;
extern _Thread_local unsigned qaplet_in_notify;
typedef struct {
  uint64_t started_ns, deadline_ns, dispatch_limit;
} qaplet_execution_budget;
enum { QAPLET_NODE_CLI_STDIO = 1u << 3 };
struct qaplet_runtime {
  pthread_t owner;
  /* Central first-cause publication, read by the non-JS engine guard. Never reset.
   * This is not a completed owner phase or a native retirement barrier. */
  atomic_uint published_core_reason;
  pthread_mutex_t mutex;
  pthread_cond_t native_condition;
  uint64_t native_retained;
  qaplet_work_pool *work_pool;
  qaplet_work_snapshot work_snapshot;
  uint64_t operations_current, operations_peak, operation_data_current, operation_data_peak;
  qaplet_io_pool *io_pool;
#ifdef QAPLET_NET_SOCKET
  struct qaplet_net_socket *net_sockets;
  unsigned char *net_read_scratch;
  uint32_t net_bulk_users;
  uint32_t net_last_id;
  int net_sampled, net_backend, net_epoll_plus_one;
#endif
  void *js_processes, *js_io_endpoints, *js_io_tasks;
  int bridge_active;
  int (*process_js_deliver)(qaplet_runtime *, const qaplet_process *);
  int (*io_js_deliver)(qaplet_runtime *, const qaplet_io_operation *);
  void (*io_js_closed)(qaplet_runtime *, const qaplet_io_endpoint *);
  uint64_t io_js_control_ready,io_js_control_refs,io_js_control_handoffs;
  int (*io_js_control_deliver)(qaplet_runtime *);
  int (*io_js_endpoint_retained)(qaplet_runtime *,const qaplet_io_endpoint *);
  int (*tty_js_deliver)(qaplet_runtime *,const qaplet_io_endpoint *,const qaplet_tty_status *,int);
  qaplet_notify_function notify_function;
  void *notify_userdata;
  uint64_t notify_inflight, notify_inflight_peak;
  int driver_active, m2_enabled;
  int node_enabled;
  /* Owner-side successful process.exit; independent of the core first cause. */
  unsigned node_exit_requested;
  unsigned node_failure_exit_code_set;
  qaplet_application_reason node_natural_reason;
  JSValue node_exit_hooks;
  double node_default_max_listeners;
  void *node_abort_state;
  JSValue node_abort_service;
  void *node_checkpoints;
  JSValue node_timers_value;
  qaplet_node_timer_token *node_timer_payloads;
  qaplet_node_execution_state node_execution;
  JSValue node_performance_exports;
  JSAtom node_performance_brand;
  qaplet_m3_snapshot node;
  qaplet_node_resource_limits node_resource_limits;
  qaplet_node_resource_snapshot node_resources;
  JSValue node_buffer_exports, node_buffer_arraybuffer, node_buffer_stream;
  JSValue node_stream_value, node_stream_service;
  JSValue node_readline_value;
  JSValue node_stream_stdio, node_child_process_value;
  int node_buffer_initialized;
  void *node_files_state;
  JSValue node_files_value;
  int node_os_file_error;
  uint64_t node_files_current,node_files_peak;
  /* Factory input exists only during synchronous initialization. */
  const qaplet_m3_config *node_factory;
  /* CLI marker plus one bit per temporarily nonblocking standard stream. */
  unsigned node_cli_stdio;
  qaplet_string *node_env;
  qaplet_string node_host, node_launcher;
  uint64_t node_pause_ns;
  uint32_t node_primary_error_domain;
  qaplet_timer_slot *timers;
  size_t timer_storage_size;
  uint64_t timer_count, timer_peak, timer_sequence;
  int timer_callback_active;
  qaplet_m2_limits m2_limits;
  qaplet_native_state native_state;
  qaplet_code cleanup_reason;
  uint64_t runtime_id, clock_last_ns;
  qaplet_keepalive_slot *keepalives;
  size_t keepalive_storage_size;
  int wake_fd[2], wake_pending, loop_closed;
  uint64_t native_handles, native_handles_peak, reactor_registrations, reactor_registrations_peak;
  /* Reserved capacity participates in admission, never actual HANDLE metrics. */
  uint64_t native_uncertain_handles, native_reserved_handles;
  /* Shared auxiliary-thread capacity, including physical exit and requested
   * stacks. Process and future stdio helpers use this same instance ledger. */
  uint64_t helper_threads, helper_stack_bytes, helper_threads_peak, helper_stack_bytes_peak;
  uint64_t io_endpoints_peak, io_operations_peak, io_data_bytes_peak;
  qaplet_process_pool *process_pool;
  qaplet_process_snapshot process_snapshot;
  uint64_t keepalive_tokens, keepalive_tokens_peak, wake_requests, wake_signals, wait_calls;
  int control_error, cleanup_error, primary_error;
  uint32_t process_cleanup_error_domain;
  JSRuntime *engine;
  JSContext *context;
  qaplet_allocation *engine_allocations;
  qaplet_snapshot snapshot;
  qaplet_result result;
  unsigned char *result_data;
  JSValue string_char_code_at;
  JSValue typed_array_byte_length;
  JSClassID uint8_array_class, array_buffer_class, node_os_error_class;
  JSAtom diagnostic_message_atom;
  char safe_diagnostic[1024];
  size_t safe_diagnostic_length;
  int has_safe_diagnostic, safe_diagnostic_truncated;
  int has_result;
  JSValue entry_promise;
  qaplet_code execution_code;
  qaplet_rejection *rejections;
  char *initial_cwd;
  qaplet_string *initial_argv;
  size_t initial_argc;
  qaplet_module *modules, *active_module;
  qaplet_module_alias *module_aliases;
  qaplet_cjs_state *cjs;
  const struct qaplet_module_provider *module_provider;
  qaplet_package_snapshot *node_packages;
  uint64_t node_package_count,node_package_bytes;
  qaplet_node_module_snapshot node_module_snapshot;
  JSValue node_module_url_service;
  uint64_t node_module_alias_count,node_module_alias_bytes;
  /* POD query mirrors: never dereference the owner-only CJS state in queries. */
  uint64_t cjs_resolver_entries,cjs_resolver_entries_peak;
  uint64_t cjs_resolver_bytes,cjs_resolver_bytes_peak;
  JSValue node_url_can_parse_service;
#ifdef QAPLET_NODE_CRYPTO
  builtin_slot node_crypto;
#ifdef QAPLET_M4_TLS
  builtin_slot network_slots[6];
  struct temporary_directory *temporary_directories;
#endif
#ifdef QAPLET_INSTALLER
  builtin_slot installer[3];
  int archive_busy;
#endif
#endif
  JSValue node_module_value, node_events_value, node_process_value, node_os_value, node_warning_printer, node_os_error_proto, node_path_value, node_url_value;
  void *node_process_state;
  uint64_t node_view_env_pairs,node_view_env_bytes,node_view_cwd_bytes,node_view_drive_paths;
  int node_os_release_queried;int32_t node_os_release_status;
  JSValue module_exception;
  qaplet_code module_exception_code;
  int module_execution;
  uint64_t execution_deadline_ns;
  uint64_t execution_timeout_ms;
  uint64_t execution_dispatch_limit;
  int execution_active;
  qaplet_host_record *host_modules;
  uint64_t host_call_serial, host_active_call;
  JSValue host_return;
  int host_return_set, host_registration_locked;
  JSValue event_handler;
  unsigned char *event_slots;
  size_t event_stride, event_storage_size, event_head;
  int event_handler_ready, event_accepting;
  unsigned ready_cursor, completion_cursor;
  void *node_emitters;
  void *node_warnings, *node_warnings_tail, *node_warning_delivery;
  /* Owner-only scope for typed native guard failures in the captured loader
   * URL service. Public user-URL/file helper errors keep their normal path. */
  unsigned node_module_url_active;
  unsigned node_format_warning_failed;
  JSValue node_util_value;
  /* One coalescing bit per qaplet_signal, guarded by the acceptance mutex. */
  unsigned node_pending_signals;
  qaplet_signal node_last_signal;
  JSAtom node_events_atom, node_signal_atoms[2];
  uint32_t node_os_file_windows_error;
  int32_t node_os_file_ntstatus;
};
qaplet_code qaplet_check_structure(const void *, size_t);
/* Work and I/O share one count/data reservation. Acceptance mutex required.
 * Physical use and pending owner handoff both precede retirement. */
qaplet_code qaplet_operation_reserve_locked(qaplet_runtime *, size_t);
void qaplet_operation_retire_locked(qaplet_runtime *, size_t);
/* Queued IO owns data before it acquires an execution slot. */
qaplet_code qaplet_operation_data_reserve_locked(qaplet_runtime *, size_t);
void qaplet_operation_data_retire_locked(qaplet_runtime *, size_t);
/* Acceptance mutex held after publication; factory setup is unpublished.
 * A failed close cannot return possibly still-owned native-handle capacity. */
int qaplet_native_handles_room_locked(const qaplet_runtime *,uint64_t needed);
qaplet_code qaplet_check_diagnostic(qaplet_diagnostic *);
qaplet_code qaplet_report(qaplet_diagnostic *, qaplet_code);
qaplet_code qaplet_owner(qaplet_runtime *);
/* Only resource entry points accept the bridge scope. Driver/lifecycle entry
 * points keep qaplet_owner, and HostNotify may never inherit this scope. */
qaplet_code qaplet_resource_owner(qaplet_runtime *);
JSModuleDef *qaplet_process_load(qaplet_runtime *);
JSModuleDef *qaplet_stdio_load(qaplet_runtime *);
void qaplet_js_async_checkpoint(qaplet_runtime *);
void qaplet_js_async_shutdown(qaplet_runtime *);
JSValue qaplet_node_child_process_value(qaplet_runtime *);
JSModuleDef *qaplet_node_child_process_load(qaplet_runtime *);
qaplet_code qaplet_node_child_process_init(qaplet_runtime *);
int64_t qaplet_process_pid(qaplet_runtime *,const qaplet_process *);
/* Private node_spawn input only. The public C API rejects this bit. */
enum { QAPLET_NODE_PROCESS_GROUP = 1u << 1 };
qaplet_code qaplet_process_preflight_node(qaplet_runtime *,const qaplet_process_options *);
qaplet_code qaplet_process_spawn_node(qaplet_runtime *,const qaplet_process_options *,const char *,qaplet_process *,qaplet_process_status *);
qaplet_code qaplet_process_signal(qaplet_runtime *,const qaplet_process *,int,qaplet_process_status *);
qaplet_code qaplet_process_group_grace(qaplet_runtime *,const qaplet_process *,int);
int qaplet_process_node_signal(qaplet_runtime *,const qaplet_process *,const char **);
void qaplet_js_io_checkpoint(qaplet_runtime *);
/* Owner-only POD observation through public IO status, never under mutex. */
void qaplet_js_io_poll(qaplet_runtime *);
void qaplet_js_io_shutdown(qaplet_runtime *);
void qaplet_process_js_checkpoint(qaplet_runtime *);
qaplet_code qaplet_create_internal(const qaplet_config *, const qaplet_m2_config *, qaplet_runtime **, qaplet_diagnostic *, qaplet_m2_diagnostic *);
qaplet_code qaplet_node_init(qaplet_runtime *);
void qaplet_node_dispose(qaplet_runtime *);
const char *qaplet_node_builtin(const char *,size_t,int *);
qaplet_code qaplet_node_register_builtins(qaplet_runtime *);
JSModuleDef *qaplet_node_builtin_load(qaplet_runtime *,const char *);
JSValue qaplet_node_builtin_value(qaplet_runtime *,const char *);
int qaplet_node_builtin_set_export(JSContext *,JSModuleDef *,JSValueConst,const char *);
int qaplet_node_builtin_set_default(JSContext *,JSModuleDef *,JSValue);
JSValue qaplet_node_sync_builtin_exports(JSContext *,JSValueConst,int,JSValueConst *);
/* Owner only. Application finalization retires managed native work without
 * changing the independent core lifecycle or discarding physical ownership. */
void qaplet_application_shutdown(qaplet_runtime *);
qaplet_code qaplet_application_finish(qaplet_runtime *, qaplet_progress *,
                                      qaplet_diagnostic *, qaplet_application_reason,
                                      qaplet_drive_reason *);
qaplet_code qaplet_m2_configure(const qaplet_m2_config *, const qaplet_limits *, qaplet_m2_limits *);
void qaplet_driver_set(qaplet_runtime *, int);
qaplet_code qaplet_loop_init(qaplet_runtime *);
void qaplet_loop_shutdown(qaplet_runtime *);
qaplet_code qaplet_process_init(qaplet_runtime *);
void qaplet_process_shutdown(qaplet_runtime *);
void qaplet_process_close(qaplet_runtime *);
/* Owner only, no JS. Called before waiting and after every native wake. */
void qaplet_process_collect(qaplet_runtime *);
unsigned qaplet_process_handoff(qaplet_runtime *, uint64_t);
int qaplet_process_referenced_locked(qaplet_runtime *);
int qaplet_process_pending_locked(qaplet_runtime *);
/* Requires mutex. Never invokes JS. A wake fault cannot undo accepted state. */
void qaplet_wake_locked(qaplet_runtime *);
/* Reserve under the publication lock, dispatch after unlocking. Every returned
 * lease must be dispatched, including when close overlaps publication. No heap. */
qaplet_notification qaplet_notify_prepare_locked(qaplet_runtime *);
void qaplet_notify_dispatch(qaplet_runtime *, qaplet_notification);
void qaplet_control_failure_locked(qaplet_runtime *, int);
/* Requires mutex; monotonic failures/backwards time permanently latch failure. */
int qaplet_clock_locked(qaplet_runtime *, uint64_t *);
/* Providers retain before publishing accepted native work and release only
 * after physical exit/join and all resource data retirement. Releasing a
 * logical result is not sufficient. No provider may retain after close. */
qaplet_code qaplet_native_retain(qaplet_runtime *);
void qaplet_native_release(qaplet_runtime *);
typedef struct {
  void (*execute)(qaplet_work_context *, qaplet_runtime *, void *);
  int (*result)(qaplet_runtime *, void *, JSValueConst, JSValue *);
  void (*discard)(qaplet_runtime *, void *);
} qaplet_native_work;
typedef struct {
  const qaplet_native_work *provider;
  const void *key,*bytes;
  size_t length;
  const char *path;
  size_t path_length;
  void *retained_data;
} qaplet_native_work_input;
/* Copies the request and its optional variable data before publication.
 * With no bytes to copy, retained_data may borrow an already charged record
 * owned by the provider until discard.
 * Delivery and discard run on the owner, after physical execution ends. */
qaplet_code qaplet_native_work_submit(qaplet_runtime *, const qaplet_native_work_input *,
                                     const void *, size_t, JSValueConst callback,
                                     JSValueConst owner_data, uint64_t *id);
qaplet_code qaplet_native_work_prepare(qaplet_runtime *);
void qaplet_native_work_cancel(qaplet_runtime *, uint64_t id);
void qaplet_work_shutdown(qaplet_runtime *);
void qaplet_work_close(qaplet_runtime *);
/* Acceptance mutex held. Reap only exited threads; join proves physical exit. */
void qaplet_work_reap_locked(qaplet_runtime *);
unsigned qaplet_work_handoff(qaplet_runtime *, uint64_t);
int qaplet_work_ready_locked(qaplet_runtime *);
int qaplet_work_referenced_locked(qaplet_runtime *);
void qaplet_work_checkpoint(qaplet_runtime *);
JSModuleDef *qaplet_work_load(qaplet_runtime *);
/* Internal ready-work drive; caller holds the whole-call owner guard. */
typedef enum {
  QAPLET_PUMP_MANUAL, QAPLET_PUMP_AUTOMATIC, QAPLET_PUMP_ENTRY,
  QAPLET_PUMP_CHECKPOINT
} qaplet_pump_mode;
qaplet_code qaplet_pump_ready(qaplet_runtime *, qaplet_progress *, qaplet_diagnostic *, qaplet_pump_mode, uint64_t *);
int qaplet_loop_referenced_locked(qaplet_runtime *);
/* CLI-only automatic drive, returning at entry completion before a new ledger. */
qaplet_code qaplet_drive_entry(qaplet_runtime *, qaplet_drive_result *, qaplet_diagnostic *);
qaplet_code qaplet_timers_init(qaplet_runtime *);
void qaplet_timers_dispose(qaplet_runtime *);
int qaplet_timers_pending(qaplet_runtime *, int immediate, uint64_t cutoff);
/* Requires acceptance mutex. No JS; deadline includes unref if loop is alive. */
int qaplet_timers_ref_locked(qaplet_runtime *);
int qaplet_timers_deadline_locked(qaplet_runtime *, uint64_t *);
qaplet_code qaplet_timers_deliver(qaplet_runtime *, unsigned *, int immediate, uint64_t cutoff);
qaplet_lifecycle qaplet_get_lifecycle(qaplet_runtime *);
qaplet_code qaplet_store_scalar(qaplet_runtime *, JSValueConst);
qaplet_code qaplet_copy_js_value(qaplet_runtime *, JSValueConst, qaplet_result *, unsigned char **);
qaplet_code qaplet_js_string_size(qaplet_runtime *, JSValueConst, size_t *);
int qaplet_utf8_valid(const char *, size_t);
qaplet_code qaplet_values_init(qaplet_runtime *);
void qaplet_values_reset(qaplet_runtime *);
void qaplet_values_dispose(qaplet_runtime *);
void qaplet_capture_exception(qaplet_runtime *, JSValueConst);
qaplet_code qaplet_report_result(qaplet_runtime *, qaplet_diagnostic *, qaplet_code);
qaplet_code qaplet_execution_checkpoint(qaplet_runtime *, qaplet_progress *, unsigned);
void qaplet_execution_init(qaplet_runtime *);
void qaplet_execution_dispose(qaplet_runtime *);
qaplet_code qaplet_modules_init(qaplet_runtime *, const qaplet_config *);
qaplet_code qaplet_check_runtime_config(const qaplet_config *);
void qaplet_runtime_snapshot_dispose(qaplet_runtime *);
void *qaplet_native_alloc(qaplet_runtime *, size_t);
/* Caller holds mutex; same actual-calloc failure/first-cause semantics. */
void *qaplet_native_alloc_locked(qaplet_runtime *, size_t);
void qaplet_native_free(qaplet_runtime *, void *, size_t);
qaplet_code qaplet_modules_register_host(qaplet_runtime *, const char *);
JSModuleDef *qaplet_host_load(qaplet_runtime *, const char *);
JSModuleDef *qaplet_events_load(qaplet_runtime *);
JSModuleDef *qaplet_runtime_load(qaplet_runtime *);
JSModuleDef *qaplet_timers_load(qaplet_runtime *);
qaplet_code qaplet_events_init(qaplet_runtime *);
void qaplet_events_dispose(qaplet_runtime *);
int qaplet_events_pending(qaplet_runtime *);
qaplet_code qaplet_events_deliver(qaplet_runtime *, unsigned *);
qaplet_code qaplet_events_check_limits(const qaplet_limits *);
void qaplet_host_dispose(qaplet_runtime *);
void qaplet_modules_dispose(qaplet_runtime *);
void qaplet_modules_complete(qaplet_runtime *);
qaplet_code qaplet_module_exception_code(qaplet_runtime *, JSValueConst);
qaplet_code qaplet_eval_filename(qaplet_runtime *, const char *, size_t, const char *, const qaplet_execution_options *, const qaplet_execution_budget *, qaplet_progress *, qaplet_diagnostic *);
/* The caller owns the Runtime and has completed call preflight. */
qaplet_code qaplet_check_execution_options(const qaplet_runtime *, const qaplet_execution_options *);
/* Prepare before native input/registry mutation; begin commits that same budget. */
qaplet_code qaplet_execution_prepare(qaplet_runtime *, const qaplet_execution_options *, qaplet_execution_budget *);
qaplet_code qaplet_execution_begin(qaplet_runtime *, const qaplet_execution_budget *);
qaplet_code qaplet_execution_check(qaplet_runtime *);
/* Remaining time before an execution deadline can expire during a native wait.
 * Requires the Runtime mutex and a validated monotonic sample. */
uint64_t qaplet_execution_wait_locked(const qaplet_runtime *, uint64_t now);
/* Owner-only; borrows an obtained exception, checking Core before application/error state. */
void qaplet_execution_capture_callback_exception(qaplet_runtime *, JSValueConst);
void qaplet_execution_uncaught(qaplet_runtime *, JSValueConst, int from_promise);
void qaplet_execution_entry_rejection(qaplet_runtime *);
void qaplet_execution_rejection(qaplet_runtime *,int late,uint64_t cutoff);
qaplet_code qaplet_execution_dispatch(qaplet_runtime *);
/* Same check/claim as dispatch, while holding the acceptance mutex. */
qaplet_code qaplet_execution_dispatch_locked(qaplet_runtime *);
/* Shared first-cause latch. The Runtime mutex must already be held. */
void qaplet_record_termination_locked(qaplet_runtime *, qaplet_code);
#endif
