/* SPDX-License-Identifier: MIT */
#include "runtime_internal.h"
#include "node_abort.h"
#include "node_files.h"
#include "node_events.h"
#include "node_process.h"
#include "node_warnings.h"
#include "node_checkpoints.h"
#include "io_internal.h"
#ifdef QAPLET_NET_SOCKET
#include "net_socket.h"
#endif
#include <inttypes.h>
#include <stdio.h>
#include <stdlib.h>
#include <time.h>

void qaplet_record_termination_locked(qaplet_runtime *runtime, qaplet_code code) {
  if (runtime->snapshot.lifecycle == QAPLET_CLOSED || runtime->snapshot.termination_reason) return;
  runtime->snapshot.termination_reason = code;
  if (code == QAPLET_CONTROL_FAILURE) runtime->primary_error = runtime->control_error;
  runtime->snapshot.lifecycle = code == QAPLET_EXECUTION_STOPPED ? QAPLET_STOP_REQUESTED : QAPLET_FAILED;
  /* All fatal/stop paths publish here under the mutex. The engine guard needs
   * only this irrevocable fact, not a fresh clock sample for every intrinsic. */
  atomic_store_explicit(&runtime->published_core_reason,code,memory_order_release);
}

qaplet_code qaplet_request_stop(qaplet_runtime *runtime, qaplet_diagnostic *diagnostic) {
  qaplet_code code = qaplet_check_diagnostic(diagnostic);
  if (code) return code;
  if (!runtime) return qaplet_report(diagnostic, QAPLET_INVALID_ARGUMENT);
  pthread_mutex_lock(&runtime->mutex);
  if (runtime->snapshot.lifecycle == QAPLET_OPEN)
    qaplet_record_termination_locked(runtime, QAPLET_EXECUTION_STOPPED);
  qaplet_wake_locked(runtime);
  qaplet_notification notification = qaplet_notify_prepare_locked(runtime);
  pthread_mutex_unlock(&runtime->mutex);
  qaplet_notify_dispatch(runtime, notification);
  return qaplet_report(diagnostic, QAPLET_OK);
}

static int monotonic_ns(uint64_t *output) {
  struct timespec now;
  if (clock_gettime(CLOCK_MONOTONIC, &now) || now.tv_sec < 0 ||
      (uint64_t)now.tv_sec > (UINT64_MAX - (uint64_t)now.tv_nsec) / 1000000000)
    return 0;
  *output = (uint64_t)now.tv_sec * 1000000000 + (uint64_t)now.tv_nsec;
  return 1;
}

qaplet_code qaplet_check_execution_options(const qaplet_runtime *runtime,
                                          const qaplet_execution_options *options) {
  if (!options) return QAPLET_OK;
  qaplet_code code = qaplet_check_structure(options, sizeof(*options));
  if (code) return code;
  if (options->flags || options->reserved[0] || options->reserved[1] ||
      options->reserved[2] || options->reserved[3] || options->timeout_ms > UINT64_MAX / 1000000)
    return QAPLET_INVALID_ARGUMENT;
  if (runtime && (options->timeout_ms > runtime->snapshot.limits.execution_timeout_ms ||
                  options->max_dispatches > runtime->snapshot.limits.execution_dispatches))
    return QAPLET_INVALID_ARGUMENT;
  return QAPLET_OK;
}

qaplet_code qaplet_execution_prepare(qaplet_runtime *runtime, const qaplet_execution_options *options,
                                     qaplet_execution_budget *budget) {
  qaplet_code code = qaplet_check_execution_options(runtime, options);
  if (code) return code;
  uint64_t timeout = options && options->timeout_ms ? options->timeout_ms : runtime->snapshot.limits.execution_timeout_ms;
  uint64_t now, duration = timeout * 1000000;
  if (runtime->m2_enabled) {
    pthread_mutex_lock(&runtime->mutex);
    int valid = qaplet_clock_locked(runtime, &now);
    pthread_mutex_unlock(&runtime->mutex);
    if (!valid) return QAPLET_CONTROL_FAILURE;
  } else if (!monotonic_ns(&now)) return QAPLET_BAD_STATE;
  if (duration > UINT64_MAX - now) return QAPLET_INVALID_ARGUMENT;
  budget->started_ns = now;
  budget->deadline_ns = now + duration;
  budget->dispatch_limit = options && options->max_dispatches ? options->max_dispatches :
      runtime->snapshot.limits.execution_dispatches;
  return QAPLET_OK;
}

qaplet_code qaplet_execution_begin(qaplet_runtime *runtime, const qaplet_execution_budget *budget) {
  pthread_mutex_lock(&runtime->mutex);
  if (runtime->snapshot.lifecycle != QAPLET_OPEN) {
    pthread_mutex_unlock(&runtime->mutex);
    return QAPLET_BAD_STATE;
  }
  runtime->execution_deadline_ns = budget->deadline_ns;
  runtime->execution_timeout_ms = (budget->deadline_ns - budget->started_ns) / 1000000;
  runtime->node_pause_ns=0;
  runtime->execution_dispatch_limit = budget->dispatch_limit;
  runtime->snapshot.execution_dispatches = 0;
  runtime->execution_active = 1;
  runtime->host_registration_locked = 1;
  runtime->snapshot.phase = QAPLET_PHASE_RUNNING;
  runtime->has_result = 0;
  runtime->execution_code = QAPLET_OK;
  pthread_mutex_unlock(&runtime->mutex);
  qaplet_values_reset(runtime);
  return QAPLET_OK;
}

