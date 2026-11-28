/* SPDX-License-Identifier: MIT */
#include "node_checkpoints.h"
#include "node_resources.h"
#include <stddef.h>

typedef struct tick_record {
  struct tick_record *next;
  size_t bytes;
  int argc;
  JSValue values[]; /* callback followed by arguments, rooted until delivery */
} tick_record;
typedef enum { TICKS, JOBS, HANDLED_REJECTIONS, UNHANDLED_REJECTIONS } checkpoint_stage;
typedef enum { IO_READY, CHECK_IMMEDIATES, DUE_TIMERS } node_phase;
typedef struct {
  tick_record *head,*tail;
  checkpoint_stage stage;
  /* Immutable entry format, separate from a later delivery stage. */
  qaplet_node_checkpoint_origin entry_origin;
  int open,paused;
  node_phase phase;
  uint64_t immediate_cutoff,timer_cutoff,timer_phase_now;
  uint64_t rejection_cutoff;
} checkpoint_state;
static checkpoint_state *state(qaplet_runtime *r){return r->node_checkpoints;}
static JSValue invalid_callback(JSContext *c){
  JS_ThrowTypeError(c,"callback must be a function");JSValue error=JS_GetException(c);
  if(JS_DefinePropertyValueStr(c,error,"code",JS_NewString(c,"ERR_INVALID_ARG_TYPE"),JS_PROP_C_W_E)<0){JS_FreeValue(c,error);return JS_EXCEPTION;}
  return JS_Throw(c,error);
}
static void release_tick(qaplet_runtime *r,tick_record *t){
  for(int i=0;i<=t->argc;++i)JS_FreeValue(r->context,t->values[i]);
  if(t->bytes)qaplet_native_free(r,t,t->bytes);
  else js_free(r->context,t);
}
static void append_tick(qaplet_runtime *r,tick_record *tick){
  checkpoint_state *s=state(r);
  if(s->tail)s->tail->next=tick;else s->head=tick;
  s->tail=tick;
}
/* Internal JS queues retain their own delivery tasks on the engine heap. They
 * use the same nextTick ordering and execution budget as public callbacks. */
