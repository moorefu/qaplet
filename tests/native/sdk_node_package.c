/* SPDX-License-Identifier: MIT */
/* Sealed SDK public header/archive consumer. No private include or engine API. */
#include "qaplet.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <pthread.h>
#include <unistd.h>
#define CHECK(x)do{if(!(x)){fprintf(stderr,"package C line %d: %s\n",__LINE__,#x);return 1;}}while(0)
typedef struct{char directory[4096];const char *mode;unsigned observed,unsafe,busy,changed,writes,quota; qaplet_snapshot held,released;} state;
#ifdef PACKAGE_ALLOCATOR_PROBE
static unsigned armed,refused;void *__real_calloc(size_t,size_t);
void *__wrap_calloc(size_t n,size_t size){if(armed){armed=0;refused=1;return NULL;}return __real_calloc(n,size);}
#endif
static int write_file(state *s,const char *name,const char *text){
 char path[8192];snprintf(path,sizeof(path),"%s/%s",s->directory,name);FILE *f=fopen(path,"wb");if(!f)return -1;size_t n=strlen(text);int bad=fwrite(text,1,n,f)!=n;if(fclose(f)||bad)return -1;
 snprintf(path,sizeof(path),"%s/fixture-history/%04u.bin",s->directory,s->writes);f=fopen(path,"wb");if(!f)return -1;bad=fwrite(text,1,n,f)!=n;if(fclose(f)||bad)return -1;
 snprintf(path,sizeof(path),"%s/fixture-history/writes.jsonl",s->directory);f=fopen(path,"ab");if(!f)return -1;bad=fprintf(f,"{\"ordinal\":%u,\"path\":\"%s\",\"length\":%zu}\n",s->writes++,name,n)<0;return fclose(f)||bad?-1:0;
}
static int make_dir(state *s,const char *name){char path[8192];snprintf(path,sizeof(path),"%s/%s",s->directory,name);return mkdir(path,0700);}
static int package(state *s,const char *name,const char *json,const char *a,const char *b){char dir[256],path[512];snprintf(dir,sizeof(dir),"node_modules/%s",name);CHECK(!make_dir(s,dir));if(json){snprintf(path,sizeof(path),"%s/package.json",dir);CHECK(!write_file(s,path,json));}if(a){snprintf(path,sizeof(path),"%s/a.cjs",dir);CHECK(!write_file(s,path,a));}if(b){snprintf(path,sizeof(path),"%s/b.cjs",dir);CHECK(!write_file(s,path,b));}return 0;}
static qaplet_code act(qaplet_runtime *r,uint64_t call,size_t argc,const qaplet_value *args,void *opaque){
 state *s=opaque;if(argc!=1||args[0].type!=QAPLET_VALUE_STRING)return QAPLET_HOST_ERROR;
 char word[64];if(args[0].length>=sizeof(word))return QAPLET_HOST_ERROR;memcpy(word,args[0].data,args[0].length);word[args[0].length]=0;
 qaplet_value result=QAPLET_VALUE_INIT;result.type=QAPLET_VALUE_UNDEFINED;
 if(!strcmp(word,"mode")){result.type=QAPLET_VALUE_STRING;result.data=s->mode;result.length=strlen(s->mode);}
 else if(!strcmp(word,"native-room")){
  qaplet_snapshot snapshot=QAPLET_SNAPSHOT_INIT;
  if(qaplet_get_snapshot(r,&snapshot,NULL))return QAPLET_HOST_ERROR;
  result.type=QAPLET_VALUE_DOUBLE;
  result.number=(double)(snapshot.limits.native_storage_bytes-snapshot.native_current_bytes);
 }
 else if(!strcmp(word,"unsafe"))++s->unsafe;
 else if(!strcmp(word,"quota"))++s->quota;
 else if(!strcmp(word,"observe")){++s->observed;if(qaplet_close(r,NULL)==QAPLET_BUSY)++s->busy;}
 else if(!strcmp(word,"held")||!strcmp(word,"released")){qaplet_snapshot *out=!strcmp(word,"held")?&s->held:&s->released;*out=(qaplet_snapshot)QAPLET_SNAPSHOT_INIT;if(qaplet_get_snapshot(r,out,NULL))return QAPLET_HOST_ERROR;++s->observed;}
 else if(!strcmp(word,"small")){if(write_file(s,"node_modules/large/package.json","{\"exports\":\"./a.cjs\"}"))return QAPLET_HOST_ERROR;}
 else if(!strcmp(word,"change")){
  if(write_file(s,"node_modules/fixed/package.json","{\"exports\":{\".\":\"./b.cjs\",\"./fresh\":\"./b.cjs\"}}")||write_file(s,"node_modules/fixed/a.cjs","module.exports=11;")||write_file(s,"node_modules/fixed-esm/package.json","{\"exports\":{\".\":\"./b.mjs\",\"./fresh\":\"./b.mjs\"}}")||write_file(s,"node_modules/absent/package.json","{\"exports\":\"./b.cjs\"}")||write_file(s,"node_modules/syntax/package.json","{\"exports\":\"./a.cjs\"}")||write_file(s,"node_modules/semantic/package.json","{\"exports\":\"./a.cjs\"}")||write_file(s,"node_modules/mixed/package.json","{\"exports\":\"./a.cjs\"}")||write_file(s,"node_modules/late/a.cjs","module.exports=40;")||write_file(s,"node_modules/job/a.mjs","export const value=50;"))return QAPLET_HOST_ERROR;++s->changed;
 }
#ifdef PACKAGE_ALLOCATOR_PROBE
 else if(!strcmp(word,"arm"))armed=1;
#endif
 return qaplet_host_set_result(r,call,&result,NULL);
}
static int register_host(qaplet_runtime *r,state *s){qaplet_host_export e=QAPLET_HOST_EXPORT_INIT;e.name="act";e.name_length=3;e.kind=QAPLET_HOST_FUNCTION;e.function=act;e.userdata=s;qaplet_host_module m=QAPLET_HOST_MODULE_INIT;m.name="host:package";m.name_length=12;m.exports=&e;m.export_count=1;CHECK(!qaplet_register_host_module(r,&m,NULL));return 0;}
static qaplet_m3_config config(void){qaplet_m3_config c=QAPLET_M3_CONFIG_INIT;c.stdio[0]=c.stdio[1]=c.stdio[2]=QAPLET_NODE_STDIO_IGNORE;return c;}
static int finish(qaplet_runtime *r){qaplet_snapshot s=QAPLET_SNAPSHOT_INIT;qaplet_node_module_snapshot m=QAPLET_NODE_MODULE_SNAPSHOT_INIT;qaplet_drive_result d=QAPLET_DRIVE_RESULT_INIT;qaplet_work_snapshot w=QAPLET_WORK_SNAPSHOT_INIT;CHECK(!qaplet_close(r,NULL)&&!qaplet_close(r,NULL));CHECK(!qaplet_get_snapshot(r,&s,NULL)&&!s.module_count&&!s.source_cache_bytes&&!s.engine_current_bytes);CHECK(!qaplet_get_node_module_snapshot(r,&m,NULL)&&!m.package_scopes_current&&!m.package_metadata_current_bytes&&!m.resolver_entries_current&&!m.resolver_current_bytes);CHECK(!qaplet_quiesce(r,1000,&d,NULL)&&d.reason==QAPLET_DRIVE_QUIESCENT);CHECK(!qaplet_get_work_snapshot(r,&w,NULL)&&!w.worker_threads&&!w.operations&&!w.data_bytes&&!w.pending_handoffs);CHECK(!qaplet_destroy(r,NULL));return 0;}
static qaplet_code execute(qaplet_runtime *r,const char *path,qaplet_progress *p){qaplet_code code=qaplet_run_entry(r,path,strlen(path),p,NULL);for(unsigned i=0;!code&&p->phase==QAPLET_PHASE_PENDING&&p->progressed&&i<256;++i)code=qaplet_pump(r,p,NULL);return code;}
static int copy_driver(state *s,const char *fixtures,const char *name){char path[8192];snprintf(path,sizeof(path),"%s/%s",fixtures,name);FILE *f=fopen(path,"rb");CHECK(f);char bytes[8192];size_t n=fread(bytes,1,sizeof(bytes)-1,f);CHECK(n<sizeof(bytes)-1&&!ferror(f)&&!fclose(f));bytes[n]=0;CHECK(!write_file(s,strstr(name,".cjs")?"entry.cjs":"entry.mjs",bytes));return 0;}
static int cache_files(state *s){
 CHECK(!package(s,"fixed","{\"exports\":{\".\":\"./a.cjs\",\"./fresh\":\"./a.cjs\"}}","module.exports=10;","module.exports=99;"));
 CHECK(!package(s,"fixed-esm","{\"exports\":{\".\":\"./a.mjs\",\"./fresh\":\"./a.mjs\"}}",NULL,NULL));CHECK(!write_file(s,"node_modules/fixed-esm/a.mjs","export const value=10;export const ordinal=globalThis.fixedESMRuns=(globalThis.fixedESMRuns||0)+1;")&&!write_file(s,"node_modules/fixed-esm/b.mjs","export const value=99;"));
 CHECK(!package(s,"absent",NULL,NULL,"module.exports=99;")&&!write_file(s,"node_modules/absent/index.js","module.exports=20;")&&!write_file(s,"node_modules/absent/new.js","module.exports=21;"));
 CHECK(!package(s,"syntax","{","module.exports=30;",NULL));CHECK(!package(s,"semantic","{\"exports\":\"../bad\"}","module.exports=31;",NULL));CHECK(!package(s,"mixed","{\"exports\":{\".\":\"./a.cjs\",\"default\":\"./a.cjs\"}}","module.exports=32;",NULL));CHECK(!package(s,"late","{\"exports\":\"./a.cjs\"}",NULL,NULL));
 CHECK(!package(s,"job","{\"exports\":\"./a.mjs\"}",NULL,NULL)&&!write_file(s,"node_modules/job/a.mjs","globalThis.jobEffects=(globalThis.jobEffects||0)+1;throw(globalThis.jobMarker={marker:50});"));return 0;
}
typedef struct{pthread_mutex_t mutex;pthread_cond_t condition;int entered,released;} gate;
static qaplet_code held_work(qaplet_work_context *c,const void *in,size_t n,qaplet_work_output *out,void *opaque){(void)c;(void)in;(void)n;(void)out;gate *g=opaque;pthread_mutex_lock(&g->mutex);g->entered=1;pthread_cond_broadcast(&g->condition);while(!g->released)pthread_cond_wait(&g->condition,&g->mutex);pthread_mutex_unlock(&g->mutex);return QAPLET_OK;}
static int run_mode(state *s,const char *fixtures){
 CHECK(!make_dir(s,"node_modules")&&!write_file(s,"package.json","{}")&&!write_file(s,"plain.mjs","export const value=42;"));
 qaplet_m3_config c=config();qaplet_node_resource_limits limits=QAPLET_NODE_RESOURCE_LIMITS_INIT;
 int cached_miss=!strcmp(s->mode,"cached-miss"),lookup_paths=!strcmp(s->mode,"lookup-paths");
 int native_pressure=!strcmp(s->mode,"native")||cached_miss||lookup_paths;
 if(native_pressure){c.native.limits.operation_data_bytes=c.native.limits.process_data_bytes=4096;c.native.limits.io_block_bytes=1024;c.native.limits.work_input_bytes=c.native.limits.work_output_bytes=1024;}
 int cache=!strcmp(s->mode,"cache"),retention=!strcmp(s->mode,"retention"),pending=!strcmp(s->mode,"pending")||!strcmp(s->mode,"stop")||!strcmp(s->mode,"held")||!strcmp(s->mode,"esm-selection-held"),fault=!strcmp(s->mode,"fault")||!strcmp(s->mode,"esm-selection-fault"),selection=!strncmp(s->mode,"esm-selection",13),worker_held=!strcmp(s->mode,"held")||!strcmp(s->mode,"esm-selection-held");
 if(cache){CHECK(!cache_files(s)&&!copy_driver(s,fixtures,"cache-driver.mjs"));}
 else {CHECK(!package(s,"one","{\"exports\":\"./a.cjs\"}","module.exports=42;",NULL)&&!package(s,"two","{\"exports\":\"./a.cjs\"}","module.exports=42;",NULL));
  if(cached_miss){
   char name[125],json[160],target[160];
   memset(name,'a',120);memcpy(name+120,".cjs",5);
   snprintf(json,sizeof(json),"{\"exports\":\"./%s\"}",name);
   snprintf(target,sizeof(target),"node_modules/one/%s",name);
   CHECK(!write_file(s,"node_modules/one/package.json",json)&&!write_file(s,target,"module.exports={value:42};"));
   CHECK(!copy_driver(s,fixtures,"cached-miss-quota.mjs"));
  }
  else if(lookup_paths){CHECK(!copy_driver(s,fixtures,"lookup-paths-quota.mjs"));}
  else if(selection){CHECK(!write_file(s,"node_modules/one/package.json","{\"type\":\"module\",\"main\":\"a\"}")&&!write_file(s,"node_modules/one/a.js","export const value=42;")&&!write_file(s,"retire.cjs","module.exports={value:42};"));
   if(fault)CHECK(!write_file(s,"entry.mjs","import{act}from'host:package';act('arm');try{await import('one')}catch{}act('unsafe');"));
   else CHECK(!copy_driver(s,fixtures,"esm-selection-pressure.mjs"));}
  else if(retention)CHECK(!copy_driver(s,fixtures,"retention-driver.cjs"));
  else if(pending)CHECK(!copy_driver(s,fixtures,"pending-driver.mjs"));
  else if(!strcmp(s->mode,"legacy-held"))CHECK(!copy_driver(s,fixtures,"legacy-pressure-driver.mjs"));
  else if(!strcmp(s->mode,"arguments"))CHECK(!write_file(s,"one.json","globalThis.deferredBody=true;")&&!copy_driver(s,fixtures,"arguments-driver.mjs"));
  else if(fault)CHECK(!write_file(s,"entry.cjs","import('host:package').then(({act})=>{act('arm');try{require('one')}catch{}act('unsafe')});"));
  else {if(!strcmp(s->mode,"esm-held"))CHECK(!package(s,"esm","{\"exports\":\"./a.mjs\"}",NULL,NULL)&&!write_file(s,"node_modules/esm/a.mjs","export const value=42;export const ordinal=globalThis.esmHeldRuns=(globalThis.esmHeldRuns||0)+1;"));char large[200001];size_t n=!strcmp(s->mode,"native")?200000:128;memset(large,' ',n);memcpy(large,"{\"exports\":\"./a.cjs\"}",21);large[n]=0;CHECK(!package(s,"large",large,"globalThis.largeBody=true;module.exports=42;",NULL)&&!copy_driver(s,fixtures,"budget-driver.mjs"));}
 }
 if(!strcmp(s->mode,"count"))limits.package_scopes=2;
 if(!strcmp(s->mode,"json"))limits.package_json_bytes=64;
 if(!strcmp(s->mode,"metadata"))limits.package_metadata_bytes=1;
 if(!strcmp(s->mode,"resolver-count")||!strcmp(s->mode,"legacy-held"))limits.resolver_entries=2;
 if(!strcmp(s->mode,"esm-held"))limits.resolver_entries=4;
 if(selection&&!fault)limits.resolver_entries=4;
 if(!strcmp(s->mode,"resolver-byte"))limits.resolver_bytes=1;
 if(native_pressure){qaplet_runtime *baseline=NULL;qaplet_snapshot b=QAPLET_SNAPSHOT_INIT;CHECK(!qaplet_create_m3(&c,&baseline,NULL)&&!qaplet_get_snapshot(baseline,&b,NULL)&&!finish(baseline));c.base.limits.native_storage_bytes=b.native_peak_bytes+32768;}
 qaplet_runtime *r=NULL;CHECK(!qaplet_create_m3_with_resources(&c,&limits,&r,NULL,NULL)&&!register_host(r,s));
 gate g={.mutex=PTHREAD_MUTEX_INITIALIZER,.condition=PTHREAD_COND_INITIALIZER};
 if(worker_held){qaplet_work_handler h=QAPLET_WORK_HANDLER_INIT;h.name="held";h.name_length=4;h.function=held_work;h.userdata=&g;h.input_bytes=h.output_bytes=1;qaplet_work_task task=QAPLET_WORK_TASK_INIT;unsigned char in=42;CHECK(!qaplet_register_work_handler(r,&h,NULL)&&!qaplet_work_submit(r,"held",4,&in,1,&task,NULL));pthread_mutex_lock(&g.mutex);while(!g.entered)pthread_cond_wait(&g.condition,&g.mutex);pthread_mutex_unlock(&g.mutex);}
 char path[8192];snprintf(path,sizeof(path),"%s/entry.%s",s->directory,retention||(fault&&!selection)?"cjs":"mjs");qaplet_progress p=QAPLET_PROGRESS_INIT;qaplet_code code=execute(r,path,&p);
 qaplet_snapshot snap=QAPLET_SNAPSHOT_INIT;qaplet_node_module_snapshot m=QAPLET_NODE_MODULE_SNAPSHOT_INIT;CHECK(!qaplet_get_snapshot(r,&snap,NULL)&&!qaplet_get_node_module_snapshot(r,&m,NULL));
 if(fault){
#ifdef PACKAGE_ALLOCATOR_PROBE
  CHECK(refused&&code==QAPLET_MEMORY_LIMIT&&snap.lifecycle==QAPLET_FAILED&&snap.termination_reason==QAPLET_MEMORY_LIMIT&&!s->unsafe);CHECK(!qaplet_request_stop(r,NULL)&&!qaplet_get_snapshot(r,&snap,NULL)&&snap.termination_reason==QAPLET_MEMORY_LIMIT);
#else
  CHECK(0);
#endif
 }else if(!strcmp(s->mode,"resolver-byte")){CHECK(code==QAPLET_RESOURCE_LIMIT&&!snap.termination_reason&&!s->observed);}
 else {if(code){char message[1024];qaplet_diagnostic d=QAPLET_DIAGNOSTIC_INIT;d.message=message;d.capacity=sizeof(message);qaplet_result out=QAPLET_RESULT_INIT;qaplet_get_result(r,&out,&d);fprintf(stderr,"package mode %s code=%u %s\n",s->mode,code,message);}CHECK(!code&&!snap.termination_reason&&s->observed&&!s->unsafe);CHECK(m.package_scopes_current<=256&&m.package_metadata_current_bytes<=2097152&&m.resolver_entries_current<=1024&&m.resolver_current_bytes<=1048576&&snap.native_current_bytes<=snap.limits.native_storage_bytes&&snap.native_peak_bytes<=snap.limits.native_storage_bytes);
  if(!strcmp(s->mode,"arguments")||!strcmp(s->mode,"legacy-held")||selection)CHECK(snap.lifecycle==QAPLET_OPEN&&!snap.termination_reason);
  if(lookup_paths)CHECK(snap.lifecycle==QAPLET_OPEN&&s->quota==3&&s->observed==1&&s->busy==1);
  if(!strcmp(s->mode,"legacy-held")||selection)CHECK(s->quota==1&&s->observed==3&&s->busy==1&&s->held.source_cache_bytes>s->released.source_cache_bytes&&s->held.module_count>s->released.module_count);
  if(cache)CHECK(s->changed==1&&s->observed==1&&s->busy==1);
  if(retention)CHECK(s->observed==2&&s->held.source_cache_bytes>s->released.source_cache_bytes&&s->held.module_count>s->released.module_count);
  if(pending){CHECK(p.phase==QAPLET_PHASE_PENDING&&m.package_metadata_current_bytes>0&&snap.source_cache_bytes>0);if(!strcmp(s->mode,"stop")){CHECK(!qaplet_request_stop(r,NULL));qaplet_drive_result d=QAPLET_DRIVE_RESULT_INIT;CHECK(qaplet_run(r,&d,NULL)==QAPLET_EXECUTION_STOPPED&&!s->unsafe);}}
 }
 if(worker_held){qaplet_work_snapshot w=QAPLET_WORK_SNAPSHOT_INIT;qaplet_drive_result d=QAPLET_DRIVE_RESULT_INIT;CHECK(!qaplet_get_work_snapshot(r,&w,NULL)&&w.running==1&&w.operations==1&&w.worker_threads&&w.data_bytes);CHECK(!qaplet_close(r,NULL)&&!qaplet_get_node_module_snapshot(r,&m,NULL)&&!m.package_metadata_current_bytes);CHECK(!qaplet_quiesce(r,0,&d,NULL)&&d.reason==QAPLET_DRIVE_WAIT_TIMEOUT&&qaplet_destroy(r,NULL)==QAPLET_BUSY);CHECK(!qaplet_get_work_snapshot(r,&w,NULL)&&w.worker_threads&&w.operations&&w.data_bytes);pthread_mutex_lock(&g.mutex);g.released=1;pthread_cond_broadcast(&g.condition);pthread_mutex_unlock(&g.mutex);}
 CHECK(!finish(r)&&!s->unsafe&&!pthread_cond_destroy(&g.condition)&&!pthread_mutex_destroy(&g.mutex));return 0;
}
static int isolation(state *s){
 CHECK(!make_dir(s,"node_modules")&&!write_file(s,"package.json","{}")&&!package(s,"one","{\"exports\":\"./a.cjs\"}","module.exports=42;","module.exports=43;"));
 const char *prefix="import{createRequire}from'node:module';import{act}from'host:package';";
 char first[512],second[512];snprintf(first,sizeof(first),"%sif(createRequire(import.meta.url)('one')!==42)throw Error('first instance');act('observe');await new Promise(()=>{});act('unsafe');",prefix);snprintf(second,sizeof(second),"%sif(createRequire(import.meta.url)('one')!==43)throw Error('second instance');act('observe');await new Promise(()=>{});act('unsafe');",prefix);
 CHECK(!write_file(s,"first.mjs",first)&&!write_file(s,"second.mjs",second));
 qaplet_m3_config c=config();qaplet_runtime *one=NULL,*two=NULL;state other=*s;other.observed=other.busy=0;
 CHECK(!qaplet_create_m3(&c,&one,NULL)&&!register_host(one,s));char path[8192];snprintf(path,sizeof(path),"%s/first.mjs",s->directory);qaplet_progress p=QAPLET_PROGRESS_INIT;CHECK(!execute(one,path,&p)&&p.phase==QAPLET_PHASE_PENDING&&s->observed==1);
 qaplet_snapshot before=QAPLET_SNAPSHOT_INIT,after=QAPLET_SNAPSHOT_INIT;CHECK(!qaplet_get_snapshot(one,&before,NULL));CHECK(!write_file(s,"node_modules/one/package.json","{\"exports\":\"./b.cjs\"}"));
 CHECK(!qaplet_create_m3(&c,&two,NULL)&&!register_host(two,&other));snprintf(path,sizeof(path),"%s/second.mjs",s->directory);p=(qaplet_progress)QAPLET_PROGRESS_INIT;CHECK(!execute(two,path,&p)&&p.phase==QAPLET_PHASE_PENDING&&other.observed==1);
 CHECK(!qaplet_get_snapshot(one,&after,NULL)&&after.source_cache_bytes==before.source_cache_bytes&&after.module_count==before.module_count&&!s->unsafe&&!other.unsafe);CHECK(!qaplet_get_snapshot(two,&before,NULL)&&!finish(one));CHECK(!qaplet_get_snapshot(two,&after,NULL)&&after.lifecycle==QAPLET_OPEN&&after.source_cache_bytes==before.source_cache_bytes&&after.module_count==before.module_count&&!finish(two)&&!s->unsafe&&!other.unsafe);return 0;
}
int main(int argc,char **argv){CHECK(argc==4);for(int fd=0;fd<3;++fd){struct stat st;CHECK(!fstat(fd,&st)&&S_ISREG(st.st_mode));}state s={.mode=argv[1]};CHECK(strlen(argv[3])<sizeof(s.directory));strcpy(s.directory,argv[3]);CHECK(!make_dir(&s,"fixture-history"));int code=!strcmp(s.mode,"isolation")?isolation(&s):run_mode(&s,argv[2]);if(!code)puts("package public C: pass");return code;}