static int application_deadline_running(const qaplet_runtime *runtime) {
  return runtime->node_enabled && runtime->node.application == QAPLET_APP_RUNNING &&
         runtime->node_execution.total_timeout_ms;
}

uint64_t qaplet_execution_wait_locked(const qaplet_runtime *runtime, uint64_t now) {
  if (runtime->node_enabled) {
    if (!application_deadline_running(runtime)) return UINT64_MAX;
    uint64_t elapsed = now - runtime->node_execution.application_started_ns;
    uint64_t limit = runtime->node_execution.total_timeout_ms * UINT64_C(1000000);
    return elapsed >= limit ? 0 : limit - elapsed;
  }
  if (!runtime->execution_active) return UINT64_MAX;
  return now >= runtime->execution_deadline_ns ? 0 : runtime->execution_deadline_ns - now;
}

static qaplet_code execution_check_locked(qaplet_runtime *runtime) {
  uint64_t now;
  if (!runtime->snapshot.termination_reason && !runtime->node_exit_requested &&
      (runtime->execution_active || application_deadline_running(runtime))) {
    /* Clock failure cannot permit unbounded execution. It is an independent
     * control failure, never inferred from an engine exception. */
    if (runtime->m2_enabled ? !qaplet_clock_locked(runtime, &now) : !monotonic_ns(&now))
      qaplet_record_termination_locked(runtime, runtime->m2_enabled ? QAPLET_CONTROL_FAILURE : QAPLET_BAD_STATE);
    else if (!qaplet_execution_wait_locked(runtime, now) ||
             (runtime->node_enabled && runtime->execution_active && !runtime->node_pause_ns &&
              now >= runtime->execution_deadline_ns))
      qaplet_record_termination_locked(runtime, QAPLET_DEADLINE_EXCEEDED);
  }
  return runtime->snapshot.termination_reason;
}

qaplet_code qaplet_execution_check(qaplet_runtime *runtime) {
  pthread_mutex_lock(&runtime->mutex);
  qaplet_code code = execution_check_locked(runtime);
  pthread_mutex_unlock(&runtime->mutex);
  return code;
}

static void record_exception(qaplet_runtime *runtime, JSValueConst exception) {
  if (!qaplet_execution_check(runtime) && !runtime->node_exit_requested && !runtime->execution_code) {
    qaplet_capture_exception(runtime, exception);
    runtime->execution_code = qaplet_module_exception_code(runtime, exception);
  }
}

void qaplet_execution_uncaught(qaplet_runtime *runtime, JSValueConst exception, int from_promise) {
  if (!runtime->node_enabled) {
    record_exception(runtime, exception);
    return;
  }
  if (qaplet_execution_check(runtime) || runtime->node_exit_requested || runtime->execution_code) return;
  JSContext *context = runtime->context;
  JSValue result = qaplet_node_process_uncaught(runtime, exception, from_promise);
  int listener_threw = JS_IsException(result);
  JSValue failure = listener_threw ? JS_GetException(context) : JS_DupValue(context, exception);
  if (!JS_IsUndefined(result) && !qaplet_execution_check(runtime) && !runtime->node_exit_requested) {
    int32_t exit_code = 7; /* The fatal exception hook itself threw. */
    if (!listener_threw) JS_ToInt32(context, &exit_code, result);
    record_exception(runtime, failure);
    pthread_mutex_lock(&runtime->mutex);
    if (!runtime->snapshot.termination_reason) {
      runtime->node.exit_code = exit_code;
      runtime->node_failure_exit_code_set = 1;
    }
    pthread_mutex_unlock(&runtime->mutex);
  }
  JS_FreeValue(context, failure);
  JS_FreeValue(context, result);
}

void qaplet_execution_capture_callback_exception(qaplet_runtime *runtime, JSValueConst exception) {
  qaplet_execution_uncaught(runtime, exception, 0);
}

void qaplet_execution_entry_rejection(qaplet_runtime *r) {
  JSContext *context = r->context;
  JSValue reason = JS_PromiseResult(context, r->entry_promise);
  JS_IgnoreNodeRejection(context, r->entry_promise);
  qaplet_modules_complete(r);
  JS_FreeValue(context, r->entry_promise);
  r->entry_promise = JS_UNDEFINED;
  qaplet_execution_uncaught(r, reason, 1);
  JS_FreeValue(context, reason);
}