static JSValue internal_defer(JSContext *c,JSValueConst self,int argc,JSValueConst *argv){
  (void)self;
  qaplet_runtime *r=JS_GetContextOpaque(c);
  if(!argc || !JS_IsFunction(c,argv[0]))return invalid_callback(c);
  if(r->node_exit_requested || qaplet_execution_check(r))return JS_ThrowInternalError(c,"execution terminated");
  tick_record *tick=js_malloc(c,sizeof(*tick)+sizeof(JSValue));
  if(!tick)return JS_EXCEPTION;
  tick->bytes=0;tick->argc=0;tick->next=NULL;tick->values[0]=JS_DupValue(c,argv[0]);
  append_tick(r,tick);
  return JS_UNDEFINED;
}
JSValue qaplet_node_internal_defer(JSContext *c){return JS_NewCFunction(c,internal_defer,"",1);}
static JSValue next_tick(JSContext *c,JSValueConst self,int argc,JSValueConst *argv){
  (void)self;qaplet_runtime *r=JS_GetContextOpaque(c);
  if(!argc || !JS_IsFunction(c,argv[0]))return invalid_callback(c);
  if(r->node_exit_requested || qaplet_execution_check(r))return JS_ThrowInternalError(c,"execution terminated");
  if((size_t)argc>(SIZE_MAX-sizeof(tick_record))/sizeof(JSValue))return qaplet_node_limit_error(c);
  size_t bytes=sizeof(tick_record)+(size_t)argc*sizeof(JSValue);
  /* One atomic known-capacity check/allocation. Predictable refusal accepts no
   * roots and is recoverable; an actual calloc failure latches the core cause. */
  pthread_mutex_lock(&r->mutex);
  if(bytes>r->snapshot.limits.native_storage_bytes-r->snapshot.native_current_bytes){pthread_mutex_unlock(&r->mutex);return qaplet_node_limit_error(c);}
  tick_record *t=qaplet_native_alloc_locked(r,bytes);pthread_mutex_unlock(&r->mutex);
  if(!t)return JS_ThrowOutOfMemory(c);
  t->bytes=bytes;t->argc=argc-1;t->next=NULL;
  for(int i=0;i<argc;++i)t->values[i]=JS_DupValue(c,argv[i]);
  append_tick(r,t);
  return JS_UNDEFINED;
}
static JSValue microtask_job(JSContext *c,int argc,JSValueConst *argv){
  (void)argc;qaplet_runtime *r=JS_GetContextOpaque(c);
  if(r->node_exit_requested || qaplet_execution_check(r))return JS_UNDEFINED;
  return JS_Call(c,argv[0],JS_UNDEFINED,0,NULL);
}
static JSValue queue_microtask(JSContext *c,JSValueConst self,int argc,JSValueConst *argv){
  (void)self;qaplet_runtime *r=JS_GetContextOpaque(c);
  if(!argc || !JS_IsFunction(c,argv[0]))return invalid_callback(c);
  if(r->node_exit_requested || qaplet_execution_check(r))return JS_ThrowInternalError(c,"execution terminated");
  /* QuickJS owns the duplicated callback and Context. This is the same job
   * queue as Promise reactions, charged by the engine allocator, not a third
   * independently drained queue. Job exceptions use the owner error channel. */
  return JS_EnqueueJob(c,microtask_job,1,argv)<0 ? JS_EXCEPTION : JS_UNDEFINED;
}
qaplet_code qaplet_node_checkpoints_init(qaplet_runtime *r){
  checkpoint_state *s=qaplet_native_alloc(r,sizeof(*s));if(!s)return QAPLET_MEMORY_LIMIT;r->node_checkpoints=s;
  JSContext *c=r->context;JSValue global=JS_GetGlobalObject(c);
  int result=JS_DefinePropertyValueStr(c,r->node_process_value,"nextTick",JS_NewCFunction(c,next_tick,"nextTick",1),JS_PROP_C_W_E);
  if(result>=0)result=JS_DefinePropertyValueStr(c,global,"queueMicrotask",JS_NewCFunction(c,queue_microtask,"queueMicrotask",1),JS_PROP_C_W_E);
  JS_FreeValue(c,global);return result<0 ? QAPLET_MEMORY_LIMIT : QAPLET_OK;
}
void qaplet_node_checkpoints_discard(qaplet_runtime *r){
  checkpoint_state *s=state(r);if(!s)return;
  while(s->head){tick_record *t=s->head;s->head=t->next;release_tick(r,t);}s->tail=NULL;s->open=s->paused=0;s->phase=IO_READY;
}
void qaplet_node_checkpoints_dispose(qaplet_runtime *r){
  qaplet_node_checkpoints_discard(r);qaplet_native_free(r,r->node_checkpoints,sizeof(checkpoint_state));r->node_checkpoints=NULL;
}
void qaplet_node_checkpoint_root(qaplet_runtime *r,qaplet_node_checkpoint_origin origin){
  checkpoint_state *s=state(r);if(!s)return;s->open=1;s->paused=0;s->entry_origin=origin;s->stage=origin==QAPLET_NODE_ESM_ROOT ? JOBS : TICKS;
}
qaplet_node_checkpoint_origin qaplet_node_checkpoint_entry_origin(qaplet_runtime *r){return state(r)->entry_origin;}
void qaplet_node_checkpoint_delivery(qaplet_runtime *r){
  checkpoint_state *s=state(r);if(!s || s->open)return;s->stage=TICKS;s->open=1;s->paused=0;
}
static int entry_rejected(qaplet_runtime *r){
  return !JS_IsUndefined(r->entry_promise) &&
         JS_PromiseState(r->context,r->entry_promise)==JS_PROMISE_REJECTED;
}
static int rejections_ready(qaplet_runtime *r){
  return entry_rejected(r) || JS_NodeRejectionReady(r->context,1,UINT64_MAX) ||
         JS_NodeRejectionReady(r->context,0,UINT64_MAX);
}
int qaplet_node_checkpoint_runnable(qaplet_runtime *r){
  checkpoint_state *s=state(r);return s && (s->head || JS_IsJobPending(r->engine) || rejections_ready(r));
}
int qaplet_node_checkpoint_pending(qaplet_runtime *r){
  checkpoint_state *s=state(r);if(!s || !s->open)return 0;
  /* A consumed slice must resume the same stage even if its last callback
   * emptied a queue. Neither a driver return nor this query is REPORT. */
  if(s->paused || qaplet_node_checkpoint_runnable(r))return 1;
  s->open=0;return 0;
}
static void capture_job_error(qaplet_runtime *r,JSContext *c){
  JSValue error=JS_GetException(c);
  qaplet_execution_capture_callback_exception(r,error);
  JS_FreeValue(c,error);
}
static qaplet_node_checkpoint_result checkpoint_result(qaplet_runtime *r,qaplet_node_checkpoint_state checkpoint){
  int root_pending=!JS_IsUndefined(r->entry_promise) && JS_PromiseState(r->context,r->entry_promise)==JS_PROMISE_PENDING;
  return (qaplet_node_checkpoint_result){checkpoint,root_pending,
    checkpoint==QAPLET_NODE_CHECKPOINT_PAUSED || root_pending,
    checkpoint==QAPLET_NODE_CHECKPOINT_COMPLETE};
}
qaplet_node_checkpoint_result qaplet_node_checkpoint_advance(qaplet_runtime *r,uint64_t *allowance,unsigned *progressed){
  checkpoint_state *s=state(r);s->paused=0;
  while(s->open){
    if(r->node_exit_requested || qaplet_execution_check(r))return checkpoint_result(r,QAPLET_NODE_CHECKPOINT_TERMINATED);
    if(!*allowance){s->paused=1;return checkpoint_result(r,QAPLET_NODE_CHECKPOINT_PAUSED);}
    if(s->stage==TICKS){
      if(!s->head){s->stage=JOBS;continue;}
      if(qaplet_execution_dispatch(r))return checkpoint_result(r,QAPLET_NODE_CHECKPOINT_TERMINATED);
      tick_record *t=s->head;s->head=t->next;if(!s->head)s->tail=NULL;
      JSValue result=JS_Call(r->context,t->values[0],JS_UNDEFINED,t->argc,t->values+1);
      if(JS_IsException(result))capture_job_error(r,r->context);JS_FreeValue(r->context,result);release_tick(r,t);
    }else if(s->stage==JOBS){
      if(!JS_IsJobPending(r->engine)){s->stage=s->head ? TICKS : HANDLED_REJECTIONS;continue;}
      if(qaplet_execution_dispatch(r))return checkpoint_result(r,QAPLET_NODE_CHECKPOINT_TERMINATED);
      JSContext *c=NULL;int result=JS_ExecutePendingJob(r->engine,&c);
      if(result<0)capture_job_error(r,c);if(!result)continue;
    }else if(s->stage==HANDLED_REJECTIONS){
      int root=entry_rejected(r);
      if(!root && !JS_NodeRejectionReady(r->context,1,UINT64_MAX)){
        s->rejection_cutoff=JS_BeginNodeRejectionBatch(r->context);
        s->stage=UNHANDLED_REJECTIONS;
        continue;
      }
      if(qaplet_execution_dispatch(r))return checkpoint_result(r,QAPLET_NODE_CHECKPOINT_TERMINATED);
      if(root)qaplet_execution_entry_rejection(r);
      else qaplet_execution_rejection(r,1,UINT64_MAX);
    }else{
      if(!JS_NodeRejectionReady(r->context,0,s->rejection_cutoff)){
        if(qaplet_node_checkpoint_runnable(r)){s->stage=TICKS;continue;}
        s->open=0;
        return checkpoint_result(r,QAPLET_NODE_CHECKPOINT_COMPLETE);
      }
      if(qaplet_execution_dispatch(r))return checkpoint_result(r,QAPLET_NODE_CHECKPOINT_TERMINATED);
      qaplet_execution_rejection(r,0,s->rejection_cutoff);
    }
    --*allowance;*progressed=1;
    /* Promise reaction throws still settle their Promise before reporting.
     * An unhandled ordinary exception ends application scheduling. */
    if(r->node_exit_requested)return checkpoint_result(r,QAPLET_NODE_CHECKPOINT_TERMINATED);
    if(r->execution_code)return checkpoint_result(r,QAPLET_NODE_CHECKPOINT_EXCEPTION);
    if(r->node_format_warning_failed)return checkpoint_result(r,QAPLET_NODE_CHECKPOINT_TERMINATED);
  }
  return checkpoint_result(r,QAPLET_NODE_CHECKPOINT_COMPLETE);
}
/* A driver quota is not a phase boundary. Only exhausting the ready category
 * advances this owner state. New immediates receive the next CHECK batch even
 * if this batch spans many public pumps and complete callback checkpoints. */
