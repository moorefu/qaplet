/* SPDX-License-Identifier: MIT */
/* Controlled engine API probe: internal module execution promises are owned
 * by the module evaluator; ordinary user rejections remain observable. */
#include "quickjs.h"
#include <stdio.h>
#include <string.h>
#define CHECK(x) do{if(!(x)){fprintf(stderr,"module rejection boundary %d\n",__LINE__);return 1;}}while(0)
static JSValue pending[32];static unsigned count;
static void tracker(JSContext *c,JSValueConst promise,JSValueConst reason,JS_BOOL handled,void *opaque) {
  (void)reason;(void)opaque;
  for(unsigned i=0;i<count;++i)if(JS_SameValue(c,pending[i],promise)) {
    if(handled){JS_FreeValue(c,pending[i]);pending[i]=pending[--count];}return;
  }
  if(!handled && count<32)pending[count++]=JS_DupValue(c,promise);
}
static JSModuleDef *loader(JSContext *c,const char *name,void *opaque) {
  (void)opaque;
  const char source[]="throw new Error('caught synchronous module evaluation');";
  JSValue value=JS_Eval(c,source,sizeof(source)-1,name,JS_EVAL_TYPE_MODULE|JS_EVAL_FLAG_COMPILE_ONLY);
  if(JS_IsException(value))return NULL;
  JSModuleDef *module=JS_VALUE_GET_PTR(value);JS_FreeValue(c,value);return module;
}
int main(void) {
  JSRuntime *r=JS_NewRuntime();CHECK(r);JSContext *c=JS_NewContext(r);CHECK(c);
  JS_SetNodeModulePolicy(c,1);JS_SetModuleLoaderFunc(r,NULL,loader,NULL);JS_SetHostPromiseRejectionTracker(r,tracker,NULL);
  const char source[]="try{await import('failure.mjs')}catch{};globalThis.finished=true;";
  JSValue promise=JS_Eval(c,source,sizeof(source)-1,"driver.mjs",JS_EVAL_TYPE_MODULE);
  CHECK(!JS_IsException(promise));JSContext *job;
  while(JS_IsJobPending(r))CHECK(JS_ExecutePendingJob(r,&job)>=0);
  CHECK(JS_PromiseState(c,promise)==JS_PROMISE_FULFILLED && count==0);
  JSValue candidate;CHECK(!JS_GetNodeUnhandledRejection(c,&candidate));JS_FreeValue(c,candidate);
  JS_FreeValue(c,promise);
  const char user[]="Promise.reject('ordinary user rejection');";
  JSValue value=JS_Eval(c,user,sizeof(user)-1,"user.js",JS_EVAL_TYPE_GLOBAL);
  CHECK(!JS_IsException(value));JS_FreeValue(c,value);CHECK(count==1);
  JS_FreeValue(c,pending[--count]);JS_SetHostPromiseRejectionTracker(r,NULL,NULL);
  JS_FreeContext(c);JS_FreeRuntime(r);puts("internal module rejection ownership: pass");return 0;
}