void qaplet_execution_rejection(qaplet_runtime *r, int late, uint64_t cutoff) {
  JSContext *context = r->context;
  JSValue promise, reason;
  uint64_t sequence;
  JS_TakeNodeRejection(context, late, cutoff, &promise, &reason, &sequence);
  JSValue result = qaplet_node_process_rejection(r, promise, reason, sequence, late);
  if (JS_IsException(result)) {
    JSValue exception = JS_GetException(context);
    if (!late) JS_DiscardNodeRejectionBatch(context);
    qaplet_execution_capture_callback_exception(r, exception);
    JS_FreeValue(context, exception);
  } else if (!qaplet_execution_check(r) && !r->node_exit_requested) {
    if (late && !JS_IsUndefined(result)) {
      char message[96];
      snprintf(message, sizeof(message), "Promise rejection was handled asynchronously (rejection id: %" PRIu64 ")",
               sequence);
      /* Warning transport is subject to the existing bounded warning/IO
       * admission. Refusing an advisory warning is recoverable. */
      qaplet_node_warning(r, result, "PromiseRejectionHandledWarning", message);
    } else if (!late && !JS_ToBool(context, result)) {
      int error_like = JS_NodeRejectionErrorLike(reason);
      JSValue exception = error_like ? JS_DupValue(context, reason) :
                          qaplet_node_process_wrap_rejection(r, reason);
      if (JS_IsException(exception)) {
        exception = JS_GetException(context);
        qaplet_execution_capture_callback_exception(r, exception);
      } else qaplet_execution_uncaught(r, exception, 1);
      JS_FreeValue(context, exception);
    }
  }
  JS_FreeValue(context, result);
  JS_FreeValue(context, promise);
  JS_FreeValue(context, reason);
}

static void finish_signal_locked(qaplet_runtime *runtime, qaplet_signal signal) {
  runtime->node_pending_signals &= ~signal;
  runtime->event_accepting = 0;
  runtime->node_exit_requested = 1;
  runtime->node.application = QAPLET_APP_FINISHED;
  runtime->node.application_reason = signal == QAPLET_SIGNAL_SIGINT ? QAPLET_APP_REASON_SIGINT : QAPLET_APP_REASON_SIGTERM;
  runtime->node.exit_code = signal == QAPLET_SIGNAL_SIGINT ? 130 : 143;
}

static int interrupt_handler(JSRuntime *engine, void *opaque) {
  qaplet_runtime *runtime=opaque;
  int application_signal=0;
  pthread_mutex_lock(&runtime->mutex);
  if(runtime->node_pending_signals && !runtime->snapshot.termination_reason &&
     !runtime->execution_code && runtime->event_accepting && runtime->node.application==QAPLET_APP_RUNNING){
    /* Only the owner reads the private listener lists. A subscribed signal
     * stays pending for an ordinary callback boundary and its checkpoint.
     * Default termination may unwind the engine here without invoking JS. */
    unsigned pending=runtime->node_pending_signals;
    if((pending&QAPLET_SIGNAL_SIGINT) && qaplet_node_signal_listening(runtime,QAPLET_SIGNAL_SIGINT)==0)
      application_signal=QAPLET_SIGNAL_SIGINT;
    else if((pending&QAPLET_SIGNAL_SIGTERM) && qaplet_node_signal_listening(runtime,QAPLET_SIGNAL_SIGTERM)==0)
      application_signal=QAPLET_SIGNAL_SIGTERM;
    if(application_signal)finish_signal_locked(runtime,application_signal);
  }
  qaplet_code code=execution_check_locked(runtime);
  pthread_mutex_unlock(&runtime->mutex);
  /* The locked engine checks the lifetime latch immediately after this poll. */
  if(application_signal)JS_RequestTermination(engine,JS_TERMINATION_APPLICATION);
  return code!=QAPLET_OK;
}
static JSTerminationReason termination_handler(JSRuntime *engine,void *opaque){
  (void)engine;
  qaplet_runtime *runtime=opaque;
  return atomic_load_explicit(&runtime->published_core_reason,memory_order_acquire) ? JS_TERMINATION_CORE : JS_TERMINATION_NONE;
}

/* Claim exactly one ready job/event before invoking it. Exact-quota completion
 * is allowed; only trying to schedule further work exhausts the budget. */
qaplet_code qaplet_execution_dispatch(qaplet_runtime *runtime) {
  pthread_mutex_lock(&runtime->mutex);
  qaplet_code code = qaplet_execution_dispatch_locked(runtime);
  pthread_mutex_unlock(&runtime->mutex);
  return code;
}

qaplet_code qaplet_execution_dispatch_locked(qaplet_runtime *runtime) {
  qaplet_code code = execution_check_locked(runtime);
  if (code) return code;
  if (runtime->snapshot.execution_dispatches >= runtime->execution_dispatch_limit)
    qaplet_record_termination_locked(runtime, QAPLET_DISPATCH_LIMIT);
  else ++runtime->snapshot.execution_dispatches;
  code = runtime->snapshot.termination_reason;
  return code;
}

struct qaplet_rejection {
  JSValue promise, reason;
  qaplet_rejection *next;
};

static void release_rejection(qaplet_runtime *runtime, qaplet_rejection *entry) {
  JS_FreeValue(runtime->context, entry->promise);
  JS_FreeValue(runtime->context, entry->reason);
  qaplet_native_free(runtime, entry, sizeof(*entry));
}

static void clear_rejections(qaplet_runtime *runtime) {
  while (runtime->rejections) {
    qaplet_rejection *entry = runtime->rejections;
    runtime->rejections = entry->next;
    release_rejection(runtime, entry);
  }
}

