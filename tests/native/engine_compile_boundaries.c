/* SPDX-License-Identifier: MIT */
/* Controlled compiler API probe; not public Qaplet acceptance. */
#include "quickjs.h"
#include <stdio.h>
#include <string.h>

#define CHECK(c) do { if (!(c)) { fprintf(stderr,"compiler boundary line %d\n",__LINE__); return 1; } } while(0)
static unsigned loads;
static JSModuleDef *loader(JSContext *context,const char *name,void *opaque) {
  (void)opaque;(void)name;++loads;
  JS_ThrowReferenceError(context,"unavailable controlled dependency");return NULL;
}

int main(void) {
  JSRuntime *runtime=JS_NewRuntime();
  CHECK(runtime);
  JSContext *context=JS_NewContext(runtime);
  CHECK(context);
  JS_SetModuleLoaderFunc(runtime,NULL,loader,NULL);
  JS_SetNodeModulePolicy(context,1);
  const char *const names[]={"exports","require","module","__filename","__dirname"};
  const char *bad[]={"}); globalThis.escaped = true; (function(){", "const require = 1;", "export const value = 1;", "await 1;", "return )", "'use strict'; with({}){}"};
  const char *good[]={"function nested(){return Error;} return nested;", "return ()=>globalThis;", "return class Example {method(){return Object;}};", "return 42;", "const value = 1; return value;", "'use strict'; return this;", "return new.target;", "var require; return arguments.length;", "// comment", "/* } */ return 42;"};
  for(unsigned cycle=0;cycle<128;++cycle) {
    for(unsigned i=0;i<sizeof(bad)/sizeof(*bad);++i) {
      JSCompileOutcome outcome;
      JSValue value=JS_CompileFunctionBody(context,bad[i],strlen(bad[i]),"body.cjs",5,names,&outcome);
      CHECK(JS_IsException(value) && outcome==JS_COMPILE_SYNTAX_ERROR);
      JS_FreeValue(context,JS_GetException(context));
    }
    for(unsigned i=0;i<sizeof(good)/sizeof(*good);++i) {
      JSCompileOutcome outcome;
      JSValue value=JS_CompileFunctionBody(context,good[i],strlen(good[i]),"body.cjs",5,names,&outcome);
      CHECK(!JS_IsException(value) && outcome==JS_COMPILE_OK && JS_IsFunction(context,value));
      JS_FreeValue(context,value);
    }
    JS_RunGC(runtime);
    const char *module="import './missing.mjs'; globalThis.syntaxProbeEffect=true; export const value=1;";
    CHECK(JS_CheckModuleSyntax(context,module,strlen(module),"same.mjs")==JS_COMPILE_OK);
    CHECK(!loads);
    const char *broken="export const value = ;";
    CHECK(JS_CheckModuleSyntax(context,broken,strlen(broken),"same.mjs")==JS_COMPILE_SYNTAX_ERROR);
    JS_FreeValue(context,JS_GetException(context));
  }
  const char *module="globalThis.compiledModuleEffect=true; export const value=42;";
  JSValue compiled=JS_Eval(context,module,strlen(module),"same.mjs",JS_EVAL_TYPE_MODULE|JS_EVAL_FLAG_COMPILE_ONLY);
  CHECK(!JS_IsException(compiled) && !loads);
  JSValue promise=JS_EvalFunction(context,compiled);
  CHECK(!JS_IsException(promise));JS_FreeValue(context,promise);
  JSContext *job_context;while(JS_IsJobPending(runtime))CHECK(JS_ExecutePendingJob(runtime,&job_context)>=0);
  promise=JS_LoadModule(context,"driver.mjs","same.mjs");CHECK(!JS_IsException(promise));
  while(JS_IsJobPending(runtime))CHECK(JS_ExecutePendingJob(runtime,&job_context)>=0);
  CHECK(JS_PromiseState(context,promise)==JS_PROMISE_FULFILLED && !loads);
  JSValue space=JS_PromiseResult(context,promise),answer=JS_GetPropertyStr(context,space,"value");int32_t number=0;
  CHECK(!JS_ToInt32(context,&number,answer)&&number==42);
  JS_FreeValue(context,answer);JS_FreeValue(context,space);JS_FreeValue(context,promise);
  const char observation[]="compiledModuleEffect===true && typeof syntaxProbeEffect==='undefined'";
  JSValue observed=JS_Eval(context,observation,sizeof(observation)-1,"observe.js",JS_EVAL_TYPE_GLOBAL);
  CHECK(!JS_IsException(observed)&&JS_ToBool(context,observed)==1);JS_FreeValue(context,observed);
  JSValue escaped=JS_Eval(context,"typeof escaped",14,"observe.js",JS_EVAL_TYPE_GLOBAL);
  const char *text=JS_ToCString(context,escaped);
  CHECK(text && !strcmp(text,"undefined"));
  JS_FreeCString(context,text);JS_FreeValue(context,escaped);
  JSCompileOutcome outcome;
  const char *body="return arguments.length === 5 && exports === this && new.target === undefined;";
  JSValue function=JS_CompileFunctionBody(context,body,strlen(body),"call.cjs",5,names,&outcome);
  CHECK(!JS_IsException(function));
  JSValue object=JS_NewObject(context),args[5]={object,JS_UNDEFINED,JS_UNDEFINED,JS_UNDEFINED,JS_UNDEFINED};
  JSValue result=JS_Call(context,function,object,5,args);
  CHECK(!JS_IsException(result) && JS_ToBool(context,result)==1);
  JS_FreeValue(context,result);JS_FreeValue(context,function);JS_FreeValue(context,object);
  JS_SetMemoryLimit(runtime,1);
  function=JS_CompileFunctionBody(context,"return 1;",9,"oom.cjs",5,names,&outcome);
  CHECK(JS_IsException(function) && outcome==JS_COMPILE_FAILURE);
  JS_FreeValue(context,JS_GetException(context));
  JS_SetMemoryLimit(runtime,(size_t)-1);
  JS_FreeContext(context);JS_FreeRuntime(runtime);
  puts("compiler body boundary: pass");
  return 0;
}