int qaplet_node_phase_select(qaplet_runtime *r,int io_ready,int event_ready,int event_quota_held,int eligible,uint64_t *cutoff){
  checkpoint_state *s=state(r);
  if(s->phase==IO_READY){
    if(io_ready)return 0;
    if(event_ready)return 3;
    if(event_quota_held)return -1;
    s->phase=CHECK_IMMEDIATES;s->immediate_cutoff=r->timer_sequence;
  }
  if(s->phase==CHECK_IMMEDIATES){
    *cutoff=s->immediate_cutoff;
    if(eligible && qaplet_timers_pending(r,1,*cutoff))return 2;
    s->phase=DUE_TIMERS;s->timer_cutoff=r->timer_sequence;
    pthread_mutex_lock(&r->mutex);int measured=qaplet_clock_locked(r,&s->timer_phase_now);pthread_mutex_unlock(&r->mutex);
    if(!measured)return -1;
  }
  if(eligible && qaplet_timers_pending(r,0,0))return 1;
  s->phase=IO_READY;
  return -1;
}
int qaplet_node_timer_phase_bound(qaplet_runtime *r,uint64_t *now,uint64_t *sequence){
  checkpoint_state *s=state(r);if(!s || s->phase!=DUE_TIMERS)return 0;
  *now=s->timer_phase_now;*sequence=s->timer_cutoff;return 1;
}
