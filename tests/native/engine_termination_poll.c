/* SPDX-License-Identifier: MIT */
/* Controlled engine-only proof: the ordinary interrupt cadence publishes Core
 * into the durable channel before catch/finally/Promise continuations run. */
#include "quickjs.h"
#include <stdio.h>
#include <string.h>
static int requested,interrupted;
static int interrupt(JSRuntime *r,void *opaque){(void)r;(void)opaque;interrupted=requested=1;return 1;}
static JSTerminationReason core(JSRuntime *r,void *opaque){(void)r;(void)opaque;return requested?JS_TERMINATION_CORE:JS_TERMINATION_NONE;}
static int scenario(int job){
 requested=interrupted=0;int failed=0;JSRuntime *r=JS_NewRuntime();JSContext *c=JS_NewContext(r);JSValue g=JS_GetGlobalObject(c);JS_SetPropertyStr(c,g,"S",JS_NewString(c,"start"));
 const char *loop="try{for(;;){}}catch{S+='catch'}finally{S+='finally'}S+='tail'";
 const char *promise="Promise.resolve().then(()=>{try{for(;;){}}catch{S+='catch'}finally{S+='finally'}S+='tail'}).catch(()=>S+='rejection').then(()=>S+='queued')";
 JSValue compiled=JS_Eval(c,job?promise:loop,strlen(job?promise:loop),"poll-core.js",job?0:JS_EVAL_FLAG_COMPILE_ONLY);failed|=JS_IsException(compiled);
 JS_SetHostTerminationHandler(r,core,NULL);JS_SetInterruptHandler(r,interrupt,NULL);
 if(job){JS_FreeValue(c,compiled);JSContext *jc=NULL;failed|=JS_ExecutePendingJob(r,&jc)>=0;}
 else{JSValue value=JS_EvalFunction(c,compiled);failed|=!JS_IsException(value);JS_FreeValue(c,value);}
 unsigned cause_after_interrupt=JS_GetTerminationReason(r);failed|=!interrupted || cause_after_interrupt!=JS_TERMINATION_CORE;
 JS_RequestTermination(r,JS_TERMINATION_APPLICATION);JS_SetUncatchableException(c,0);
 for(unsigned i=0;i<3;++i){JSContext *jc=NULL;failed|=JS_ExecutePendingJob(r,&jc)>=0;}
 JSValue value=JS_Eval(c,"S+='reentry'",12,"reentry.js",0);int reentry_exception=JS_IsException(value);failed|=!reentry_exception;JS_FreeValue(c,value);
 value=JS_GetPropertyStr(c,g,"S");const char *s=JS_ToCString(c,value);failed|=strcmp(s,"start")!=0;printf("poll_boundary job=%d cause_after_interrupt=%u reentry_exception=%d state=%s\n",job,cause_after_interrupt,reentry_exception,s);JS_FreeCString(c,s);JS_FreeValue(c,value);JS_FreeValue(c,g);
 unsigned final_cause=JS_GetTerminationReason(r);failed|=final_cause!=JS_TERMINATION_CORE;printf("poll_first_cause job=%d final_reason=%u\n",job,final_cause);JS_FreeContext(c);JS_FreeRuntime(r);
 printf("poll_core job=%d actual_interrupt=%d no_catch_finally_rejection_queued_or_reentry=%d pass=%d\n",job,interrupted,!failed,!failed);return failed;
}
int main(void){int failed=scenario(0);failed|=scenario(1);return failed;}