/* The engine borrows both values. This callback never calls application JS. */
static void rejection_tracker(JSContext *context, JSValueConst promise,
                              JSValueConst reason, JS_BOOL handled, void *opaque) {
  qaplet_runtime *runtime = opaque;
  /* Node candidates already own their links and reasons inside engine heap.
   * Reject/handle notifications must not allocate native bookkeeping after a
   * recoverable native quota refusal. Legacy keeps its original record path. */
  if(runtime->node_enabled)return;
  qaplet_rejection **slot = &runtime->rejections;
  while (*slot && !JS_SameValue(context, (*slot)->promise, promise)) slot = &(*slot)->next;
  if (handled) {
    if (*slot) {
      qaplet_rejection *entry = *slot;
      *slot = entry->next;
      release_rejection(runtime, entry);
    }
    return;
  }
  if (*slot) return;
  qaplet_rejection *entry = qaplet_native_alloc(runtime, sizeof(*entry));
  if (!entry) return;
  entry->promise = JS_DupValue(context, promise);
  entry->reason = JS_DupValue(context, reason);
  entry->next = NULL;
  *slot = entry;
}

void qaplet_execution_init(qaplet_runtime *runtime) {
  runtime->entry_promise = JS_UNDEFINED;
  JS_SetHostPromiseRejectionTracker(runtime->engine, rejection_tracker, runtime);
  JS_SetInterruptHandler(runtime->engine, interrupt_handler, runtime);
  if(runtime->node_enabled)JS_SetHostTerminationHandler(runtime->engine,termination_handler,runtime);
}

void qaplet_execution_dispose(qaplet_runtime *runtime) {
  qaplet_node_checkpoints_dispose(runtime);
  JS_SetHostPromiseRejectionTracker(runtime->engine, NULL, NULL);
  JS_SetHostTerminationHandler(runtime->engine,NULL,NULL);
  if(runtime->node_enabled && runtime->context)JS_SetNodeModulePolicy(runtime->context,0);
  clear_rejections(runtime);
  JS_FreeValue(runtime->context, runtime->entry_promise);
  runtime->entry_promise = JS_UNDEFINED;
  runtime->execution_active = 0;
}

void qaplet_application_shutdown(qaplet_runtime *runtime) {
  qaplet_node_checkpoints_discard(runtime);
  if(runtime->node_enabled && runtime->context)JS_SetNodeModulePolicy(runtime->context,0);
  qaplet_node_files_shutdown(runtime);
  qaplet_node_abort_shutdown(runtime);
  qaplet_node_events_shutdown(runtime);
  qaplet_node_warnings_shutdown(runtime);
  qaplet_process_shutdown(runtime);
  qaplet_loop_shutdown(runtime);
}

