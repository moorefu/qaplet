/* SPDX-License-Identifier: MIT */
/* Controlled allocation probe: a public Host arms a named allocator family.
 * No private fields, allocation ordinal, size, or exception text is asserted. */
#include "qaplet.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
static int armed,engine,forbidden,observed_null;
void *__real_calloc(size_t,size_t);void *__real_malloc(size_t);
void *__wrap_calloc(size_t n,size_t size){if(armed&&!engine){observed_null=1;return NULL;}return __real_calloc(n,size);}
void *__wrap_malloc(size_t size){if(armed&&engine){observed_null=1;return NULL;}return __real_malloc(size);}
#define CHECK(x) do{if(!(x)){fprintf(stderr,"checkpoint allocation probe line %d: %s\n",__LINE__,#x);return 1;}}while(0)
static qaplet_code arm(qaplet_runtime *r,uint64_t call,size_t n,const qaplet_value *a,void *opaque){(void)r;(void)call;(void)n;(void)a;(void)opaque;armed=1;return QAPLET_OK;}
static qaplet_code fail(qaplet_runtime *r,uint64_t call,size_t n,const qaplet_value *a,void *opaque){(void)r;(void)call;(void)n;(void)a;(void)opaque;++forbidden;return QAPLET_OK;}
int main(int argc,char **argv){CHECK(argc==3);engine=!strcmp(argv[1],"engine");qaplet_m3_config c=QAPLET_M3_CONFIG_INIT;c.stdio[0]=c.stdio[1]=c.stdio[2]=QAPLET_NODE_STDIO_IGNORE;qaplet_runtime *r=NULL;CHECK(qaplet_create_m3(&c,&r,NULL)==QAPLET_OK);qaplet_host_export e[2]={QAPLET_HOST_EXPORT_INIT,QAPLET_HOST_EXPORT_INIT};e[0].name="arm";e[0].name_length=3;e[0].function=arm;e[1].name="forbidden";e[1].name_length=9;e[1].function=fail;for(int i=0;i<2;++i)e[i].kind=QAPLET_HOST_FUNCTION;qaplet_host_module m=QAPLET_HOST_MODULE_INIT;m.name="host:allocation";m.name_length=15;m.exports=e;m.export_count=2;CHECK(qaplet_register_host_module(r,&m,NULL)==QAPLET_OK);qaplet_progress p=QAPLET_PROGRESS_INIT;qaplet_code code=qaplet_run_entry(r,argv[2],strlen(argv[2]),&p,NULL);armed=0;for(unsigned i=0;i<64&&!code&&p.phase==QAPLET_PHASE_PENDING;++i)code=qaplet_pump(r,&p,NULL);qaplet_snapshot s=QAPLET_SNAPSHOT_INIT;CHECK(observed_null&&code==QAPLET_MEMORY_LIMIT&&!forbidden&&qaplet_get_snapshot(r,&s,NULL)==QAPLET_OK&&s.lifecycle==QAPLET_FAILED&&s.termination_reason==QAPLET_MEMORY_LIMIT);CHECK(qaplet_request_stop(r,NULL)==QAPLET_OK&&qaplet_get_snapshot(r,&s,NULL)==QAPLET_OK&&s.termination_reason==QAPLET_MEMORY_LIMIT);CHECK(qaplet_close(r,NULL)==QAPLET_OK&&qaplet_get_snapshot(r,&s,NULL)==QAPLET_OK&&!s.engine_current_bytes&&!forbidden);qaplet_drive_result d=QAPLET_DRIVE_RESULT_INIT;CHECK(qaplet_quiesce(r,1000,&d,NULL)==QAPLET_OK&&d.reason==QAPLET_DRIVE_QUIESCENT&&qaplet_destroy(r,NULL)==QAPLET_OK);puts("checkpoint controlled allocation first cause; observed NULL: pass");return 0;}
