/* SPDX-License-Identifier: MIT */
/* Controlled engine seam. Plain global strings are read without invoking JS. */
#include "quickjs.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
static int mode;
#ifdef QAPLET_TERMINATION_PROBE
static int armed;
static JSTerminationReason core(JSRuntime *r,void *opaque){(void)r;(void)opaque;return armed?JS_TERMINATION_CORE:JS_TERMINATION_NONE;}
static JSValue arm(JSContext *c,JSValueConst self,int argc,JSValueConst *argv){(void)c;(void)self;(void)argc;(void)argv;armed=1;return JS_UNDEFINED;}
static int lifetime(void){
  JSRuntime *r=JS_NewRuntime(),*other=JS_NewRuntime();JSContext *c=JS_NewContext(r),*survivor=JS_NewContext(other);int failed=0;
  JSValue g=JS_GetGlobalObject(c);JS_SetPropertyStr(c,g,"S",JS_NewString(c,"start"));JS_SetPropertyStr(c,g,"arm",JS_NewCFunction(c,arm,"arm",0));
  JS_SetHostTerminationHandler(r,core,NULL);const char *source="try{arm();S+='tail'}catch{S+='catch'}finally{S+='finally'}";
  JSValue v=JS_Eval(c,source,strlen(source),"core.js",0);failed|=!JS_IsException(v);JS_FreeValue(c,v);
  failed|=JS_GetTerminationReason(r)!=JS_TERMINATION_CORE;JS_RequestTermination(r,JS_TERMINATION_APPLICATION);
  JS_SetUncatchableException(c,0);JS_SetHostTerminationHandler(r,NULL,NULL);
  v=JS_Eval(c,"S+='reentry'",12,"reentry.js",0);failed|=!JS_IsException(v);JS_FreeValue(c,v);
  failed|=JS_GetTerminationReason(r)!=JS_TERMINATION_CORE;v=JS_GetPropertyStr(c,g,"S");const char *text=JS_ToCString(c,v);failed|=strcmp(text,"start")!=0;
  JS_FreeCString(c,text);JS_FreeValue(c,v);JS_FreeValue(c,g);
  v=JS_Eval(survivor,"21*2",4,"survivor.js",0);int32_t answer=0;failed|=JS_ToInt32(survivor,&answer,v)||answer!=42;JS_FreeValue(survivor,v);
  JS_FreeContext(c);JS_FreeRuntime(r);JS_FreeContext(survivor);JS_FreeRuntime(other);
  printf("core_lifetime first_cause_sticky=1 no_reentry_js=1 second_runtime_alive=1 pass=%d\n",!failed);return failed;
}
#endif
static JSModuleDef *load(JSContext *c,const char *name,void *opaque){
  (void)opaque;if(strcmp(name,"dep"))return NULL;
  const char *source="await 0;end();S+='|dependency'";
  JSValue value=JS_Eval(c,source,strlen(source),name,JS_EVAL_TYPE_MODULE|JS_EVAL_FLAG_COMPILE_ONLY);
  if(JS_IsException(value))return NULL;
  JSModuleDef *module=JS_VALUE_GET_PTR(value);JS_FreeValue(c,value);return module;
}
static JSValue end(JSContext *c,JSValueConst self,int argc,JSValueConst *argv){
  (void)self;(void)argc;(void)argv;
#ifdef QAPLET_TERMINATION_PROBE
  if(mode==2)return JS_Terminate(c,JS_TERMINATION_APPLICATION);
#endif
  JS_ThrowInternalError(c,"ordinary probe");
  if(mode)JS_SetUncatchableException(c,1);
  return JS_EXCEPTION;
}
static const char *cases[]={
 "try{end();S+='|tail'}catch{S+='|catch'}finally{S+='|finally'}S+='|outer'",
 "function f(){try{end();S+='|tail'}finally{S+='|finally'}}f();S+='|outer'",
 "(async()=>{try{end();S+='|tail'}catch{S+='|catch'}finally{S+='|finally'}})();S+='|outer'",
 "(async()=>{await 0;try{end();S+='|tail'}catch{S+='|catch'}finally{S+='|finally'}})();S+='|scheduled'",
 "new Promise(()=>{try{end();S+='|tail'}finally{S+='|finally'}}).catch(()=>S+='|reject');S+='|outer'",
 "Promise.resolve().then(()=>{try{end();S+='|tail'}finally{S+='|finally'}}).catch(()=>S+='|catch').finally(()=>S+='|finally');S+='|scheduled'",
 "try{throw 1}catch{S+='|entered';end();S+='|tail'}finally{S+='|finally'}S+='|outer'",
 "try{S+='|entered'}finally{end();S+='|tail'}S+='|outer'",
 "(async function*(){try{end();S+='|tail'}finally{S+='|finally'}})().next();S+='|outer'",
 "(async function*(){await 0;try{end();S+='|tail'}finally{S+='|finally'}})().next().catch(()=>S+='|catch');S+='|scheduled'",
 "let p=new Proxy(function(){},{apply(){end();S+='|trap'}});try{p()}catch{S+='|catch'}finally{S+='|finally'}S+='|outer'",
 "let o={get x(){end();S+='|getter'}};try{o.x}catch{S+='|catch'}finally{S+='|finally'}S+='|outer'",
 "Array.from([1],()=>{end();S+='|callback'});S+='|outer'",
 "Promise.resolve({then(){end();S+='|then'}}).catch(()=>S+='|catch');S+='|scheduled'",
 "try{await 0;end();S+='|tail'}catch{S+='|catch'}finally{S+='|finally'}S+='|outer'",
 "try{await(async()=>{end();S+='|tail'})()}catch{S+='|catch'}finally{S+='|finally'}S+='|outer'",
 "try{await import('dep')}catch{S+='|catch'}finally{S+='|finally'}S+='|outer'",
 "import 'dep';S+='|outer'"
};
int main(int argc,char **argv){
  if(argc!=2)return 2;mode=atoi(argv[1]);int failures=0;
  for(unsigned i=0;i<sizeof(cases)/sizeof(*cases);++i){
    JSRuntime *r=JS_NewRuntime();JSContext *c=JS_NewContext(r);JSValue g=JS_GetGlobalObject(c);
    JS_SetModuleLoaderFunc(r,NULL,load,NULL);
    JS_SetPropertyStr(c,g,"S",JS_NewString(c,"start"));JS_SetPropertyStr(c,g,"end",JS_NewCFunction(c,end,"end",0));
    JSValue v=JS_Eval(c,cases[i],strlen(cases[i]),"termination-probe.js",i>=14?JS_EVAL_TYPE_MODULE:0);JS_FreeValue(c,v);
    for(unsigned jobs=0;jobs<32&&JS_IsJobPending(r);++jobs){JSContext *jc=NULL;int result=JS_ExecutePendingJob(r,&jc);if(result<0){JSValue e=JS_GetException(jc?jc:c);JS_FreeValue(c,e);}}
    v=JS_GetPropertyStr(c,g,"S");const char *s=JS_ToCString(c,v);
    const char *expected=i==3||i==5||i==9||i==13?"start|scheduled":i==6||i==7?"start|entered":"start";
    int ok=mode==0?(i==7||i==12||i==17?!strcmp(s,expected):strcmp(s,expected)!=0):!strcmp(s,expected);failures+=!ok;
    printf("case=%u mode=%d state=%s expected=%s pass=%d host_alive=1\n",i,mode,s,expected,ok);
    JS_FreeCString(c,s);JS_FreeValue(c,v);JS_FreeValue(c,g);JS_FreeContext(c);JS_FreeRuntime(r);
  }
#ifdef QAPLET_TERMINATION_PROBE
  if(mode==2)failures+=lifetime();
#endif
  return failures?1:0;
}
