/* SPDX-License-Identifier: MIT */
#include "node_abort.h"
#include "node_resources.h"
#include "node_warnings.h"
#include "node_checkpoints.h"
#include <string.h>

/* Concrete private owner-only JS/native boundary. Values are shared with
 * node_abort.js; the native operation never transfers user JS to a worker. */
enum abort_operation {
  ABORT_CREATE_TARGET=0, /* () -> new native EventTarget records owner */
  ABORT_GET_RECORDS=1, /* (target) -> borrowed registration array as an owned JS value */
  ABORT_RESERVE_LISTENER=2, /* (target) -> charged listener ticket, or precheck refusal */
  ABORT_RETIRE_LISTENER=3, /* (ticket) -> idempotently retire listener capacity */
  ABORT_CAN_DELIVER=4, /* () -> application permits owner JS delivery */
  ABORT_MONOTONIC_NOW=5, /* () -> milliseconds since Runtime creation */
  ABORT_DEFER_EXCEPTION=6, /* (error) -> enqueue owner exception job */
  ABORT_CREATE_TIMEOUT=7, /* (delay, callback) -> unreferenced native timer token */
  ABORT_CANCEL_TIMEOUT=8, /* (token) -> cancel and retire native timer responsibility */
  ABORT_SET_SIGNAL_ROOT=9, /* (target, signal|undefined) -> replace observed-signal native root */
  ABORT_QUEUE_WARNING=10, /* (warning, kind) -> bounded warning admission */
  ABORT_TARGET_STATE=11, /* (target[, state]) -> get/replace state marked with target */
  ABORT_IS_TARGET=12, /* (value) -> native EventTarget brand check */
  ABORT_WARNING_DEFAULT=14, /* () -> current shared listener warning default */
};
typedef struct abort_state abort_state;
typedef struct abort_target abort_target;
typedef struct abort_ticket abort_ticket;
typedef struct abort_timer abort_timer;
struct abort_state { qaplet_runtime *runtime; abort_target *targets; abort_ticket *tickets; abort_timer *timers; uint64_t origin_ns; int stopped; };
struct abort_target { abort_state *state; abort_target *next; JSValue records,state_value,retained; uint64_t count,refs; };
struct abort_ticket { abort_state *state; abort_target *target; abort_ticket *next; int charged; };
struct abort_timer { abort_state *state; abort_timer *next; qaplet_timer token; JSValue function; unsigned refs; int active; };
static JSClassID target_class,ticket_class,timer_class;
static pthread_once_t classes_once=PTHREAD_ONCE_INIT;
static void classes(void) { JS_NewClassID(&target_class);JS_NewClassID(&ticket_class);JS_NewClassID(&timer_class); }
static void target_release(JSRuntime *engine,abort_target *target) { if(!--target->refs)js_free_rt(engine,target); }
static void ticket_retire(abort_ticket *ticket) {
  if(!ticket->charged)return;
  abort_ticket **at=&ticket->state->tickets;while(*at && *at!=ticket)at=&(*at)->next;
  if(*at)*at=ticket->next;
  ticket->charged=0;--ticket->target->count;
  qaplet_node_listener_retire(ticket->state->runtime);
}
static void ticket_finalizer(JSRuntime *engine,JSValue value) {
  abort_ticket *ticket=JS_GetOpaque(value,ticket_class);if(!ticket)return;
  ticket_retire(ticket);target_release(engine,ticket->target);js_free_rt(engine,ticket);
}
static void target_mark(JSRuntime *engine,JSValueConst value,JS_MarkFunc *mark) {
  abort_target *target=JS_GetOpaque(value,target_class);if(target){JS_MarkValue(engine,target->records,mark);JS_MarkValue(engine,target->state_value,mark);}
}
static void target_finalizer(JSRuntime *engine,JSValue value) {
  abort_target *target=JS_GetOpaque(value,target_class);if(!target)return;
  abort_target **at=&target->state->targets;while(*at && *at!=target)at=&(*at)->next;
  if(*at)*at=target->next;
  for(abort_ticket *ticket=target->state->tickets,*next;ticket;ticket=next){next=ticket->next;if(ticket->target==target)ticket_retire(ticket);}
  JS_FreeValueRT(engine,target->records);target->records=JS_UNDEFINED;JS_FreeValueRT(engine,target->state_value);target->state_value=JS_UNDEFINED;target_release(engine,target);
}
static void timer_release(JSRuntime *engine,abort_timer *timer) {if(!--timer->refs)js_free_rt(engine,timer);}
static void timer_unlink(abort_timer *timer) {
  if(!timer->active)return;
  abort_timer **at=&timer->state->timers;while(*at && *at!=timer)at=&(*at)->next;if(*at)*at=timer->next;
  timer->active=0;JSValue function=timer->function;timer->function=JS_UNDEFINED;
  JS_FreeValue(timer->state->runtime->context,function);timer_release(timer->state->runtime->engine,timer);
}
static void timer_cancel(abort_timer *timer) {
  if(!timer->active)return;qaplet_runtime *r=timer->state->runtime;
  int prior=r->timer_callback_active;r->timer_callback_active=1;qaplet_timer_cancel(r,&timer->token,NULL);r->timer_callback_active=prior;
  timer_unlink(timer);
}
static void timer_finalizer(JSRuntime *engine,JSValue value) {abort_timer *timer=JS_GetOpaque(value,timer_class);if(timer)timer_release(engine,timer);}
static void timer_deliver(qaplet_runtime *r,const qaplet_timer *token,void *opaque) {
  (void)token;abort_timer *timer=opaque;++timer->refs;
  JSValue function=JS_DupValue(r->context,timer->function);timer_unlink(timer);
  if(!timer->state->stopped && !qaplet_execution_check(r)) {
    qaplet_node_checkpoint_delivery(r);
    JSValue result=JS_Call(r->context,function,JS_UNDEFINED,0,NULL);
    if(JS_IsException(result)){JSValue error=JS_GetException(r->context);if(!qaplet_execution_check(r)&&!r->node_exit_requested){qaplet_capture_exception(r,error);r->execution_code=qaplet_module_exception_code(r,error);}JS_FreeValue(r->context,error);}
    JS_FreeValue(r->context,result);
  }
  JS_FreeValue(r->context,function);timer_release(r->engine,timer);
}
static JSValue throw_job(JSContext *context,int argc,JSValueConst *argv) { return JS_Throw(context,JS_DupValue(context,argc ? argv[0] : JS_UNDEFINED)); }
static JSValue abort_operation_dispatch(JSContext *context,JSValueConst self,int argc,JSValueConst *argv) {
  (void)self;qaplet_runtime *runtime=JS_GetContextOpaque(context);abort_state *state=runtime->node_abort_state;
  int action=-1;if(!argc || JS_ToInt32(context,&action,argv[0]))return JS_EXCEPTION;
  if(action==ABORT_WARNING_DEFAULT)return JS_NewFloat64(context,qaplet_node_warning_default_get(runtime));
  if(action==ABORT_IS_TARGET)return JS_NewBool(context,argc>1 && JS_IsObject(argv[1]) && JS_GetOpaque(argv[1],target_class)!=NULL);
  if(action==ABORT_CAN_DELIVER)return JS_NewBool(context,!state->stopped && !qaplet_execution_check(runtime));
  if(action==ABORT_MONOTONIC_NOW){uint64_t now=0;pthread_mutex_lock(&runtime->mutex);int ok=qaplet_clock_locked(runtime,&now);pthread_mutex_unlock(&runtime->mutex);return ok ? JS_NewFloat64(context,(double)(now-state->origin_ns)/1000000) : JS_ThrowInternalError(context,"Monotonic clock failure");}
  if(action==ABORT_DEFER_EXCEPTION){if(argc<2 || state->stopped || qaplet_execution_check(runtime))return JS_UNDEFINED;return JS_EnqueueJob(context,throw_job,1,&argv[1])<0 ? JS_EXCEPTION : JS_UNDEFINED;}
  if(action==ABORT_RETIRE_LISTENER){abort_ticket *ticket=argc>1 ? JS_GetOpaque2(context,argv[1],ticket_class) : NULL;if(!ticket)return JS_EXCEPTION;ticket_retire(ticket);return JS_UNDEFINED;}
  if(state->stopped || qaplet_execution_check(runtime))return JS_ThrowTypeError(context,"Application stopped");
  if(action==ABORT_QUEUE_WARNING){
    int kind=0;if(argc<3 || JS_ToInt32(context,&kind,argv[2]))return JS_EXCEPTION;
    const char *name=kind==0 ? "MaxListenersExceededWarning" : kind==1 ? "TimeoutOverflowWarning" : "AddEventListenerArgumentTypeWarning";
    const char *message=kind==0 ? "Possible EventTarget memory leak detected." : kind==1 ? "Timeout duration does not fit a signed 32-bit integer; it was set to 1." : "A null or undefined event listener has no effect.";
    qaplet_code code=qaplet_node_warning(runtime,argv[1],name,message);
    if(code==QAPLET_RESOURCE_LIMIT)return qaplet_node_limit_error(context);
    if(code){if(JS_HasException(context))return JS_EXCEPTION;return code==QAPLET_MEMORY_LIMIT ? JS_ThrowOutOfMemory(context) : JS_ThrowInternalError(context,"Warning delivery failed");}
    return JS_UNDEFINED;
  }
  if(action==ABORT_CREATE_TARGET){
    JSValue value=JS_NewObjectClass(context,target_class);if(JS_IsException(value))return value;
    abort_target *target=js_mallocz(context,sizeof(*target));if(!target){JS_FreeValue(context,value);return JS_EXCEPTION;}
    target->state=state;target->refs=1;target->state_value=target->retained=JS_UNDEFINED;target->records=JS_NewArray(context);
    if(JS_IsException(target->records)){js_free(context,target);JS_FreeValue(context,value);return JS_EXCEPTION;}
    target->next=state->targets;state->targets=target;JS_SetOpaque(value,target);return value;
  }
  if(action==ABORT_CANCEL_TIMEOUT){abort_timer *timer=argc>1 ? JS_GetOpaque2(context,argv[1],timer_class) : NULL;if(!timer)return JS_EXCEPTION;timer_cancel(timer);return JS_UNDEFINED;}
  if(action==ABORT_CREATE_TIMEOUT){
    uint32_t delay=0;if(argc<3 || JS_ToUint32(context,&delay,argv[1]) || !JS_IsFunction(context,argv[2]))return JS_ThrowTypeError(context,"Invalid abort timer");
    JSValue value=JS_NewObjectClass(context,timer_class);if(JS_IsException(value))return value;
    abort_timer *timer=js_mallocz(context,sizeof(*timer));if(!timer){JS_FreeValue(context,value);return JS_EXCEPTION;}
    timer->state=state;timer->refs=1;timer->function=JS_UNDEFINED;JS_SetOpaque(value,timer);
    int prior=runtime->timer_callback_active;runtime->timer_callback_active=1;
    qaplet_code code=qaplet_timer_create(runtime,delay,timer_deliver,timer,&timer->token,NULL);int created=!code;
    if(!code)code=qaplet_timer_ref(runtime,&timer->token,0,NULL);runtime->timer_callback_active=prior;
    if(code){if(created){runtime->timer_callback_active=1;qaplet_timer_cancel(runtime,&timer->token,NULL);runtime->timer_callback_active=prior;}JS_FreeValue(context,value);return code==QAPLET_RESOURCE_LIMIT ? qaplet_node_limit_error(context) : JS_ThrowInternalError(context,"Abort timer creation failed");}
    timer->function=JS_DupValue(context,argv[2]);timer->active=1;++timer->refs;timer->next=state->timers;state->timers=timer;return value;
  }
  abort_target *target=argc>1 ? JS_GetOpaque2(context,argv[1],target_class) : NULL;if(!target)return JS_EXCEPTION;
  if(action==ABORT_TARGET_STATE){if(argc>2){JSValue old=target->state_value;target->state_value=JS_DupValue(context,argv[2]);JS_FreeValue(context,old);}return JS_DupValue(context,target->state_value);}
  if(action==ABORT_SET_SIGNAL_ROOT){
    /* This is an explicit native root for Node's observed timeout/composite
     * retention. It is intentionally not an edge of the target GC object. */
    JSValue old=target->retained;target->retained=argc>2 ? JS_DupValue(context,argv[2]) : JS_UNDEFINED;JS_FreeValue(context,old);return JS_UNDEFINED;
  }
  if(action==ABORT_GET_RECORDS)return JS_DupValue(context,target->records);
  if(action==ABORT_RESERVE_LISTENER){
    qaplet_code code=qaplet_node_listener_reserve(runtime,target->count);if(code)return qaplet_node_limit_error(context);
    JSValue value=JS_NewObjectClass(context,ticket_class);
    if(JS_IsException(value)){qaplet_node_listener_retire(runtime);return value;}
    abort_ticket *ticket=js_mallocz(context,sizeof(*ticket));
    if(!ticket){qaplet_node_listener_retire(runtime);JS_FreeValue(context,value);return JS_EXCEPTION;}
    ticket->state=state;ticket->target=target;ticket->charged=1;ticket->next=state->tickets;state->tickets=ticket;
    ++target->refs;++target->count;JS_SetOpaque(value,ticket);return value;
  }
  return JS_ThrowTypeError(context,"Invalid native event operation");
}
qaplet_code qaplet_node_abort_init(qaplet_runtime *runtime) {
  if(!runtime->node_enabled)return QAPLET_OK;
  abort_state *state=qaplet_native_alloc(runtime,sizeof(*state));if(!state)return QAPLET_MEMORY_LIMIT;
  state->runtime=runtime;runtime->node_abort_state=state;
  /* Globals are installed during synchronous creation: instance monotonic epoch. */
  pthread_mutex_lock(&runtime->mutex);int clock_ok=qaplet_clock_locked(runtime,&state->origin_ns);pthread_mutex_unlock(&runtime->mutex);
  if(!clock_ok)return QAPLET_CONTROL_FAILURE;
  pthread_once(&classes_once,classes);
  JSClassDef target={"NodeEventTargetRecords",.finalizer=target_finalizer,.gc_mark=target_mark};
  JSClassDef ticket={"NodeListenerRegistration",.finalizer=ticket_finalizer};
  JSClassDef timer={"NodeAbortTimer",.finalizer=timer_finalizer};
  if(JS_NewClass(runtime->engine,target_class,&target)<0 || JS_NewClass(runtime->engine,ticket_class,&ticket)<0 || JS_NewClass(runtime->engine,timer_class,&timer)<0)return QAPLET_MEMORY_LIMIT;
  static const char source[]=
#include "node_abort_source.h"
  ;
  JSValue function=JS_Eval(runtime->context,source,sizeof(source)-1,"qaplet:internal/event-target",JS_EVAL_TYPE_GLOBAL);
  if(JS_IsException(function))return QAPLET_MEMORY_LIMIT;
  JSValue native=JS_NewCFunction(runtime->context,abort_operation_dispatch,"",3);
  JSValue result=JS_IsException(native) ? JS_EXCEPTION : JS_Call(runtime->context,function,JS_UNDEFINED,1,&native);
  JS_FreeValue(runtime->context,native);JS_FreeValue(runtime->context,function);
  int failed=JS_IsException(result);runtime->node_abort_service=result;
  return failed ? QAPLET_MEMORY_LIMIT : QAPLET_OK;
}
void qaplet_node_abort_shutdown(qaplet_runtime *runtime) {
  abort_state *state=runtime->node_abort_state;if(!state || state->stopped)return;
  state->stopped=1;
  while(state->timers)timer_cancel(state->timers);
  while(state->tickets)ticket_retire(state->tickets);
  for(;;){abort_target *target=state->targets;while(target && JS_IsUndefined(target->retained))target=target->next;
    if(!target)break;JSValue retained=target->retained;target->retained=JS_UNDEFINED;JS_FreeValue(runtime->context,retained);}
  /* Dropping one array can collect another target. Restart from the live list,
   * rather than retaining a raw next pointer across engine finalization. */
  for(;;){abort_target *target=state->targets;while(target && JS_IsUndefined(target->records))target=target->next;
    if(!target)break;JSValue records=target->records;target->records=JS_UNDEFINED;JS_FreeValue(runtime->context,records);}
}
void qaplet_node_abort_release(qaplet_runtime *runtime) {
  JS_FreeValue(runtime->context,runtime->node_abort_service);runtime->node_abort_service=JS_UNDEFINED;
}
void qaplet_node_abort_dispose(qaplet_runtime *runtime) {
  abort_state *state=runtime->node_abort_state;if(!state)return;
  qaplet_native_free(runtime,state,sizeof(*state));runtime->node_abort_state=NULL;
}
