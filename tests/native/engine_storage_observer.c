/* Controlled pinned-engine API probe; not ordinary Node-platform evidence. */
#include "quickjs.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

typedef struct { size_t current; unsigned retired; } owner;
typedef struct {
  JSRuntime *rt; JSContext *ctx; JSValue held[16]; unsigned count;
  owner state;
} fixture;
static void changed(JSRuntime *rt, void *opaque, size_t capacity) {
  (void)rt; owner *s=opaque; s->current=capacity; if(!capacity) ++s->retired;
}
static int setup(fixture *f) {
  memset(f,0,sizeof(*f));
  f->rt=JS_NewRuntime(); if(!f->rt)return 0;
  JS_SetMemoryLimit(f->rt,64u*1024u*1024u);
  f->ctx=JS_NewContext(f->rt); return f->ctx!=NULL;
}
static int hold(fixture *f,JSValue value) {
  if(f->count>=16)abort(); unsigned i=f->count++; f->held[i]=value; return i;
}
static int expression(fixture *f,const char *source) {
  return hold(f,JS_Eval(f->ctx,source,strlen(source),"engine-storage-probe",JS_EVAL_TYPE_GLOBAL));
}
static void drop(fixture *f,int i) {
  JS_FreeValue(f->ctx,f->held[i]);f->held[i]=JS_UNDEFINED;
}
static void clear_exception(fixture *f) {
  JSValue e=JS_GetException(f->ctx);JS_FreeValue(f->ctx,e);
}
static void finish(fixture *f) {
  if(f->ctx){for(unsigned i=0;i<f->count;i++)JS_FreeValue(f->ctx,f->held[i]);JS_FreeContext(f->ctx);}
  if(f->rt)JS_FreeRuntime(f->rt);
}
static int observe(fixture *f,int i) {
  JSArrayBufferStorageInfo info;
  if(JS_GetArrayBufferStorageInfo(f->ctx,f->held[i],&info))return 0;
  f->state.current=info.capacity;
  return JS_ObserveArrayBufferStorage(f->ctx,f->held[i],changed,&f->state)==0;
}
static int matches(fixture *f,int i) {
  JSArrayBufferStorageInfo info;
  return !JS_GetArrayBufferStorageInfo(f->ctx,f->held[i],&info) &&
    info.observer==changed && info.opaque==&f->state && info.capacity==f->state.current;
}
static int method(fixture *f,int i,const char *name,int has_arg,int length) {
  JSValue fn=JS_GetPropertyStr(f->ctx,f->held[i],name),arg=JS_NewInt32(f->ctx,length);
  JSValue result=JS_Call(f->ctx,fn,f->held[i],has_arg,has_arg?&arg:NULL);
  JS_FreeValue(f->ctx,fn);JS_FreeValue(f->ctx,arg);return hold(f,result);
}
#define REQUIRE(c) do { if(!(c)){fprintf(stderr,"failed:%s:%d\n",__func__,__LINE__);ok=0;goto done;} }while(0)
static int full_view(fixture *f,int buffer) {
  JSValue args[]={f->held[buffer],JS_UNDEFINED,JS_UNDEFINED};
  return hold(f,JS_NewTypedArray(f->ctx,3,args,JS_TYPED_ARRAY_UINT8));
}
static int view_length_is(fixture *f,int view,int expected) {
  JSValue value=JS_GetPropertyStr(f->ctx,f->held[view],"byteLength");
  int32_t n;
  int matches_length=JS_IsNumber(value) && !JS_ToInt32(f->ctx,&n,value) && n==expected;
  JS_FreeValue(f->ctx,value);
  return matches_length;
}
static int aliases(void) {
  fixture f;int ok=1;REQUIRE(setup(&f));
  int b=expression(&f,"new ArrayBuffer(8)"); REQUIRE(!JS_IsException(f.held[b]) && observe(&f,b));
  int sibling=expression(&f,"new ArrayBuffer(8)");REQUIRE(!JS_IsException(f.held[sibling]));
  int view=full_view(&f,b);
  REQUIRE(!JS_IsException(f.held[view]));size_t capacity=f.state.current;
  drop(&f,b);JS_RunGC(f.rt);REQUIRE(f.state.current==capacity && !f.state.retired);
  drop(&f,view);JS_RunGC(f.rt);REQUIRE(!f.state.current && f.state.retired==1);
  JSArrayBufferStorageInfo info;REQUIRE(!JS_GetArrayBufferStorageInfo(f.ctx,f.held[sibling],&info));
done: finish(&f);return ok;
}
static int resize_and_detach(void) {
  fixture f;int ok=1;REQUIRE(setup(&f));
  int b=expression(&f,"new ArrayBuffer(8,{maxByteLength:1024})");
  REQUIRE(!JS_IsException(f.held[b]) && observe(&f,b));
  int lengths[]={32,1,0};
  for(unsigned i=0;i<3;i++){
    int value=method(&f,b,"resize",1,lengths[i]);REQUIRE(!JS_IsException(f.held[value]));
    REQUIRE(matches(&f,b) && f.state.current>0 && !f.state.retired);drop(&f,value);
  }
  JS_DetachArrayBuffer(f.ctx,f.held[b]);REQUIRE(!f.state.current && f.state.retired==1);
  drop(&f,b);REQUIRE(f.state.retired==1);
done: finish(&f);return ok;
}
static int transfer(const char *name,int length,int immutable) {
  fixture f;int ok=1;REQUIRE(setup(&f));
  int b=expression(&f,"new ArrayBuffer(8,{maxByteLength:1024})");
  REQUIRE(!JS_IsException(f.held[b]) && observe(&f,b));
  int view=full_view(&f,b);
  REQUIRE(!JS_IsException(f.held[view]));
  REQUIRE(view_length_is(&f,view,8));
  int value=method(&f,b,name,length>=0,length);
  REQUIRE(!JS_IsException(f.held[value]) && matches(&f,value));
  REQUIRE(JS_IsImmutableArrayBuffer(f.held[value])==immutable);
  REQUIRE(view_length_is(&f,view,0));
  drop(&f,view);
  REQUIRE(f.state.current>0 && !f.state.retired);
  drop(&f,b);REQUIRE(!f.state.retired && matches(&f,value));
  drop(&f,value);REQUIRE(!f.state.current && f.state.retired==1);
done: finish(&f);return ok;
}
static int failed_transfer(void) {
  fixture f;int ok=1;REQUIRE(setup(&f));
  int b=expression(&f,"new ArrayBuffer(8,{maxByteLength:8388608})");
  REQUIRE(!JS_IsException(f.held[b]) && observe(&f,b));size_t capacity=f.state.current;
  int bad=method(&f,b,"transfer",1,16777216);REQUIRE(JS_IsException(f.held[bad]));clear_exception(&f);
  REQUIRE(matches(&f,b) && f.state.current==capacity && !f.state.retired);
  JSValue fn=JS_GetPropertyStr(f.ctx,f.held[b],"transfer"),arg=JS_NewInt32(f.ctx,1048576);
  JS_SetMemoryLimit(f.rt,1);JSValue result=JS_Call(f.ctx,fn,f.held[b],1,&arg);
  int failed=JS_IsException(result);if(failed)clear_exception(&f);
  JS_SetMemoryLimit(f.rt,64u*1024u*1024u);JS_FreeValue(f.ctx,result);JS_FreeValue(f.ctx,arg);JS_FreeValue(f.ctx,fn);
  REQUIRE(failed && matches(&f,b) && f.state.current==capacity && !f.state.retired);
done: finish(&f);return ok;
}
static void external_free(JSRuntime *rt,void *opaque,void *data) {
  (void)rt;++*(int *)opaque;free(data);
}
enum { RELEASE_AFTER_OOM=-1 };
static int external_transfer(int length,int borrowed) {
  fixture f;int ok=1,freed=0;REQUIRE(setup(&f));
  unsigned char local[8]={42};
  unsigned char *storage=borrowed ? local : malloc(sizeof(local));
  REQUIRE(storage!=NULL);
  storage[0]=42;
  int b=hold(&f,JS_NewArrayBuffer(f.ctx,storage,8,borrowed?NULL:external_free,&freed,0));
  REQUIRE(!JS_IsException(f.held[b]));
  int view=full_view(&f,b);
  REQUIRE(!JS_IsException(f.held[view]));
  /* The source and view fit, the 128 MiB destination exceeds the 64 MiB limit. */
  int failed_transfer_result=method(&f,b,"transferToImmutable",1,128*1024*1024);
  REQUIRE(JS_IsException(f.held[failed_transfer_result]));
  int error=hold(&f,JS_GetException(f.ctx));
  const char *message=JS_ToCString(f.ctx,f.held[error]);
  int oom=message && strstr(message,"out of memory");
  JS_FreeCString(f.ctx,message);
  size_t size;
  REQUIRE(oom && !freed && JS_GetArrayBuffer(f.ctx,&size,f.held[b])==storage);
  REQUIRE(size==8 && storage[0]==42);
  REQUIRE(JS_SetPropertyUint32(f.ctx,f.held[view],1,JS_NewInt32(f.ctx,11))>0 && storage[1]==11);
  REQUIRE(view_length_is(&f,view,8));
  if(length==RELEASE_AFTER_OOM){
    drop(&f,view);
    drop(&f,b);JS_RunGC(f.rt);
    REQUIRE(freed==!borrowed);
    goto done;
  }
  int target=method(&f,b,"transferToImmutable",1,length);
  REQUIRE(!JS_IsException(f.held[target]) && JS_IsImmutableArrayBuffer(f.held[target])==1);
  unsigned char *data=JS_GetArrayBuffer(f.ctx,&size,f.held[target]);
  REQUIRE(data && size==(size_t)length && (!length || (data[0]==42 && data[1]==11)));
  int detached=hold(&f,JS_GetPropertyStr(f.ctx,f.held[b],"detached"));
  REQUIRE(JS_IsBool(f.held[detached]) && JS_ToBool(f.ctx,f.held[detached])==1);
  REQUIRE(view_length_is(&f,view,0));
  drop(&f,view);
  JS_DetachArrayBuffer(f.ctx,f.held[b]);
  drop(&f,b);JS_RunGC(f.rt);
  REQUIRE(freed==(!borrowed && length!=8));
  drop(&f,target);JS_RunGC(f.rt);
  REQUIRE(freed==!borrowed);
done: finish(&f);return ok;
}
static int immutable_view(void) {
  fixture f;int ok=1;REQUIRE(setup(&f));
  const unsigned char input[]={42,11};
  int view=hold(&f,JS_NewUint8ArrayCopy(f.ctx,input,sizeof(input)));
  REQUIRE(!JS_IsException(f.held[view]));
  int b=hold(&f,JS_GetTypedArrayBuffer(f.ctx,f.held[view],NULL,NULL,NULL));
  REQUIRE(!JS_IsException(f.held[b]) && observe(&f,b));
  REQUIRE(!JS_SetImmutableArrayBuffer(f.held[b],1));
  REQUIRE(JS_SetPropertyUint32(f.ctx,f.held[view],0,JS_NewInt32(f.ctx,55))<0);
  clear_exception(&f);
  size_t size;
  unsigned char *bytes=JS_GetArrayBuffer(f.ctx,&size,f.held[b]);
  REQUIRE(bytes && size==2 && bytes[0]==42);
  REQUIRE(!JS_SetImmutableArrayBuffer(f.held[b],0));
  REQUIRE(JS_SetPropertyUint32(f.ctx,f.held[view],0,JS_NewInt32(f.ctx,55))>0 && bytes[0]==55);
  JS_DetachArrayBuffer(f.ctx,f.held[b]);
  JS_DetachArrayBuffer(f.ctx,f.held[b]);
  REQUIRE(!f.state.current && f.state.retired==1);
done: finish(&f);return ok && f.state.retired==1;
}
static int foreign_storage(void) {
  fixture f;int ok=1,freed=0;REQUIRE(setup(&f));
  void *data=malloc(8);REQUIRE(data!=NULL);
  int b=hold(&f,JS_NewArrayBuffer(f.ctx,data,8,external_free,&freed,0));REQUIRE(!JS_IsException(f.held[b]));
  JSArrayBufferStorageInfo info;REQUIRE(JS_GetArrayBufferStorageInfo(f.ctx,f.held[b],&info)<0);clear_exception(&f);
  REQUIRE(JS_ObserveArrayBufferStorage(f.ctx,f.held[b],changed,&f.state)<0);clear_exception(&f);
  drop(&f,b);REQUIRE(freed && !f.state.current && !f.state.retired);
  int shared=expression(&f,"new SharedArrayBuffer(8)");REQUIRE(!JS_IsException(f.held[shared]));
  REQUIRE(JS_GetArrayBufferStorageInfo(f.ctx,f.held[shared],&info)<0);clear_exception(&f);
done: finish(&f);return ok;
}
static int close_observed(void) {
  fixture f;int ok=1;REQUIRE(setup(&f));
  int b=expression(&f,"new ArrayBuffer(8)");REQUIRE(!JS_IsException(f.held[b]) && observe(&f,b));
  JSValue global=JS_GetGlobalObject(f.ctx);
  int stored=JS_SetPropertyStr(f.ctx,global,"retainedBacking",JS_DupValue(f.ctx,f.held[b]));JS_FreeValue(f.ctx,global);
  REQUIRE(stored>=0);drop(&f,b);REQUIRE(f.state.current>0 && !f.state.retired);
done: finish(&f);return ok && !f.state.current && f.state.retired==1;
}
int main(void) {
  if(!aliases() || !resize_and_detach() || !failed_transfer() || !foreign_storage() ||
     !close_observed() || !immutable_view())return 1;
  const struct { const char *method; int immutable; } modes[]={
    {"transfer",0},{"transferToFixedLength",0},{"transferToImmutable",1}
  };
  const int lengths[]={-1,32,0};
  for(unsigned i=0;i<3;i++)
    for(unsigned j=0;j<3;j++)
      if(!transfer(modes[i].method,lengths[j],modes[i].immutable))return 1;
  for(int borrowed=0;borrowed<2;borrowed++)
    if(!external_transfer(RELEASE_AFTER_OOM,borrowed) || !external_transfer(0,borrowed) || !external_transfer(8,borrowed) ||
       !external_transfer(16,borrowed))return 1;
  puts("controlled engine storage observer: 23 cases pass");return 0;
}
