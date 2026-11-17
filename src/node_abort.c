/* SPDX-License-Identifier: MIT */
#include "node_abort.h"
#include "node_resources.h"
#include <string.h>

typedef struct abort_state abort_state;
typedef struct abort_target abort_target;
typedef struct abort_ticket abort_ticket;
struct abort_state { qaplet_runtime *runtime; abort_target *targets; abort_ticket *tickets; int stopped; };
struct abort_target { abort_state *state; abort_target *next; JSValue records; uint64_t count; unsigned refs; };
struct abort_ticket { abort_state *state; abort_target *target; abort_ticket *next; int charged; };
static JSClassID target_class,ticket_class;
static pthread_once_t classes_once=PTHREAD_ONCE_INIT;
static void classes(void) { JS_NewClassID(&target_class);JS_NewClassID(&ticket_class); }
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
  abort_target *target=JS_GetOpaque(value,target_class);if(target)JS_MarkValue(engine,target->records,mark);
}
static void target_finalizer(JSRuntime *engine,JSValue value) {
  abort_target *target=JS_GetOpaque(value,target_class);if(!target)return;
  abort_target **at=&target->state->targets;while(*at && *at!=target)at=&(*at)->next;
  if(*at)*at=target->next;
  for(abort_ticket *ticket=target->state->tickets,*next;ticket;ticket=next){next=ticket->next;if(ticket->target==target)ticket_retire(ticket);}
  JS_FreeValueRT(engine,target->records);target->records=JS_UNDEFINED;target_release(engine,target);
}
static JSValue throw_job(JSContext *context,int argc,JSValueConst *argv) { return JS_Throw(context,JS_DupValue(context,argc ? argv[0] : JS_UNDEFINED)); }
static JSValue helper(JSContext *context,JSValueConst self,int argc,JSValueConst *argv) {
  (void)self;qaplet_runtime *runtime=JS_GetContextOpaque(context);abort_state *state=runtime->node_abort_state;
  int action=-1;if(!argc || JS_ToInt32(context,&action,argv[0]))return JS_EXCEPTION;
  if(action==4)return JS_NewBool(context,!state->stopped && !qaplet_execution_check(runtime));
  if(action==5){uint64_t now=0;pthread_mutex_lock(&runtime->mutex);int ok=qaplet_clock_locked(runtime,&now);pthread_mutex_unlock(&runtime->mutex);return ok ? JS_NewFloat64(context,(double)now/1000000) : JS_EXCEPTION;}
  if(action==6){if(argc<2)return JS_UNDEFINED;return JS_EnqueueJob(context,throw_job,1,&argv[1])<0 ? JS_EXCEPTION : JS_UNDEFINED;}
  if(action==3){abort_ticket *ticket=argc>1 ? JS_GetOpaque2(context,argv[1],ticket_class) : NULL;if(!ticket)return JS_EXCEPTION;ticket_retire(ticket);return JS_UNDEFINED;}
  if(state->stopped || qaplet_execution_check(runtime))return JS_ThrowTypeError(context,"Application stopped");
  if(action==0){
    JSValue value=JS_NewObjectClass(context,target_class);if(JS_IsException(value))return value;
    abort_target *target=js_mallocz(context,sizeof(*target));if(!target){JS_FreeValue(context,value);return JS_EXCEPTION;}
    target->state=state;target->refs=1;target->records=JS_NewArray(context);
    if(JS_IsException(target->records)){js_free(context,target);JS_FreeValue(context,value);return JS_EXCEPTION;}
    target->next=state->targets;state->targets=target;JS_SetOpaque(value,target);return value;
  }
  abort_target *target=argc>1 ? JS_GetOpaque2(context,argv[1],target_class) : NULL;if(!target)return JS_EXCEPTION;
  if(action==1)return JS_DupValue(context,target->records);
  if(action==2){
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
  pthread_once(&classes_once,classes);
  JSClassDef target={"NodeEventTargetRecords",.finalizer=target_finalizer,.gc_mark=target_mark};
  JSClassDef ticket={"NodeListenerRegistration",.finalizer=ticket_finalizer};
  if(JS_NewClass(runtime->engine,target_class,&target)<0 || JS_NewClass(runtime->engine,ticket_class,&ticket)<0)return QAPLET_MEMORY_LIMIT;
  static const char source[]=
#include "node_abort_source.h"
  ;
  JSValue function=JS_Eval(runtime->context,source,sizeof(source)-1,"qaplet:internal/event-target",JS_EVAL_TYPE_GLOBAL);
  if(JS_IsException(function))return QAPLET_MEMORY_LIMIT;
  JSValue native=JS_NewCFunction(runtime->context,helper,"",3);
  JSValue result=JS_IsException(native) ? JS_EXCEPTION : JS_Call(runtime->context,function,JS_UNDEFINED,1,&native);
  JS_FreeValue(runtime->context,native);JS_FreeValue(runtime->context,function);
  int failed=JS_IsException(result);JS_FreeValue(runtime->context,result);
  return failed ? QAPLET_MEMORY_LIMIT : QAPLET_OK;
}
void qaplet_node_abort_shutdown(qaplet_runtime *runtime) {
  abort_state *state=runtime->node_abort_state;if(!state || state->stopped)return;
  state->stopped=1;
  while(state->tickets)ticket_retire(state->tickets);
  /* Dropping one array can collect another target. Restart from the live list,
   * rather than retaining a raw next pointer across engine finalization. */
  for(;;){abort_target *target=state->targets;while(target && JS_IsUndefined(target->records))target=target->next;
    if(!target)break;JSValue records=target->records;target->records=JS_UNDEFINED;JS_FreeValue(runtime->context,records);}
}
void qaplet_node_abort_dispose(qaplet_runtime *runtime) {
  abort_state *state=runtime->node_abort_state;if(!state)return;
  qaplet_native_free(runtime,state,sizeof(*state));runtime->node_abort_state=NULL;
}