/* A checkpoint is complete only when all runnable jobs have settled. */
qaplet_code qaplet_execution_checkpoint(qaplet_runtime *runtime,
                                       qaplet_progress *progress, unsigned progressed) {
  int pending = 0;
  int root_pending = 0;
  if (qaplet_execution_check(runtime)) goto finished;
  if(runtime->node_exit_requested){
    runtime->execution_code=QAPLET_OK;
    pending=runtime->node_natural_reason==QAPLET_APP_REASON_UNSETTLED_ENTRY;
    if(pending)runtime->execution_active=0;
    goto finished;
  }
  if(runtime->node_format_warning_failed)goto finished;
  /* Node default uncaught callback failure ends the application now. Legacy
   * retains its ordinary-error job settlement. */
  if(runtime->node_enabled && runtime->execution_code)goto finished;
  pending = runtime->node_enabled ? qaplet_node_checkpoint_pending(runtime) : JS_IsJobPending(runtime->engine);
  if ((runtime->node_enabled ? qaplet_node_checkpoint_runnable(runtime) : pending) && runtime->snapshot.execution_dispatches >= runtime->execution_dispatch_limit) {
    pthread_mutex_lock(&runtime->mutex);
    qaplet_record_termination_locked(runtime, QAPLET_DISPATCH_LIMIT);
    pthread_mutex_unlock(&runtime->mutex);
    goto finished;
  }
  if (!pending && !JS_IsUndefined(runtime->entry_promise)) {
    JSPromiseStateEnum state = JS_PromiseState(runtime->context, runtime->entry_promise);
    if (state == JS_PROMISE_PENDING) pending = 1;
    else {
      JSValue value = JS_PromiseResult(runtime->context, runtime->entry_promise);
      if (!runtime->execution_code) {
        if (state == JS_PROMISE_REJECTED) {
          qaplet_capture_exception(runtime, value);
          runtime->execution_code = qaplet_module_exception_code(runtime, value);
        } else if (!runtime->module_execution) runtime->execution_code = qaplet_store_scalar(runtime, value);
      }
      JS_FreeValue(runtime->context, value);
    }
  }
  if (!JS_IsJobPending(runtime->engine) && (!runtime->node_enabled || !qaplet_node_checkpoint_pending(runtime))) {
    qaplet_work_checkpoint(runtime);
    qaplet_js_io_checkpoint(runtime);
    qaplet_js_async_checkpoint(runtime);
    /* Retirement can settle an endpoint closed Promise. Those reactions stay
     * in this checkpoint before rejection reporting/root-ledger completion. */
    if(runtime->node_enabled && JS_IsJobPending(runtime->engine)){
      qaplet_node_checkpoint_delivery(runtime);pending=1;goto finished;
    }
    if (!runtime->node_enabled && runtime->rejections && !runtime->execution_code) {
      qaplet_capture_exception(runtime, runtime->rejections->reason);
      runtime->execution_code = qaplet_module_exception_code(runtime, runtime->rejections->reason);
    }
    if (!runtime->node_enabled) clear_rejections(runtime);
    if (runtime->execution_code) pending = 0;
    if (!pending) {
      qaplet_modules_complete(runtime);
      JS_FreeValue(runtime->context, runtime->entry_promise);
      runtime->entry_promise = JS_UNDEFINED;
    }
  }
finished:
  qaplet_execution_check(runtime);
  if(runtime->node_enabled && runtime->execution_code && !runtime->snapshot.termination_reason)
    qaplet_node_warnings_finish(runtime);
  root_pending=!JS_IsUndefined(runtime->entry_promise) &&
      JS_PromiseState(runtime->context,runtime->entry_promise)==JS_PROMISE_PENDING;
  pthread_mutex_lock(&runtime->mutex);
  if (runtime->snapshot.termination_reason) {
    if (runtime->snapshot.lifecycle == QAPLET_STOP_REQUESTED)
      runtime->snapshot.lifecycle = QAPLET_STOPPED;
    runtime->execution_code = runtime->snapshot.termination_reason;
    pending = 0;
  }
  runtime->snapshot.phase = pending ? QAPLET_PHASE_PENDING : QAPLET_PHASE_DONE;
  if(runtime->node_enabled && runtime->node.application==QAPLET_APP_RUNNING && !pending){
    if(!runtime->snapshot.termination_reason&&!runtime->node_format_warning_failed&&!root_pending)runtime->node.root_settled=1;
    if(runtime->execution_code){
      runtime->node.application=QAPLET_APP_FINISHED;
      runtime->node.application_reason=runtime->execution_code==QAPLET_EXECUTION_STOPPED ? QAPLET_APP_REASON_STOP :
        runtime->snapshot.termination_reason ? QAPLET_APP_REASON_CORE_FAILURE : QAPLET_APP_REASON_EXCEPTION;
      if(!runtime->snapshot.termination_reason&&!runtime->node_failure_exit_code_set)runtime->node.exit_code=1;
      runtime->event_accepting=0;
    }
  }
  if (!pending) {
    runtime->execution_active = 0;
    runtime->result.code = runtime->execution_code;
    runtime->has_result = 1;
  }
  progress->phase = runtime->snapshot.phase;
  progress->progressed = progressed;
  progress->code = pending ? QAPLET_OK : runtime->execution_code;
  pthread_mutex_unlock(&runtime->mutex);
  if ((runtime->node_enabled && runtime->node.application==QAPLET_APP_FINISHED) ||
      (runtime->m2_enabled && qaplet_get_lifecycle(runtime) != QAPLET_OPEN))
    qaplet_application_shutdown(runtime);
  return progress->code;
}

qaplet_code qaplet_application_finish(qaplet_runtime *runtime, qaplet_progress *progress,
                                      qaplet_diagnostic *diagnostic, qaplet_application_reason reason,
                                      qaplet_drive_reason *drive_reason) {
  qaplet_code code = QAPLET_OK;
  if (!runtime->execution_active) {
    qaplet_execution_budget budget;
    code = qaplet_execution_prepare(runtime, NULL, &budget);
    if (!code) code = qaplet_execution_begin(runtime, &budget);
    runtime->module_execution = 0;
  }
  if (!code) {
    pthread_mutex_lock(&runtime->mutex);
    code = qaplet_execution_dispatch_locked(runtime);
    if (!code) runtime->snapshot.phase = QAPLET_PHASE_RUNNING;
    pthread_mutex_unlock(&runtime->mutex);
  }
  unsigned delivered = !code;
  int32_t exit_code = 0;
  if (delivered) {
    if (!reason) qaplet_node_checkpoint_delivery(runtime);
    JSValue result = qaplet_node_process_exit_hook(runtime, reason);
    if (JS_IsException(result)) {
      JSValue exception = JS_GetException(runtime->context);
      qaplet_execution_capture_callback_exception(runtime, exception);
      if (reason) exit_code = runtime->node.exit_code;
      JS_FreeValue(runtime->context, exception);
    } else if (reason) JS_ToInt32(runtime->context, &exit_code, result);
    JS_FreeValue(runtime->context, result);
  }
  if (code) runtime->execution_code = code;
  code = runtime->execution_code;
  int unsettled = reason == QAPLET_APP_REASON_UNSETTLED_ENTRY;
  int unsettled_hook_error = unsettled && delivered && code;
  if (!qaplet_execution_check(runtime) && unsettled_hook_error)
    qaplet_node_warnings_finish(runtime);
  pthread_mutex_lock(&runtime->mutex);
  if (!reason || runtime->node_exit_requested || runtime->snapshot.termination_reason ||
      (code && !unsettled_hook_error)) {
    pthread_mutex_unlock(&runtime->mutex);
    code = qaplet_execution_checkpoint(runtime, progress, delivered);
    /* A stop can arrive after the hook commits the application result. */
    if (code) *drive_reason = code == QAPLET_EXECUTION_STOPPED ? QAPLET_DRIVE_STOPPED : QAPLET_DRIVE_ERROR;
    return qaplet_report_result(runtime, diagnostic, code);
  }

  /* The synchronous exit hook can queue jobs and native work. Commit its code
   * without running a checkpoint. A throwing hook keeps its diagnostic and
   * the previously determined unsettled root. */
  if (unsettled_hook_error)
    exit_code = runtime->node_failure_exit_code_set ? runtime->node.exit_code : 1;
  runtime->node.application = QAPLET_APP_FINISHED;
  runtime->node.application_reason = reason;
  runtime->node.exit_code = exit_code;
  runtime->native_state = QAPLET_NATIVE_CLEANING;
  runtime->snapshot.phase = unsettled ? QAPLET_PHASE_PENDING : QAPLET_PHASE_DONE;
  runtime->execution_active = 0;
  runtime->has_result = !unsettled;
  runtime->result.code = code;
  progress->phase = runtime->snapshot.phase;
  progress->progressed = delivered;
  progress->code = code;
  *drive_reason = unsettled ? QAPLET_DRIVE_UNSETTLED_ENTRY : QAPLET_DRIVE_IDLE;
  pthread_mutex_unlock(&runtime->mutex);
  qaplet_application_shutdown(runtime);
  return qaplet_report_result(runtime, diagnostic, code);
}

