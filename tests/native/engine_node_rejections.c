/* SPDX-License-Identifier: MIT */
/* Controlled engine API/lifetime proof; not a Qaplet public C acceptance. */
#include "quickjs.h"
#include <stdio.h>
#include <string.h>
#define CHECK(x) do{if(!(x)){fprintf(stderr,"node candidate boundary %d\n",__LINE__);return 1;}}while(0)
static unsigned rejected,handled;
static void tracker(JSContext *c,JSValueConst promise,JSValueConst reason,JS_BOOL is_handled,void *opaque){
 (void)c;(void)promise;(void)reason;(void)opaque;if(is_handled)++handled;else ++rejected;
}
static int evaluate(JSContext *c,const char *source){JSValue value=JS_Eval(c,source,strlen(source),"candidate.js",JS_EVAL_TYPE_GLOBAL);int failed=JS_IsException(value);JS_FreeValue(c,value);return failed;}
static int first(JSContext *c,int expected){JSValue reason;int32_t number=0;int found=JS_GetNodeUnhandledRejection(c,&reason);int failed=!found||JS_ToInt32(c,&number,reason)||number!=expected;JS_FreeValue(c,reason);return failed;}
static int heap_lifetime(void){
 JSRuntime *r=JS_NewRuntime();CHECK(r);JSContext *c=JS_NewContext(r);CHECK(c);JS_SetNodeModulePolicy(c,1);
 JSMemoryUsage before,held,released;JS_RunGC(r);JS_ComputeMemoryUsage(r,&before);
 CHECK(!evaluate(c,"for(let i=0;i<64;i++)Promise.reject({text:'x'.repeat(2048)});"));JS_RunGC(r);JS_ComputeMemoryUsage(r,&held);JSValue reason;
 CHECK(JS_GetNodeUnhandledRejection(c,&reason));JS_FreeValue(c,reason);CHECK(held.malloc_size>before.malloc_size+65536);
 JS_ClearNodeUnhandledRejections(c);JS_RunGC(r);JS_ComputeMemoryUsage(r,&released);CHECK(held.malloc_size>released.malloc_size+65536);
 JS_SetMemoryLimit(r,0);JSValue functions[2];JSValue promise=JS_NewPromiseCapability(c,functions);CHECK(JS_IsException(promise));JS_FreeValue(c,JS_GetException(c));JS_SetMemoryLimit(r,(size_t)-1);
 JS_FreeContext(c);JS_FreeRuntime(r);return 0;
}
static int report_and_late(void) {
 JSRuntime *runtime=JS_NewRuntime();CHECK(runtime);
 JSContext *context=JS_NewContext(runtime);CHECK(context);
 JS_SetNodeModulePolicy(context,1);
 static const char source[]="globalThis.p=Promise.reject(11);p;";
 JSValue original=JS_Eval(context,source,sizeof(source)-1,
                          "rejections.js",JS_EVAL_TYPE_GLOBAL);
 CHECK(!JS_IsException(original));
 uint64_t cutoff=JS_BeginNodeRejectionBatch(context), sequence=0;
 CHECK(!evaluate(context,"Promise.reject(22)"));
 CHECK(JS_NodeRejectionReady(context,0,cutoff) && !JS_NodeRejectionReady(context,1,UINT64_MAX));
 JSValue promise,reason;
 JS_TakeNodeRejection(context,0,cutoff,&promise,&reason,&sequence);
 int32_t value=0;
 CHECK(sequence==cutoff && JS_SameValue(context,promise,original));
 CHECK(!JS_ToInt32(context,&value,reason) && value==11);
 JS_FreeValue(context,promise);JS_FreeValue(context,reason);
 CHECK(!JS_NodeRejectionReady(context,0,cutoff) && JS_NodeRejectionReady(context,0,UINT64_MAX));
 CHECK(!evaluate(context,"p.catch(()=>{}); p.catch(()=>{});"));
 CHECK(JS_NodeRejectionReady(context,1,UINT64_MAX));
 JS_TakeNodeRejection(context,1,UINT64_MAX,&promise,&reason,&sequence);
 CHECK(sequence==cutoff && JS_SameValue(context,promise,original) && JS_IsUndefined(reason));
 CHECK(!JS_NodeRejectionReady(context,1,UINT64_MAX));
 JS_FreeValue(context,promise);JS_FreeValue(context,reason);JS_FreeValue(context,original);
 JS_ClearNodeUnhandledRejections(context);
 JSContext *job;while(JS_IsJobPending(runtime))CHECK(JS_ExecutePendingJob(runtime,&job)>=0);
 JSMemoryUsage held,released;
 CHECK(!evaluate(context,"for(let i=0;i<64;i++)Promise.reject({text:'z'.repeat(2048)});"));
 JS_RunGC(runtime);JS_ComputeMemoryUsage(runtime,&held);
 while(JS_NodeRejectionReady(context,0,UINT64_MAX)){
  JS_TakeNodeRejection(context,0,UINT64_MAX,&promise,&reason,&sequence);
  JS_FreeValue(context,promise);JS_FreeValue(context,reason);
 }
 JS_RunGC(runtime);JS_ComputeMemoryUsage(runtime,&released);
 CHECK(held.malloc_size>released.malloc_size+65536);
 JS_SetNodeModulePolicy(context,0);
 CHECK(!evaluate(context,"Promise.reject(33)") && !JS_NodeRejectionReady(context,0,UINT64_MAX));
 JS_FreeContext(context);JS_FreeRuntime(runtime);
 return 0;
}
int main(void){
 for(unsigned cycle=0;cycle<128;++cycle){
  JSRuntime *r=JS_NewRuntime();CHECK(r);JSContext *a=JS_NewContext(r),*b=JS_NewContext(r),*legacy=JS_NewContext(r);CHECK(a&&b&&legacy);
  JS_SetNodeModulePolicy(a,1);JS_SetNodeModulePolicy(b,1);JS_SetHostPromiseRejectionTracker(r,tracker,NULL);
  CHECK(!evaluate(a,"globalThis.first=Promise.reject(11);globalThis.second=Promise.reject(22);"));CHECK(!first(a,11));
  CHECK(!evaluate(b,"Promise.reject(33);"));CHECK(!first(b,33));
  CHECK(!evaluate(a,"first.catch(()=>{});"));CHECK(!first(a,22));
  CHECK(!evaluate(a,"delete globalThis.first;delete globalThis.second;"));
  JS_RunGC(r);CHECK(!first(a,22)&&!first(b,33));
  JS_ClearNodeUnhandledRejections(a);JSValue reason;CHECK(!JS_GetNodeUnhandledRejection(a,&reason));JS_FreeValue(a,reason);CHECK(!first(b,33));
  JS_ClearNodeUnhandledRejections(b);JS_RunGC(r);
  CHECK(!evaluate(a,"Promise.reject(undefined);"));CHECK(JS_GetNodeUnhandledRejection(a,&reason)&&JS_IsUndefined(reason));JS_FreeValue(a,reason);JS_ClearNodeUnhandledRejections(a);
  /* Rejection bookkeeping itself must work with no further heap allocation. */
  JSValue resolving[2];JSValue promise=JS_NewPromiseCapability(a,resolving);CHECK(!JS_IsException(promise));
  JS_SetMemoryLimit(r,0);JSValue argument=JS_NewInt32(a,44);JSValue result=JS_Call(a,resolving[1],JS_UNDEFINED,1,&argument);CHECK(!JS_IsException(result)&&!first(a,44));JS_FreeValue(a,result);
  JS_ClearNodeUnhandledRejections(a);CHECK(!JS_GetNodeUnhandledRejection(a,&reason));JS_FreeValue(a,reason);JS_SetMemoryLimit(r,(size_t)-1);
  JS_FreeValue(a,resolving[0]);JS_FreeValue(a,resolving[1]);JS_FreeValue(a,promise);
  /* Ordinary non-opt-in contexts still deliver the original tracker events. */
  unsigned before=rejected;CHECK(!evaluate(legacy,"Promise.reject(55);"));CHECK(rejected==before+1&&!JS_GetNodeUnhandledRejection(legacy,&reason));JS_FreeValue(legacy,reason);
  JSContext *job;while(JS_IsJobPending(r))CHECK(JS_ExecutePendingJob(r,&job)>=0);
  JS_SetHostPromiseRejectionTracker(r,NULL,NULL);JS_FreeContext(a);JS_FreeContext(b);JS_FreeContext(legacy);JS_FreeRuntime(r);
 }
 /* Runtime teardown must also remove candidate roots after host Context close. */
 JSRuntime *r=JS_NewRuntime();CHECK(r);JSContext *c=JS_NewContext(r);CHECK(c);JS_SetNodeModulePolicy(c,1);CHECK(!evaluate(c,"Promise.reject({retained:true});"));JS_FreeContext(c);JS_FreeRuntime(r);
 CHECK(handled>=128&&!heap_lifetime()&&!report_and_late());puts("Node intrusive rejection candidates and late events: pass");return 0;
}
