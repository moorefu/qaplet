/* SPDX-License-Identifier: MIT */
/* Controlled actual interrupt failure followed by plain-JS reentry; no later
 * application termination request is allowed to mask missing Core publication. */
#include "quickjs.h"
#include <stdio.h>
#include <string.h>
static int requested;
static int interrupt(JSRuntime *r,void *o){(void)r;(void)o;requested=1;return 1;}
static JSTerminationReason core(JSRuntime *r,void *o){(void)r;(void)o;return requested?JS_TERMINATION_CORE:JS_TERMINATION_NONE;}
int main(void){
 JSRuntime *r=JS_NewRuntime();JSContext *c=JS_NewContext(r);JSValue g=JS_GetGlobalObject(c);JS_SetPropertyStr(c,g,"S",JS_NewString(c,"start"));
 const char *source="try{for(;;){}}catch{S+='catch'}finally{S+='finally'}";JSValue compiled=JS_Eval(c,source,strlen(source),"interrupt.js",JS_EVAL_FLAG_COMPILE_ONLY);
 JS_SetHostTerminationHandler(r,core,NULL);JS_SetInterruptHandler(r,interrupt,NULL);JSValue value=JS_EvalFunction(c,compiled);int initial_exception=JS_IsException(value);JS_FreeValue(c,value);unsigned before=JS_GetTerminationReason(r);
 JS_SetUncatchableException(c,0);source="S+='reentry'";value=JS_Eval(c,source,strlen(source),"reentry.js",0);int rejected=JS_IsException(value);JS_FreeValue(c,value);
 value=JS_GetPropertyStr(c,g,"S");const char *text=JS_ToCString(c,value);int pass=requested&&initial_exception&&before==JS_TERMINATION_CORE&&rejected&&!strcmp(text,"start");
 printf("interrupt_reentry initial_exception=%d reason_before_reentry=%u reentry_exception=%d state=%s pass=%d\n",initial_exception,before,rejected,text,pass);
 JS_FreeCString(c,text);JS_FreeValue(c,value);JS_FreeValue(c,g);JS_FreeContext(c);JS_FreeRuntime(r);return pass?0:1;
}