qaplet_code qaplet_pump(qaplet_runtime *runtime, qaplet_progress *progress,
                       qaplet_diagnostic *diagnostic) {
  qaplet_code code = qaplet_check_diagnostic(diagnostic);
  if (code) return code;
  code = qaplet_check_structure(progress, sizeof(*progress));
  if (!code) code = qaplet_owner(runtime);
  qaplet_lifecycle lifecycle = !code ? qaplet_get_lifecycle(runtime) : QAPLET_CLOSED;
  if (!code && lifecycle != QAPLET_OPEN && lifecycle != QAPLET_STOP_REQUESTED &&
      !(runtime->m2_enabled && lifecycle != QAPLET_CLOSED)) code = QAPLET_BAD_STATE;
  if (code) return qaplet_report(diagnostic, code);
  qaplet_driver_set(runtime, 1);
  uint64_t remaining_io = runtime->m2_limits.pump_io_bytes;
  code = qaplet_pump_ready(runtime, progress, diagnostic, QAPLET_PUMP_MANUAL, &remaining_io);
  if (code && runtime->m2_enabled && qaplet_get_lifecycle(runtime)!=QAPLET_OPEN) qaplet_process_shutdown(runtime);
  qaplet_driver_set(runtime, 0);
  return code;
}

static qaplet_code deliver_signal(qaplet_runtime *runtime, unsigned *claimed) {
  pthread_mutex_lock(&runtime->mutex);
  unsigned pending = runtime->node.application == QAPLET_APP_RUNNING ? runtime->node_pending_signals : 0;
  pthread_mutex_unlock(&runtime->mutex);
  if (!pending) return QAPLET_OK;

  if (!runtime->execution_active) {
    qaplet_execution_budget budget;
    qaplet_code code = qaplet_execution_prepare(runtime, NULL, &budget);
    if (!code) code = qaplet_execution_begin(runtime, &budget);
    if (code) return code;
    runtime->module_execution = 0;
  }
  qaplet_signal signal = (pending & QAPLET_SIGNAL_SIGTERM) &&
      (!(pending & QAPLET_SIGNAL_SIGINT) || runtime->node_last_signal == QAPLET_SIGNAL_SIGINT) ?
      QAPLET_SIGNAL_SIGTERM : QAPLET_SIGNAL_SIGINT;
  const char *name = signal == QAPLET_SIGNAL_SIGINT ? "SIGINT" : "SIGTERM";
  int number = signal == QAPLET_SIGNAL_SIGINT ? 2 : 15;
  int listening = qaplet_node_signal_listening(runtime, signal);
  pthread_mutex_lock(&runtime->mutex);
  qaplet_code code = qaplet_execution_dispatch_locked(runtime);
  if (!code) {
    runtime->node_pending_signals &= ~signal;
    runtime->node_last_signal = signal;
    runtime->snapshot.phase = QAPLET_PHASE_RUNNING;
    *claimed = 1;
    if (!listening) finish_signal_locked(runtime, signal);
  }
  pthread_mutex_unlock(&runtime->mutex);
  if (code || !listening) return code;

  qaplet_node_checkpoint_delivery(runtime);
  JSContext *context = runtime->context;
  JSValue result = listening < 0 ? JS_EXCEPTION : qaplet_node_process_signal(runtime, name, number);
  if (JS_IsException(result)) {
    JSValue exception = JS_GetException(context);
    qaplet_execution_capture_callback_exception(runtime, exception);
    JS_FreeValue(context, exception);
  }
  JS_FreeValue(context, result);
  return runtime->execution_code;
}

