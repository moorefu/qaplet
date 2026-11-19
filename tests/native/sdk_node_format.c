/* SPDX-License-Identifier: MIT */
/* External consumer: public header/archive only; real file mutation by Host. */
#include "qaplet.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <pthread.h>
#include <sys/stat.h>
#include <unistd.h>
#include <errno.h>
#include <fcntl.h>
#define CHECK(x) do{if(!(x)){fprintf(stderr,"format public C line %d: %s\n",__LINE__,#x);return 1;}}while(0)
typedef struct {char directory[4096];unsigned repairs,observed,unsafe,stops,busy;} state;
static int write_file(state *s,const char *name,const char *source){char path[8192];snprintf(path,sizeof(path),"%s/%s",s->directory,name);FILE *f=fopen(path,"wb");if(!f)return -1;size_t n=strlen(source);int bad=fwrite(source,1,n,f)!=n;return fclose(f)||bad?-1:0;}
static qaplet_code act(qaplet_runtime *r,uint64_t call,size_t argc,const qaplet_value *argv,void *opaque){
 state *s=opaque;if(argc!=1||argv[0].type!=QAPLET_VALUE_STRING)return QAPLET_HOST_ERROR;
 const char *word=argv[0].data;size_t n=argv[0].length;
 if(n==6&&!memcmp(word,"repair",6)){
  if(write_file(s,"syntax.js","export const value=42;\n")||write_file(s,"missing-child.mjs","export const value=43;\n")||write_file(s,"named-child.mjs","export const missing=44;\n")||write_file(s,"evaluation.mjs","export const value=45;\n"))return QAPLET_HOST_ERROR;++s->repairs;
 } else if(n==7&&!memcmp(word,"observe",7)){++s->observed;if(qaplet_close(r,NULL)==QAPLET_BUSY)++s->busy;}
 else if(n==4&&!memcmp(word,"stop",4)){++s->stops;return qaplet_request_stop(r,NULL);}
 else if(n==6&&!memcmp(word,"unsafe",6))++s->unsafe;
 else if(n==13&&!memcmp(word,"small-package",13)){if(write_file(s,"one/package.json","{\"type\":\"module\"}\n"))return QAPLET_HOST_ERROR;}
 else if(n==12&&!memcmp(word,"small-source",12)){if(write_file(s,"large.mjs","export const value=42;\n"))return QAPLET_HOST_ERROR;}
 else if(n==8&&!memcmp(word,"metadata",8)){
  if(write_file(s,"present/package.json","{\"type\":\"commonjs\"}\n")||write_file(s,"absent/package.json","{\"type\":\"module\"}\n")||write_file(s,"invalid/package.json","{\"type\":\"commonjs\"}\n")||write_file(s,"cache/package.json","{\"type\":\"module\"}\n"))return QAPLET_HOST_ERROR;++s->repairs;
 }
 qaplet_value value=QAPLET_VALUE_INIT;value.type=QAPLET_VALUE_UINT64;value.unsigned_integer=s->observed;return qaplet_host_set_result(r,call,&value,NULL);
}
static int registration(qaplet_runtime *r,state *s){qaplet_host_export e=QAPLET_HOST_EXPORT_INIT;e.name="act";e.name_length=3;e.kind=QAPLET_HOST_FUNCTION;e.function=act;e.userdata=s;qaplet_host_module m=QAPLET_HOST_MODULE_INIT;m.name="host:format";m.name_length=11;m.exports=&e;m.export_count=1;CHECK(qaplet_register_host_module(r,&m,NULL)==QAPLET_OK);return 0;}
static qaplet_m3_config config(void){qaplet_m3_config c=QAPLET_M3_CONFIG_INIT;c.stdio[0]=c.stdio[1]=c.stdio[2]=QAPLET_NODE_STDIO_IGNORE;return c;}
static int query_contract(qaplet_runtime *r) {
 qaplet_node_module_snapshot snapshot=QAPLET_NODE_MODULE_SNAPSHOT_INIT,unchanged=snapshot;unchanged.package_scopes_current=123;
 snapshot=unchanged;snapshot.abi_version=QAPLET_ABI_VERSION+1;
 CHECK(qaplet_get_node_module_snapshot(r,&snapshot,NULL)==QAPLET_ABI_MISMATCH&&snapshot.package_scopes_current==123);
 snapshot=unchanged;CHECK(qaplet_get_node_module_snapshot(NULL,&snapshot,NULL)==QAPLET_INVALID_ARGUMENT&&snapshot.package_scopes_current==123);
 qaplet_result result=QAPLET_RESULT_INIT;CHECK(qaplet_get_instance_capabilities(r,&result,NULL)==QAPLET_BUFFER_TOO_SMALL);
 char *json=malloc(result.length+1);CHECK(json);result.buffer=json;result.capacity=result.length;CHECK(qaplet_get_instance_capabilities(r,&result,NULL)==QAPLET_OK);json[result.length]=0;
 CHECK(strstr(json,"\"module_store\":{")&&strstr(json,"\"package_scopes_limit\":256")&&strstr(json,"\"package_json_bytes_limit\":262144"));free(json);return 0;
}
static qaplet_code execute(qaplet_runtime *r,const char *path,qaplet_progress *p){qaplet_code code=qaplet_run_entry(r,path,strlen(path),p,NULL);for(unsigned i=0;!code&&p->phase==QAPLET_PHASE_PENDING&&p->progressed&&i<256;++i)code=qaplet_pump(r,p,NULL);return code;}
static int finish(qaplet_runtime *r){qaplet_snapshot s=QAPLET_SNAPSHOT_INIT;qaplet_node_module_snapshot m=QAPLET_NODE_MODULE_SNAPSHOT_INIT;qaplet_drive_result d=QAPLET_DRIVE_RESULT_INIT;CHECK(qaplet_close(r,NULL)==QAPLET_OK&&qaplet_close(r,NULL)==QAPLET_OK);CHECK(qaplet_get_snapshot(r,&s,NULL)==QAPLET_OK&&!s.module_count&&!s.source_cache_bytes&&!s.engine_current_bytes);CHECK(qaplet_get_node_module_snapshot(r,&m,NULL)==QAPLET_OK&&!m.package_scopes_current&&!m.package_metadata_current_bytes&&!m.resolver_entries_current&&!m.resolver_current_bytes);CHECK(qaplet_quiesce(r,1000,&d,NULL)==QAPLET_OK&&d.reason==QAPLET_DRIVE_QUIESCENT);CHECK(qaplet_destroy(r,NULL)==QAPLET_OK);return 0;}
static int repair(state *s){
 const char *source="const {act}=await import(process.env.QAPLET_FORMAT_HOST||'host:format');let syntax,missing,named,evaluation;"
 "try{await import('./syntax.js')}catch(e){syntax=e}if(!(syntax instanceof SyntaxError)||syntax.name!=='SyntaxError'||syntax.code!==undefined||syntax.errno!==undefined||syntax.path!==undefined||syntax.syscall!==undefined)throw Error('parse class');"
 "try{await import('./missing-parent.mjs')}catch(e){missing=e}if(missing?.name!=='Error'||missing.code!=='ERR_MODULE_NOT_FOUND'||missing.url!==new URL('./missing-child.mjs',import.meta.url).href||missing.errno!==undefined||missing.path!==undefined||missing.syscall!==undefined)throw Error('load stage');"
 "try{await import('./named-parent.mjs')}catch(e){named=e}if(!(named instanceof SyntaxError)||named.name!=='SyntaxError'||named.code!==undefined||named.errno!==undefined||named.path!==undefined||named.syscall!==undefined)throw Error('link stage');"
 "try{await import('./evaluation.mjs')}catch(e){evaluation=e}if(evaluation!==globalThis.failureMarker||globalThis.evalEffects!==1)throw Error('eval stage');"
 "act('repair');if((await import('./syntax.js')).value!==42||(await import('./missing-parent.mjs')).value!==43||globalThis.parentEffects!==1)throw Error('repair retry');"
 "let namedAgain,evalAgain;try{await import('./named-parent.mjs')}catch(e){namedAgain=e}try{await import('./evaluation.mjs')}catch(e){evalAgain=e}"
 "if(namedAgain!==named||evalAgain!==evaluation||globalThis.evalEffects!==1||(process.env.QAPLET_FORMAT_ORACLE!=='1'&&globalThis.errorReads!==undefined))throw Error('sticky jobs');"
 "if((await import('./evaluation.mjs?new#job')).value!==45)throw Error('new identity');act('observe');\n";
 CHECK(!write_file(s,"entry.mjs",source)&&!write_file(s,"syntax.js","export const value=;\n")&&!write_file(s,"missing-parent.mjs","import {value} from './missing-child.mjs';globalThis.parentEffects=(globalThis.parentEffects||0)+1;export {value};\n")&&!write_file(s,"named-child.mjs","export const existing=1;\n")&&!write_file(s,"named-parent.mjs","import {missing} from './named-child.mjs';export {missing};\n")&&!write_file(s,"evaluation.mjs","globalThis.evalEffects=(globalThis.evalEffects||0)+1;const error={};Object.defineProperty(error,'name',{get(){globalThis.errorReads=1;return 'SyntaxError'}});globalThis.failureMarker=error;throw error;\n"));
 qaplet_runtime *r=NULL;qaplet_m3_config c=config();CHECK(qaplet_create_m3(&c,&r,NULL)==QAPLET_OK);qaplet_snapshot before=QAPLET_SNAPSHOT_INIT;CHECK(qaplet_get_snapshot(r,&before,NULL)==QAPLET_OK&&!registration(r,s));char path[8192];snprintf(path,sizeof(path),"%s/entry.mjs",s->directory);qaplet_progress p=QAPLET_PROGRESS_INIT;qaplet_code code=execute(r,path,&p);if(code){char text[1024];qaplet_result result=QAPLET_RESULT_INIT;qaplet_diagnostic d=QAPLET_DIAGNOSTIC_INIT;d.message=text;d.capacity=sizeof(text);qaplet_get_result(r,&result,&d);fprintf(stderr,"repair result=%u %s\n",code,text);}CHECK(code==QAPLET_OK&&p.phase==QAPLET_PHASE_DONE&&s->repairs==1&&s->observed==1&&s->busy==1&&!s->unsafe);
 qaplet_snapshot after=QAPLET_SNAPSHOT_INIT;CHECK(qaplet_get_snapshot(r,&after,NULL)==QAPLET_OK&&after.module_count==before.module_count+9); /* Host, entry and seven distinct complete file URLs; repair does not erase identities. */
 CHECK(!finish(r));return 0;
}
static int metadata(state *s){
 const char *dirs[]={"present","absent","invalid","cache"};for(unsigned i=0;i<4;i++){char path[8192];snprintf(path,sizeof(path),"%s/%s",s->directory,dirs[i]);CHECK(!mkdir(path,0700));}
 CHECK(!write_file(s,"package.json","{\"type\":\"commonjs\"}\n")&&!write_file(s,"present/package.json","{\"type\":\"module\"}\n")&&!write_file(s,"present/one.js","export const value=41;\n")&&!write_file(s,"present/two.js","export const value=42;\n")&&!write_file(s,"absent/one.js","module.exports=43;\n")&&!write_file(s,"absent/two.js","module.exports=44;\n")&&!write_file(s,"invalid/package.json","{\n")&&!write_file(s,"invalid/one.js","module.exports=45;\n")&&!write_file(s,"cache/package.json","{\"type\":\"commonjs\"}\n")&&!write_file(s,"cache/one.js","globalThis.cacheRuns=(globalThis.cacheRuns||0)+1;module.exports=globalThis.cacheRuns;\n"));
 const char *source="import(process.env.QAPLET_FORMAT_HOST||'host:format').then(async({act})=>{if((await import('./present/one.js')).value!==41||require('./absent/one.js')!==43||require('./cache/one.js')!==1)throw Error('initial metadata');let invalid;try{require('./invalid/one.js')}catch(e){invalid=e}if(invalid?.name!=='Error'||invalid.code!=='ERR_INVALID_PACKAGE_CONFIG'||invalid.path!==undefined||invalid.errno!==undefined||invalid.syscall!==undefined)throw Error('invalid package');const item=module.children.find(m=>m.filename.endsWith('cache/one.js')||m.filename.endsWith('cache\\\\one.js'));act('metadata');delete require.cache[item.filename];if((await import('./present/two.js')).value!==42||require('./absent/two.js')!==44||require('./invalid/one.js')!==45||require('./cache/one.js')!==2)throw Error('fixed versus retryable configuration');act('observe');});\n";
 CHECK(!write_file(s,"entry.cjs",source));qaplet_runtime *r=NULL;qaplet_m3_config c=config();CHECK(qaplet_create_m3(&c,&r,NULL)==QAPLET_OK&&!registration(r,s));char path[8192];snprintf(path,sizeof(path),"%s/entry.cjs",s->directory);qaplet_progress p=QAPLET_PROGRESS_INIT;CHECK(execute(r,path,&p)==QAPLET_OK&&p.phase==QAPLET_PHASE_DONE&&s->repairs==1&&s->observed==1);qaplet_node_module_snapshot m=QAPLET_NODE_MODULE_SNAPSHOT_INIT;CHECK(qaplet_get_node_module_snapshot(r,&m,NULL)==QAPLET_OK&&m.package_scopes_current>=5&&m.package_metadata_current_bytes>0);CHECK(!finish(r));return 0;
}
static int bom_budget(state *s){
 char path[8192];snprintf(path,sizeof(path),"%s/one",s->directory);CHECK(!mkdir(path,0700));
 CHECK(!write_file(s,"one/a.js","globalThis.bomBudgetBody=(globalThis.bomBudgetBody||0)+1;export const value=42;\n"));
 const char *entry="import{act}from'host:format';let error;try{await import('./one/a.js')}catch(e){error=e}if(!(error instanceof RangeError)||error.code!=='ERR_QAPLET_LIMIT'||globalThis.bomBudgetBody!==undefined)throw Error('BOM raw-byte quota');act('small-package');if((await import('./one/a.js')).value!==42||globalThis.bomBudgetBody!==1)throw Error('BOM quota retry');act('observe');\n";
 CHECK(!write_file(s,"entry.mjs",entry)&&!write_file(s,"one/package.json","\xef\xbb\xbf{\"type\":\"module\"}"));
 qaplet_m3_config c=config();qaplet_node_resource_limits limits=QAPLET_NODE_RESOURCE_LIMITS_INIT;limits.package_json_bytes=19;
 qaplet_runtime *r=NULL;CHECK(qaplet_create_m3_with_resources(&c,&limits,&r,NULL,NULL)==QAPLET_OK&&!registration(r,s));
 snprintf(path,sizeof(path),"%s/entry.mjs",s->directory);qaplet_progress progress=QAPLET_PROGRESS_INIT;
 CHECK(execute(r,path,&progress)==QAPLET_OK&&progress.phase==QAPLET_PHASE_DONE&&s->observed==1&&!finish(r));
 CHECK(!write_file(s,"entry.mjs","if((await import('./one/a.js')).value!==42||globalThis.bomBudgetBody!==1)throw Error('exact BOM raw-byte boundary');\n")&&!write_file(s,"one/package.json","\xef\xbb\xbf{\"type\":\"module\"}"));
 limits.package_json_bytes=20;r=NULL;CHECK(qaplet_create_m3_with_resources(&c,&limits,&r,NULL,NULL)==QAPLET_OK);
 progress=(qaplet_progress)QAPLET_PROGRESS_INIT;CHECK(execute(r,path,&progress)==QAPLET_OK&&progress.phase==QAPLET_PHASE_DONE&&!finish(r));return 0;
}
static int deferred_formats(state *s){
 const char *names[]={"bad.json","bad.node","bad.wasm","bad.ts","bad.mts","bad.cts"};
 qaplet_m3_config c=config();char path[8192];
 for(unsigned i=0;i<sizeof(names)/sizeof(*names);++i){
  CHECK(!write_file(s,names[i],"globalThis.deferredBody=true;\n"));
  qaplet_runtime *r=NULL;CHECK(qaplet_create_m3(&c,&r,NULL)==QAPLET_OK);snprintf(path,sizeof(path),"%s/%s",s->directory,names[i]);
  qaplet_progress p=QAPLET_PROGRESS_INIT;CHECK(execute(r,path,&p)==QAPLET_UNSUPPORTED&&!finish(r));
 }
 const char *source="import('host:format').then(({act})=>{for(const name of ['bad.json','bad.node','bad.wasm','bad.ts','bad.mts','bad.cts']){let error;try{require('./'+name)}catch(e){error=e}if(!(error instanceof TypeError)||error.code!=='ERR_QAPLET_UNSUPPORTED'||globalThis.deferredBody!==undefined)throw Error('deferred format executed');}act('observe');});\n";
 CHECK(!write_file(s,"entry.cjs",source));qaplet_runtime *r=NULL;CHECK(qaplet_create_m3(&c,&r,NULL)==QAPLET_OK&&!registration(r,s));
 snprintf(path,sizeof(path),"%s/entry.cjs",s->directory);qaplet_progress p=QAPLET_PROGRESS_INIT;CHECK(execute(r,path,&p)==QAPLET_OK&&p.phase==QAPLET_PHASE_DONE&&s->observed==1&&!finish(r));
 const char *esm="import{act}from'host:format';for(const name of ['bad.json','bad.node','bad.wasm','bad.ts','bad.mts','bad.cts']){let error;try{await import('./'+name)}catch(e){error=e}if(!(error instanceof TypeError)||error.code!=='ERR_QAPLET_UNSUPPORTED'||globalThis.deferredBody!==undefined)throw Error('deferred ESM format executed');}act('observe');\n";
 CHECK(!write_file(s,"entry.mjs",esm));r=NULL;CHECK(qaplet_create_m3(&c,&r,NULL)==QAPLET_OK&&!registration(r,s));
 snprintf(path,sizeof(path),"%s/entry.mjs",s->directory);p=(qaplet_progress)QAPLET_PROGRESS_INIT;CHECK(execute(r,path,&p)==QAPLET_OK&&p.phase==QAPLET_PHASE_DONE&&s->observed==2&&!finish(r));return 0;
}
static int resources(state *s,const char *mode) {
 qaplet_m3_config c=config();qaplet_node_resource_limits limits=QAPLET_NODE_RESOURCE_LIMITS_INIT;size_t parent_payload=0;
 if(!strcmp(mode,"native-byte")){c.native.limits.operation_data_bytes=c.native.limits.process_data_bytes=4096;c.native.limits.io_block_bytes=1024;c.native.limits.work_input_bytes=c.native.limits.work_output_bytes=1024;}
 if(!strcmp(mode,"warning-byte")){c.native.limits.operation_data_bytes=c.native.limits.process_data_bytes=c.native.limits.io_block_bytes=64;c.native.limits.work_input_bytes=c.native.limits.work_output_bytes=32;}
 qaplet_runtime *baseline=NULL;CHECK(qaplet_create_m3(&c,&baseline,NULL)==QAPLET_OK);
 qaplet_snapshot base=QAPLET_SNAPSHOT_INIT;CHECK(qaplet_get_snapshot(baseline,&base,NULL)==QAPLET_OK);
 qaplet_node_resource_limits defaults=QAPLET_NODE_RESOURCE_LIMITS_INIT;CHECK(qaplet_get_node_resource_limits(baseline,&defaults,NULL)==QAPLET_OK);
 CHECK(defaults.package_json_bytes==262144&&defaults.package_scopes==256&&defaults.package_metadata_bytes==2097152&&defaults.resolver_entries==1024&&defaults.resolver_bytes==1048576);
 CHECK(base.limits.source_bytes==4194304&&base.limits.source_cache_bytes==33554432&&base.limits.module_count==256&&base.limits.native_storage_bytes==16777216);
 CHECK(!query_contract(baseline)&&!finish(baseline));
 char path[8192];snprintf(path,sizeof(path),"%s/one",s->directory);CHECK(!mkdir(path,0700));snprintf(path,sizeof(path),"%s/two",s->directory);CHECK(!mkdir(path,0700));
 CHECK(!write_file(s,"one/package.json","{\"type\":\"module\"}\n")&&!write_file(s,"two/package.json","{\"type\":\"module\"}\n")&&!write_file(s,"one/a.js","export const value=42;\n")&&!write_file(s,"two/b.js","export const value=43;\n")&&!write_file(s,"small.mjs","export const value=42;\n"));
 char large[2049];memset(large,' ',2048);memcpy(large,"export const value=42;",21);large[2048]=0;CHECK(!write_file(s,"large.mjs",large));
 const char *source=NULL;int root_limit=0;
 if(!strcmp(mode,"package-count")) {
  limits.package_scopes=1;
  source="import{act}from'host:format';const first=await import('./one/a.js');let e;try{await import('./two/b.js')}catch(x){e=x}if(!(e instanceof RangeError)||e.code!=='ERR_QAPLET_LIMIT'||(await import('./one/a.js'))!==first)throw Error('fixed scope count');act('observe');";
 } else if(!strcmp(mode,"package-json")) {
  limits.package_json_bytes=64;char data[257];memset(data,' ',256);memcpy(data,"{\"type\":\"module\"}",17);data[256]=0;CHECK(!write_file(s,"one/package.json",data));
  source="import{act}from'host:format';let e;try{await import('./one/a.js')}catch(x){e=x}if(!(e instanceof RangeError)||e.code!=='ERR_QAPLET_LIMIT')throw Error('single package bytes');act('small-package');if((await import('./one/a.js')).value!==42)throw Error('package precheck retry');act('observe');";
 } else if(!strcmp(mode,"package-bytes")) {
  limits.package_metadata_bytes=1;
  source="import{act}from'host:format';let e;try{await import('./one/a.js')}catch(x){e=x}if(!(e instanceof RangeError)||e.code!=='ERR_QAPLET_LIMIT')throw Error('metadata bytes');if((await import('./small.mjs')).value!==42)throw Error('precheck recovery');act('observe');";
 } else if(!strcmp(mode,"module-count")) {
  c.base.limits.module_count=base.module_count+3;
  source="import{act}from'host:format';const first=await import('./small.mjs?a');let e;try{await import('./small.mjs?b')}catch(x){e=x}if(!(e instanceof RangeError)||e.code!=='ERR_QAPLET_LIMIT'||(await import('./small.mjs?a'))!==first)throw Error('URL module count');act('observe');";
 } else if(!strcmp(mode,"source-byte")) {
  c.base.limits.source_bytes=1024;
  source="import{act}from'host:format';let e;try{await import('./large.mjs')}catch(x){e=x}if(!(e instanceof RangeError)||e.code!=='ERR_QAPLET_LIMIT')throw Error('single source');act('small-source');if((await import('./large.mjs')).value!==42)throw Error('source precheck retry');act('observe');";
 } else if(!strcmp(mode,"source-cache")) {
  c.base.limits.source_cache_bytes=1024;char data[501];memset(data,' ',500);memcpy(data,"export const value=42;",21);data[500]=0;CHECK(!write_file(s,"small.mjs",data));
  source="import{act}from'host:format';const first=await import('./small.mjs?a');let e;try{await import('./small.mjs?b')}catch(x){e=x}if(!(e instanceof RangeError)||e.code!=='ERR_QAPLET_LIMIT'||(await import('./small.mjs?a'))!==first)throw Error('raw source cache');act('observe');";
 } else if(!strcmp(mode,"resolver-count")) {
  limits.resolver_entries=2;
  source="import{act}from'host:format';const first=await import('./small.mjs?a');let e;try{await import('./small.mjs?b')}catch(x){e=x}if(!(e instanceof RangeError)||e.code!=='ERR_QAPLET_LIMIT'||(await import('./small.mjs?a'))!==first)throw Error('shared resolver count');act('observe');";
 } else if(!strcmp(mode,"resolver-byte")) {
  limits.resolver_bytes=1;root_limit=1;source="throw Error('root should not execute');";
 } else if(!strcmp(mode,"native-byte")) {
  c.base.limits.native_storage_bytes=base.native_peak_bytes+16384;
  /* Creation has temporary native storage. A payload must exceed actual free
   * capacity, rather than merely the margin above the creation peak. */
  size_t payload=parent_payload=200000;CHECK(payload<defaults.package_json_bytes&&payload<base.limits.source_bytes&&payload>c.base.limits.native_storage_bytes-base.native_current_bytes);
  char *data=malloc(payload+1);CHECK(data);memset(data,' ',payload);memcpy(data,"{\"type\":\"module\"}",17);data[payload]=0;CHECK(!write_file(s,"one/package.json",data));free(data);
  source="import{act}from'host:format';let e;try{await import('./one/a.js')}catch(x){e=x}if(!(e instanceof RangeError)||e.code!=='ERR_QAPLET_LIMIT')throw Error('native metadata parent quota');if((await import('./small.mjs')).value!==42)throw Error('native precheck recovery');act('observe');";
 } else if(!strcmp(mode,"warning-byte")) {
  CHECK(!write_file(s,"one/package.json","{}\n")&&!write_file(s,"one/a.js","globalThis.warningBody=true;export const value=42;\n"));
  source="import{act}from'host:format';let e;try{await import('./one/a.js')}catch(x){e=x}if(!(e instanceof RangeError)||e.code!=='ERR_QAPLET_LIMIT'||globalThis.warningBody!==undefined)throw Error('warning admission');if((await import('./small.mjs')).value!==42)throw Error('warning precheck recovery');act('observe');";
 }
 CHECK(source&&!write_file(s,"entry.mjs",source));qaplet_runtime *r=NULL;CHECK(qaplet_create_m3_with_resources(&c,&limits,&r,NULL,NULL)==QAPLET_OK&&!registration(r,s));
 if(parent_payload){qaplet_snapshot actual=QAPLET_SNAPSHOT_INIT;CHECK(qaplet_get_snapshot(r,&actual,NULL)==QAPLET_OK);CHECK(parent_payload>actual.limits.native_storage_bytes-actual.native_current_bytes);}
 snprintf(path,sizeof(path),"%s/entry.mjs",s->directory);qaplet_progress progress=QAPLET_PROGRESS_INIT;qaplet_code code=execute(r,path,&progress);
 if(code!=(root_limit?QAPLET_RESOURCE_LIMIT:QAPLET_OK)){char text[1024];qaplet_result result=QAPLET_RESULT_INIT;qaplet_diagnostic diagnostic=QAPLET_DIAGNOSTIC_INIT;diagnostic.message=text;diagnostic.capacity=sizeof(text);qaplet_get_result(r,&result,&diagnostic);qaplet_snapshot failed=QAPLET_SNAPSHOT_INIT;qaplet_get_snapshot(r,&failed,NULL);fprintf(stderr,"resource mode=%s code=%u diagnostic=%s native=%llu peak=%llu limit=%llu observed=%u\n",mode,code,text,(unsigned long long)failed.native_current_bytes,(unsigned long long)failed.native_peak_bytes,(unsigned long long)failed.limits.native_storage_bytes,s->observed);}
 CHECK(code==(root_limit?QAPLET_RESOURCE_LIMIT:QAPLET_OK));
 qaplet_snapshot core=QAPLET_SNAPSHOT_INIT;qaplet_node_module_snapshot snapshot=QAPLET_NODE_MODULE_SNAPSHOT_INIT;
 CHECK(qaplet_get_snapshot(r,&core,NULL)==QAPLET_OK&&core.lifecycle==QAPLET_OPEN&&!core.termination_reason&&core.native_peak_bytes<=core.limits.native_storage_bytes);
 CHECK(qaplet_get_node_module_snapshot(r,&snapshot,NULL)==QAPLET_OK);
 CHECK(qaplet_get_node_resource_limits(r,&defaults,NULL)==QAPLET_OK&&snapshot.package_scopes_peak<=defaults.package_scopes&&snapshot.package_metadata_peak_bytes<=defaults.package_metadata_bytes&&snapshot.resolver_entries_peak<=defaults.resolver_entries&&snapshot.resolver_peak_bytes<=defaults.resolver_bytes);
 if(!root_limit)CHECK(s->observed==1&&s->busy==1&&progress.phase==QAPLET_PHASE_DONE);
 CHECK(!finish(r));return 0;
}
typedef struct {qaplet_runtime *runtime;int passed;} query_state;
static void *foreign_query(void *opaque){query_state *state=opaque;qaplet_node_module_snapshot s=QAPLET_NODE_MODULE_SNAPSHOT_INIT;state->passed=qaplet_get_node_module_snapshot(state->runtime,&s,NULL)==QAPLET_OK;return NULL;}
static int lifetime(state *s,const char *mode) {
 CHECK(!write_file(s,"package.json","{\"type\":\"module\"}\n")&&!write_file(s,"child.js","export const value=42;\n"));
 int entry_url=!strcmp(mode,"entry-url");
 int candidate_close=!strcmp(mode,"candidate-close");
 const char *source=entry_url ? "import{act}from'host:format';import{value}from'./child.js';if(value!==42||!import.meta.main||import.meta.url.length<50000||!import.meta.url.endsWith('#main')||!import.meta.filename.endsWith('entry.mjs'))throw Error('complete main URL');act('observe');" : candidate_close ? "import{act}from'host:format';import'./child.js';Promise.reject({get name(){act('unsafe');return 'Error'},get message(){act('unsafe');return 'candidate'}});act('observe');Promise.resolve().then(()=>act('unsafe'));await new Promise(()=>{});" : !strcmp(mode,"pending") ? "import{act}from'host:format';import{value}from'./child.js';if(value!==42)throw Error('loaded');act('observe');await new Promise(()=>{});act('unsafe');" : "import{act}from'host:format';import'./child.js';Promise.reject({get name(){act('unsafe');return 'Error'},get message(){act('unsafe');return 'candidate'}});try{act('stop')}catch{}act('unsafe');";
 CHECK(!write_file(s,"entry.mjs",source));qaplet_m3_config c=config();qaplet_runtime *r=NULL;CHECK(qaplet_create_m3(&c,&r,NULL)==QAPLET_OK&&!registration(r,s));
 char path[8192];snprintf(path,sizeof(path),"%s/entry.mjs",s->directory);char *url=NULL;
 if(entry_url){url=malloc(strlen(path)+50032);CHECK(url);if(path[0]=='/'&&path[2]=='/'&&path[1]>='A'&&path[1]<='Z')sprintf(url,"file:///%c:%s?",path[1],path+2);else sprintf(url,"file://%s?",path);size_t n=strlen(url);memset(url+n,'q',50000);memcpy(url+n+50000,"#main",6);}
 qaplet_progress progress=QAPLET_PROGRESS_INIT;qaplet_code code=candidate_close?qaplet_run_entry(r,path,strlen(path),&progress,NULL):execute(r,url?url:path,&progress);free(url);
 qaplet_snapshot before=QAPLET_SNAPSHOT_INIT;qaplet_node_module_snapshot metadata=QAPLET_NODE_MODULE_SNAPSHOT_INIT;
 CHECK(qaplet_get_snapshot(r,&before,NULL)==QAPLET_OK&&qaplet_get_node_module_snapshot(r,&metadata,NULL)==QAPLET_OK&&metadata.package_scopes_current==1&&metadata.package_metadata_current_bytes>0&&before.source_cache_bytes>0);
 query_state query={r,0};pthread_t thread;CHECK(!pthread_create(&thread,NULL,foreign_query,&query)&&!pthread_join(thread,NULL)&&query.passed);
 if(candidate_close)CHECK(code==QAPLET_OK&&progress.phase==QAPLET_PHASE_PENDING&&s->observed==1&&s->busy==1);
 else if(entry_url)CHECK(code==QAPLET_OK&&progress.phase==QAPLET_PHASE_DONE&&s->observed==1&&s->busy==1);
 else if(!strcmp(mode,"pending")) {
  CHECK(code==QAPLET_OK&&progress.phase==QAPLET_PHASE_PENDING&&s->observed==1&&s->busy==1);
  CHECK(qaplet_request_stop(r,NULL)==QAPLET_OK);qaplet_snapshot retained=QAPLET_SNAPSHOT_INIT;CHECK(qaplet_get_snapshot(r,&retained,NULL)==QAPLET_OK&&retained.source_cache_bytes==before.source_cache_bytes&&retained.module_count==before.module_count);
  qaplet_drive_result d=QAPLET_DRIVE_RESULT_INIT;CHECK(qaplet_run(r,&d,NULL)==QAPLET_EXECUTION_STOPPED);
 } else CHECK(code==QAPLET_EXECUTION_STOPPED&&s->stops==1);
 CHECK(!s->unsafe&&!finish(r));return 0;
}
typedef struct {unsigned calls;qaplet_snapshot snapshot;qaplet_node_resource_snapshot resources;} held_observation;
static qaplet_code held_mark(qaplet_runtime *r,uint64_t call,size_t argc,const qaplet_value *argv,void *opaque){
 (void)call;(void)argv;held_observation *seen=opaque;if(argc)return QAPLET_HOST_ERROR;
 seen->snapshot=(qaplet_snapshot)QAPLET_SNAPSHOT_INIT;seen->resources=(qaplet_node_resource_snapshot)QAPLET_NODE_RESOURCE_SNAPSHOT_INIT;
 if(qaplet_get_snapshot(r,&seen->snapshot,NULL)||qaplet_get_node_resource_snapshot(r,&seen->resources,NULL))return QAPLET_HOST_ERROR;
 ++seen->calls;return QAPLET_OK;
}
static int held_native(state *s,int unhandled){
 qaplet_m3_config c=config();c.native.limits.operation_data_bytes=c.native.limits.process_data_bytes=4096;c.native.limits.io_block_bytes=1024;c.native.limits.work_input_bytes=c.native.limits.work_output_bytes=1024;
 qaplet_runtime *baseline=NULL;CHECK(qaplet_create_m3(&c,&baseline,NULL)==QAPLET_OK);qaplet_snapshot base=QAPLET_SNAPSHOT_INIT;CHECK(qaplet_get_snapshot(baseline,&base,NULL)==QAPLET_OK&&!finish(baseline));c.base.limits.native_storage_bytes=base.native_peak_bytes+262144;
 const char *prefix="import{mark}from'host:held-native';globalThis.heldNative=[];let full=false;try{for(;;)heldNative.push(Buffer.alloc(1))}catch(e){if(!(e instanceof RangeError)||e.code!=='ERR_QAPLET_LIMIT')throw e;full=true;}if(!full)throw Error('held native fixture');mark();";
 const char *caught="let error;try{await import('./small.mjs')}catch(e){error=e}if(!(error instanceof RangeError)||error.code!=='ERR_QAPLET_LIMIT')throw Error('recoverable import with held native');";
 char source[2048];snprintf(source,sizeof(source),"%s%s",prefix,unhandled?"import('./small.mjs');":caught);
 CHECK(!write_file(s,"entry.mjs",source)&&!write_file(s,"small.mjs","export const value=42;\n"));char path[8192];snprintf(path,sizeof(path),"%s/entry.mjs",s->directory);
 qaplet_runtime *r=NULL;CHECK(qaplet_create_m3(&c,&r,NULL)==QAPLET_OK);held_observation seen={0};qaplet_host_export e=QAPLET_HOST_EXPORT_INIT;e.name="mark";e.name_length=4;e.kind=QAPLET_HOST_FUNCTION;e.function=held_mark;e.userdata=&seen;qaplet_host_module module=QAPLET_HOST_MODULE_INIT;module.name="host:held-native";module.name_length=16;module.exports=&e;module.export_count=1;CHECK(qaplet_register_host_module(r,&module,NULL)==QAPLET_OK);
 qaplet_progress p=QAPLET_PROGRESS_INIT;qaplet_code code=execute(r,path,&p);
 qaplet_snapshot actual=QAPLET_SNAPSHOT_INIT;qaplet_node_resource_snapshot resources=QAPLET_NODE_RESOURCE_SNAPSHOT_INIT;CHECK(qaplet_get_snapshot(r,&actual,NULL)==QAPLET_OK&&qaplet_get_node_resource_snapshot(r,&resources,NULL)==QAPLET_OK);
 if(seen.calls!=1||seen.snapshot.termination_reason||!seen.resources.backing_current_bytes||seen.snapshot.limits.native_storage_bytes-seen.snapshot.native_current_bytes>=strlen(path))fprintf(stderr,"held precondition calls=%u reason=%u backing=%llu remaining=%llu code=%u\n",seen.calls,seen.snapshot.termination_reason,(unsigned long long)seen.resources.backing_current_bytes,(unsigned long long)(seen.snapshot.limits.native_storage_bytes-seen.snapshot.native_current_bytes),code);
 CHECK(seen.calls==1&&!seen.snapshot.termination_reason&&seen.resources.backing_current_bytes>0&&seen.snapshot.limits.native_storage_bytes-seen.snapshot.native_current_bytes<strlen(path));
 if(code!=(unhandled?QAPLET_RESOURCE_LIMIT:QAPLET_OK))fprintf(stderr,"held native code=%u reason=%u proved-held=%llu remaining=%llu backing=%llu\n",code,actual.termination_reason,(unsigned long long)seen.resources.backing_current_bytes,(unsigned long long)(actual.limits.native_storage_bytes-actual.native_current_bytes),(unsigned long long)resources.backing_current_bytes);
 CHECK(code==(unhandled?QAPLET_RESOURCE_LIMIT:QAPLET_OK)&&!actual.termination_reason&&p.phase==QAPLET_PHASE_DONE);
 /* URL temporaries may actually retire after the import. User-held Buffer
  * storage stays live; the exhaustion precondition was checked at mark(). */
 CHECK(actual.native_current_bytes>base.native_current_bytes&&resources.backing_current_bytes>0);
 CHECK(!finish(r));return 0;
}
static int warning_failure(state *s){
 CHECK(!write_file(s,"package.json","{}\n")&&!write_file(s,"body.js","import{act}from'host:format';act('unsafe');export const value=42;\n"));
 CHECK(!write_file(s,"entry.mjs","import{act}from'host:format';import process from'node:process';process.removeAllListeners('warning');process.on('warning',()=>{throw Error('format warning listener failure')});try{await import('./body.js')}catch{act('unsafe')}act('unsafe');\n"));
 qaplet_m3_config c=config();qaplet_runtime *r=NULL;CHECK(qaplet_create_m3(&c,&r,NULL)==QAPLET_OK&&!registration(r,s));char path[8192];snprintf(path,sizeof(path),"%s/entry.mjs",s->directory);qaplet_progress p=QAPLET_PROGRESS_INIT;qaplet_code code=execute(r,path,&p);
 qaplet_snapshot core=QAPLET_SNAPSHOT_INIT;qaplet_m3_snapshot node=QAPLET_M3_SNAPSHOT_INIT;CHECK(qaplet_get_snapshot(r,&core,NULL)==QAPLET_OK&&qaplet_get_m3_snapshot(r,&node,NULL)==QAPLET_OK);
 CHECK(code==QAPLET_JS_EXCEPTION&&!s->unsafe&&!core.termination_reason&&core.lifecycle==QAPLET_OPEN&&p.phase==QAPLET_PHASE_DONE&&node.application==QAPLET_APP_FINISHED&&!node.root_settled);
 CHECK(!finish(r));return 0;
}
typedef struct {qaplet_runtime *runtime;unsigned stopped;} warning_wait;
typedef struct {pthread_mutex_t mutex;pthread_cond_t condition;unsigned entered,released;} warning_executor;
static qaplet_code hold_warning_executor(qaplet_work_context *context,const void *input,size_t length,qaplet_work_output *output,void *opaque){
 (void)context;(void)input;(void)length;(void)output;warning_executor *g=opaque;
 pthread_mutex_lock(&g->mutex);g->entered=1;pthread_cond_broadcast(&g->condition);while(!g->released)pthread_cond_wait(&g->condition,&g->mutex);pthread_mutex_unlock(&g->mutex);return QAPLET_OK;
}
static void *stop_warning_wait(void *opaque){
 warning_wait *w=opaque;
 for(unsigned i=0;i<2000;++i){qaplet_m2_snapshot m=QAPLET_M2_SNAPSHOT_INIT;
  if(!qaplet_get_m2_snapshot(w->runtime,&m,NULL)&&m.wait_calls){w->stopped=qaplet_request_stop(w->runtime,NULL)==QAPLET_OK;break;}usleep(1000);
 }return NULL;
}
static int warning_drain(state *s,const char *mode){
 int normal=!strcmp(mode,"warning-drain"),stop=!strcmp(mode,"warning-drain-stop"),broken=!strcmp(mode,"warning-drain-error");
 CHECK(!write_file(s,"package.json","{}\n")&&!write_file(s,"body.js","export const value=42;\n"));
 CHECK(!write_file(s,"entry.mjs","import{act}from'host:format';import process from'node:process';process.on('warning',()=>{Promise.resolve().then(()=>act('unsafe'));throw Error('warning listener failure')});await import('./body.js');act('unsafe');\n"));
 int saved=-1,pipes[2]={-1,-1};
 if(!normal){
  CHECK(!pipe(pipes)&&fcntl(pipes[1],F_SETFL,O_NONBLOCK)>=0);
  if(broken){CHECK(!close(pipes[0]));pipes[0]=-1;}
  else {char bytes[4096];memset(bytes,'x',sizeof(bytes));ssize_t n;do{n=write(pipes[1],bytes,sizeof(bytes));}while(n>0);CHECK(n<0&&(errno==EAGAIN||errno==EWOULDBLOCK));}
  saved=dup(2);CHECK(saved>=0&&dup2(pipes[1],2)==2);
 }
 qaplet_m3_config c=config();c.stdio[2]=QAPLET_NODE_STDIO_ATTACH;if(!normal&&!stop&&!broken)c.base.limits.execution_timeout_ms=200;
 qaplet_runtime *r=NULL;qaplet_code creation=qaplet_create_m3(&c,&r,NULL);
 if(saved>=0){CHECK(dup2(saved,2)==2&&!close(saved)&&!close(pipes[1]));}
 CHECK(creation==QAPLET_OK&&!registration(r,s));
 warning_executor gate={.mutex=PTHREAD_MUTEX_INITIALIZER,.condition=PTHREAD_COND_INITIALIZER};
 if(normal){
  qaplet_work_handler h=QAPLET_WORK_HANDLER_INIT;h.name="held";h.name_length=4;h.function=hold_warning_executor;h.userdata=&gate;h.input_bytes=h.output_bytes=1;
  qaplet_work_task task=QAPLET_WORK_TASK_INIT;unsigned char input=42;
  CHECK(qaplet_register_work_handler(r,&h,NULL)==QAPLET_OK&&qaplet_work_submit(r,"held",4,&input,1,&task,NULL)==QAPLET_OK);
  pthread_mutex_lock(&gate.mutex);while(!gate.entered)pthread_cond_wait(&gate.condition,&gate.mutex);pthread_mutex_unlock(&gate.mutex);
 }
 warning_wait waiting={.runtime=r};pthread_t thread;if(stop)CHECK(!pthread_create(&thread,NULL,stop_warning_wait,&waiting));
 char path[8192];snprintf(path,sizeof(path),"%s/entry.mjs",s->directory);qaplet_progress p=QAPLET_PROGRESS_INIT;qaplet_code code=execute(r,path,&p);if(stop)CHECK(!pthread_join(thread,NULL)&&waiting.stopped);
 qaplet_snapshot core=QAPLET_SNAPSHOT_INIT;qaplet_m2_snapshot native=QAPLET_M2_SNAPSHOT_INIT;qaplet_m2_diagnostic detail=QAPLET_M2_DIAGNOSTIC_INIT;
 CHECK(qaplet_get_snapshot(r,&core,NULL)==QAPLET_OK&&qaplet_get_m2_snapshot(r,&native,NULL)==QAPLET_OK&&qaplet_get_m2_diagnostic(r,&detail,NULL)==QAPLET_OK&&!s->unsafe);
 qaplet_code expected=stop?QAPLET_EXECUTION_STOPPED:!normal&&!broken?QAPLET_DEADLINE_EXCEEDED:QAPLET_JS_EXCEPTION;
 CHECK(code==expected&&p.phase==QAPLET_PHASE_DONE);
 if(normal||broken)CHECK(core.lifecycle==QAPLET_OPEN&&!core.termination_reason);else CHECK(core.termination_reason==expected&&native.wait_calls>0);
 if(pipes[0]>=0)CHECK(!close(pipes[0]));
 if(broken){
  CHECK(detail.cleanup_reason==QAPLET_IO_ERROR&&detail.cleanup_error_domain==QAPLET_ERROR_DOMAIN_ERRNO&&detail.cleanup_error==EPIPE);
  CHECK(qaplet_close(r,NULL)==QAPLET_IO_ERROR);qaplet_drive_result d=QAPLET_DRIVE_RESULT_INIT;
  CHECK(qaplet_quiesce(r,1000,&d,NULL)==QAPLET_IO_ERROR&&d.reason==QAPLET_DRIVE_QUIESCENT&&qaplet_destroy(r,NULL)==QAPLET_OK);
 }else if(normal){
  qaplet_work_snapshot work=QAPLET_WORK_SNAPSHOT_INIT;qaplet_drive_result d=QAPLET_DRIVE_RESULT_INIT;
  CHECK(qaplet_get_work_snapshot(r,&work,NULL)==QAPLET_OK&&work.running==1&&work.operations==1&&work.data_bytes>0);
  CHECK(qaplet_close(r,NULL)==QAPLET_OK&&qaplet_quiesce(r,0,&d,NULL)==QAPLET_OK&&d.reason==QAPLET_DRIVE_WAIT_TIMEOUT&&qaplet_destroy(r,NULL)==QAPLET_BUSY);
  pthread_mutex_lock(&gate.mutex);gate.released=1;pthread_cond_broadcast(&gate.condition);pthread_mutex_unlock(&gate.mutex);
  CHECK(!finish(r));
 }else CHECK(!finish(r));
 CHECK(!pthread_cond_destroy(&gate.condition)&&!pthread_mutex_destroy(&gate.mutex));
 return 0;
}
int main(int argc,char **argv){CHECK(argc==3);state s={0};CHECK(strlen(argv[2])<sizeof(s.directory));strcpy(s.directory,argv[2]);const char *mode=argv[1];
 int code=!strncmp(mode,"warning-drain",13)?warning_drain(&s,mode):!strcmp(mode,"repair")?repair(&s):!strcmp(mode,"deferred-formats")?deferred_formats(&s):!strcmp(mode,"package-bom")?bom_budget(&s):!strcmp(mode,"metadata")?metadata(&s):!strcmp(mode,"warning-throw")?warning_failure(&s):!strcmp(mode,"native-held")||!strcmp(mode,"native-held-unhandled")?held_native(&s,!strcmp(mode,"native-held-unhandled")):!strcmp(mode,"pending")||!strcmp(mode,"stop")||!strcmp(mode,"entry-url")||!strcmp(mode,"candidate-close")?lifetime(&s,mode):resources(&s,mode);
 if(!code)puts("format public C: pass");return code;}
