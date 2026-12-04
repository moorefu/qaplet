/* SPDX-License-Identifier: MIT */
/* Controlled libc refusals during an accepted module operation. Public SDK
 * observations establish first cause, not private allocation counts. */
#include "qaplet.h"
#include <errno.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#define CHECK(x) do{if(!(x)){fprintf(stderr,"format allocation fault %d\n",__LINE__);return 1;}}while(0)
static int armed,kind,denied,unsafe;
void *__real_calloc(size_t,size_t);
void *__wrap_calloc(size_t count,size_t size){if(armed&&!kind){armed=0;denied=1;errno=ENOMEM;return NULL;}return __real_calloc(count,size);}
char *__real_realpath(const char *,char *);
char *__wrap_realpath(const char *path,char *resolved){if(armed&&kind==1&&strstr(path,"fault-target.mjs")){armed=0;denied=1;errno=ENOMEM;return NULL;}return __real_realpath(path,resolved);}
void *__real_malloc(size_t);
void *__wrap_malloc(size_t bytes){if(armed&&kind==2){armed=0;denied=1;errno=ENOMEM;return NULL;}return __real_malloc(bytes);}
static qaplet_code arm(qaplet_runtime *r,uint64_t call,size_t argc,const qaplet_value *argv,void *data){(void)r;(void)call;(void)argc;(void)argv;(void)data;armed=1;return QAPLET_OK;}
static qaplet_code after(qaplet_runtime *r,uint64_t call,size_t argc,const qaplet_value *argv,void *data){(void)r;(void)call;(void)argc;(void)argv;(void)data;unsafe=1;return QAPLET_OK;}
int main(int argc,char **argv){
 CHECK(argc==3);kind=!strcmp(argv[1],"realpath")?1:!strcmp(argv[1],"malloc")?2:0;qaplet_m3_config c=QAPLET_M3_CONFIG_INIT;c.stdio[0]=c.stdio[1]=c.stdio[2]=QAPLET_NODE_STDIO_IGNORE;
 qaplet_runtime *r=NULL;CHECK(qaplet_create_m3(&c,&r,NULL)==QAPLET_OK);
 qaplet_host_export e[2]={QAPLET_HOST_EXPORT_INIT,QAPLET_HOST_EXPORT_INIT};e[0].name="arm";e[0].name_length=3;e[0].kind=QAPLET_HOST_FUNCTION;e[0].function=arm;e[1].name="after";e[1].name_length=5;e[1].kind=QAPLET_HOST_FUNCTION;e[1].function=after;
 qaplet_host_module m=QAPLET_HOST_MODULE_INIT;m.name="host:format-fault";m.name_length=17;m.exports=e;m.export_count=2;CHECK(qaplet_register_host_module(r,&m,NULL)==QAPLET_OK);
 qaplet_progress p=QAPLET_PROGRESS_INIT;qaplet_code code=qaplet_run_entry(r,argv[2],strlen(argv[2]),&p,NULL);
 for(unsigned i=0;!code&&p.phase==QAPLET_PHASE_PENDING&&i<128;++i)code=qaplet_pump(r,&p,NULL);
 if(kind==1){
  CHECK(code==QAPLET_OK&&p.phase==QAPLET_PHASE_DONE&&denied&&unsafe);
  qaplet_snapshot core=QAPLET_SNAPSHOT_INIT;CHECK(qaplet_get_snapshot(r,&core,NULL)==QAPLET_OK&&core.lifecycle==QAPLET_OPEN&&core.termination_reason==QAPLET_OK);
  CHECK(qaplet_close(r,NULL)==QAPLET_OK&&qaplet_destroy(r,NULL)==QAPLET_OK);
  puts("format controlled OS ENOMEM recovery: pass");return 0;
 }
 if(code!=QAPLET_MEMORY_LIMIT||!denied||unsafe)fprintf(stderr,"allocation mode=%d code=%u denied=%d unsafe=%d\n",kind,code,denied,unsafe);
 CHECK(code==QAPLET_MEMORY_LIMIT&&denied&&!unsafe);
 qaplet_snapshot core=QAPLET_SNAPSHOT_INIT;CHECK(qaplet_get_snapshot(r,&core,NULL)==QAPLET_OK&&core.lifecycle==QAPLET_FAILED&&core.termination_reason==QAPLET_MEMORY_LIMIT);
 CHECK(qaplet_request_stop(r,NULL)==QAPLET_OK&&qaplet_get_snapshot(r,&core,NULL)==QAPLET_OK&&core.termination_reason==QAPLET_MEMORY_LIMIT);
 CHECK(qaplet_close(r,NULL)==QAPLET_OK&&qaplet_get_snapshot(r,&core,NULL)==QAPLET_OK&&!core.module_count&&!core.source_cache_bytes&&!core.engine_current_bytes&&qaplet_destroy(r,NULL)==QAPLET_OK);
 qaplet_runtime *fresh=NULL;CHECK(qaplet_create_m3(&c,&fresh,NULL)==QAPLET_OK&&qaplet_close(fresh,NULL)==QAPLET_OK&&qaplet_destroy(fresh,NULL)==QAPLET_OK);
 puts("format controlled allocation first cause: pass");return 0;
}