qaplet_code qaplet_pump_ready(qaplet_runtime *runtime, qaplet_progress *progress,
                             qaplet_diagnostic *diagnostic, qaplet_pump_mode mode, uint64_t *io_budget) {
  qaplet_code code = QAPLET_OK;
  if(runtime->node_enabled && runtime->node.application==QAPLET_APP_FINISHED && !runtime->snapshot.termination_reason)
    return qaplet_report(diagnostic,QAPLET_BAD_STATE);
  if (qaplet_execution_check(runtime)) {
    qaplet_process_shutdown(runtime);
    code = qaplet_execution_checkpoint(runtime, progress, 0);
    return qaplet_report_result(runtime, diagnostic, code);
  }
  runtime->host_registration_locked = 1;
  uint64_t jobs = 0, events = 0, deliveries = 0;
  code=qaplet_node_warnings_checkpoint(runtime);
  if(code){runtime->execution_code=code;qaplet_execution_checkpoint(runtime,progress,0);return qaplet_report_result(runtime,diagnostic,code);}
  unsigned progressed=0;
  if(!runtime->node_enabled && qaplet_node_warnings_ready(runtime)){
    if(!runtime->execution_active){
      qaplet_execution_budget budget;code=qaplet_execution_prepare(runtime,NULL,&budget);
      if(!code)code=qaplet_execution_begin(runtime,&budget);runtime->module_execution=0;
    }else{pthread_mutex_lock(&runtime->mutex);runtime->snapshot.phase=QAPLET_PHASE_RUNNING;pthread_mutex_unlock(&runtime->mutex);}
    unsigned claimed=0;if(!code)code=qaplet_node_warnings_deliver(runtime,&claimed,NULL);
    deliveries+=claimed;progressed|=claimed;
    if(runtime->node_exit_requested)return qaplet_execution_checkpoint(runtime,progress,progressed);
    if(!code)code=qaplet_node_warnings_checkpoint(runtime);
    if(code){runtime->execution_code=code;qaplet_execution_checkpoint(runtime,progress,progressed);return qaplet_report_result(runtime,diagnostic,code);}
  }
  if(runtime->m2_enabled)progressed|=qaplet_io_pump(runtime,io_budget);
#ifdef QAPLET_NET_SOCKET
  unsigned net_steps = 0;
  if (runtime->net_sockets) qaplet_net_probe(runtime);
#endif
  /* Node's persistent phase owns the CHECK cutoff. Legacy retains its existing
   * per-slice immediate cutoff; public driver returns do not advance Node. */
  uint64_t immediate_cutoff = runtime->node_enabled ? 0 : runtime->timer_sequence;
  for (;;) {
    if (runtime->execution_active) {
      pthread_mutex_lock(&runtime->mutex);
      runtime->snapshot.phase = QAPLET_PHASE_RUNNING;
      pthread_mutex_unlock(&runtime->mutex);
      int node_checkpoint_held=0;
      if(runtime->node_enabled){
        uint64_t remaining=runtime->snapshot.limits.pump_jobs-jobs;
        qaplet_node_checkpoint_result checkpoint=qaplet_node_checkpoint_advance(runtime,&remaining,&progressed);
        node_checkpoint_held=!checkpoint.completed_handoffs_eligible;
        jobs=runtime->snapshot.limits.pump_jobs-remaining;
      }
      while (!runtime->node_enabled && jobs < runtime->snapshot.limits.pump_jobs && JS_IsJobPending(runtime->engine) &&
             !qaplet_execution_dispatch(runtime)) {
        JSContext *context = NULL;
        int status = JS_ExecutePendingJob(runtime->engine, &context);
        if (!status) break;
        ++jobs;
        progressed = 1;
        if (status < 0) {
          JSValue exception = JS_GetException(context);
          qaplet_execution_capture_callback_exception(runtime, exception);
          JS_FreeValue(context, exception);
        }
        if(runtime->node_format_warning_failed)break;
      }
      code = qaplet_execution_checkpoint(runtime, progress, progressed);
      if (runtime->node_exit_requested || code || JS_IsJobPending(runtime->engine) || node_checkpoint_held || (runtime->node_enabled && qaplet_node_checkpoint_pending(runtime))) break;
      if (mode == QAPLET_PUMP_ENTRY && !runtime->execution_active) break;
    }
    if (runtime->node_enabled && deliveries < 32) {
      unsigned claimed = 0;
      code = deliver_signal(runtime, &claimed);
      deliveries += claimed;
      progressed |= claimed;
      if (code || runtime->node_exit_requested) {
        if (code) runtime->execution_code = code;
        code = qaplet_execution_checkpoint(runtime, progress, progressed);
        break;
      }
      if (claimed) continue;
    }
    if (mode == QAPLET_PUMP_CHECKPOINT) {
      progress->phase = runtime->snapshot.phase;
      progress->progressed = progressed;
      progress->code = QAPLET_OK;
      break;
    }
    if(runtime->node_enabled && deliveries<32 && qaplet_node_warnings_ready(runtime)){
      if(!runtime->execution_active){qaplet_execution_budget budget;code=qaplet_execution_prepare(runtime,NULL,&budget);if(!code)code=qaplet_execution_begin(runtime,&budget);runtime->module_execution=0;}
      unsigned claimed=0;if(!code)code=qaplet_node_warnings_deliver(runtime,&claimed,io_budget);
      deliveries+=claimed;progressed|=claimed;
      if(code){runtime->execution_code=code;code=qaplet_execution_checkpoint(runtime,progress,progressed);break;}
      if(claimed)continue;
    }
    qaplet_process_collect(runtime);
    if(runtime->m2_enabled)qaplet_js_io_poll(runtime);
    if(runtime->node_enabled)qaplet_node_files_issue_closes(runtime);
    pthread_mutex_lock(&runtime->mutex);
    int timer_eligible = mode == QAPLET_PUMP_MANUAL || qaplet_loop_referenced_locked(runtime);
    int work_ready = timer_eligible && qaplet_work_ready_locked(runtime);
    int process_ready = timer_eligible && qaplet_process_pending_locked(runtime);
    int io_ready = timer_eligible && qaplet_io_ready_locked(runtime);
    int net_ready = 0;
#ifdef QAPLET_NET_SOCKET
    /* Bound even zero-byte handshakes and let CHECK and timers run. */
    net_ready = net_steps < 8 && *io_budget && qaplet_net_ready_locked(runtime);
#endif
    pthread_mutex_unlock(&runtime->mutex);
    int timer_ready = !runtime->node_enabled && timer_eligible && qaplet_timers_pending(runtime,0,0);
    int immediate_ready = !runtime->node_enabled && timer_eligible && qaplet_timers_pending(runtime,1,immediate_cutoff);
    int event_pending=qaplet_events_pending(runtime);
    int event_ready = events < runtime->snapshot.limits.pump_events && event_pending;
    int completion_ready=work_ready || process_ready || io_ready || net_ready;
    if ((runtime->m2_enabled && deliveries == 32) || (!runtime->node_enabled && !timer_ready && !immediate_ready && !event_ready && !completion_ready)) {
      progress->phase = runtime->snapshot.phase;
      progress->progressed = progressed;
      progress->code = QAPLET_OK;
      break;
    }
    unsigned selected=runtime->ready_cursor;
    if(runtime->node_enabled){
      int category=qaplet_node_phase_select(runtime,completion_ready,event_ready,event_pending&&!event_ready,timer_eligible,&immediate_cutoff);
      if(category<0){progress->phase=runtime->snapshot.phase;progress->progressed=progressed;progress->code=QAPLET_OK;break;}
      selected=(unsigned)category;
    }else{
      int ready[4]={completion_ready,timer_ready,immediate_ready,event_ready};
      while(!ready[selected])selected=(selected+1)%4;
    }
    if (selected==0) {
      unsigned provider=runtime->completion_cursor;
      int providers[] = {work_ready, process_ready, io_ready,
#ifdef QAPLET_NET_SOCKET
                         net_ready,
#endif
      };
      const unsigned provider_count = sizeof(providers) / sizeof(*providers);
      while (!providers[provider]) provider = (provider + 1) % provider_count;
#ifdef QAPLET_NET_SOCKET
      if (provider == 3) {
        code = qaplet_net_handoff(runtime, io_budget);
        if (code) {
          runtime->execution_code = code;
          code = qaplet_execution_checkpoint(runtime, progress, 1);
          break;
        }
        ++net_steps;
        ++deliveries;
        progressed = runtime->ready_cursor = 1;
        runtime->completion_cursor = 0;
        continue;
      }
#endif
      unsigned completed=provider==0 ? qaplet_work_handoff(runtime,1) : provider==1 ? qaplet_process_handoff(runtime,1) : qaplet_io_handoff(runtime,1);
      if(provider==2){code=qaplet_node_warnings_checkpoint(runtime);if(code){runtime->execution_code=code;break;}}
      deliveries+=completed;
      if (completed) { progressed=1;runtime->ready_cursor=1;runtime->completion_cursor=(provider+1)%provider_count; }
      if (qaplet_execution_check(runtime)) break;
      continue;
    }
    /* A pending entry owns its ledger. Otherwise one event plus its runnable
     * jobs owns a fresh independent ledger, which stays active across pumps. */
    if (!runtime->execution_active) {
      qaplet_execution_budget budget;
      code = qaplet_execution_prepare(runtime, NULL, &budget);
      if (!code) code = qaplet_execution_begin(runtime, &budget);
      if (code) break;
      runtime->module_execution = 0;
    } else {
      pthread_mutex_lock(&runtime->mutex);
      runtime->snapshot.phase = QAPLET_PHASE_RUNNING;
      pthread_mutex_unlock(&runtime->mutex);
    }
    unsigned claimed = 0;
    code = selected==3 ? qaplet_events_deliver(runtime, &claimed) : qaplet_timers_deliver(runtime, &claimed, selected==2, immediate_cutoff);
    if (code && !runtime->execution_code) runtime->execution_code = code;
    if (selected==3) events += claimed;
    deliveries += claimed;
    if (claimed) { progressed = 1;runtime->ready_cursor=(selected+1)%4; }
  }
  /* Stop may win after the empty-queue check or before an idle event's begin.
   * Confirm it at this owner boundary without scheduling another job/event. */
  if (qaplet_execution_check(runtime))
    code = qaplet_execution_checkpoint(runtime, progress, progressed);
  return qaplet_report_result(runtime, diagnostic, code);
}
