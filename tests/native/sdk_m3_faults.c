/* SPDX-License-Identifier: MIT */
/* Controlled native socket boundary, separate from real-OS acceptance. */
#include "qaplet.h"
#include <sys/socket.h>
#include <errno.h>
#include <stdio.h>
static int reject_socket;
int __real_socket(int,int,int);
int __wrap_socket(int domain,int type,int protocol){
  if(reject_socket){errno=EMFILE;return -1;}
  return __real_socket(domain,type,protocol);
}
int main(void){
  qaplet_m3_config c=QAPLET_M3_CONFIG_INIT;c.stdio[0]=c.stdio[1]=c.stdio[2]=QAPLET_NODE_STDIO_IGNORE;
  qaplet_runtime *r=NULL;qaplet_m2_diagnostic d=QAPLET_M2_DIAGNOSTIC_INIT;
  reject_socket=1;qaplet_code code=qaplet_create_m3_with_diagnostic(&c,&r,&d,NULL);reject_socket=0;
  if(code!=QAPLET_CONTROL_FAILURE || r || d.primary_reason!=QAPLET_CONTROL_FAILURE ||
    d.primary_error_domain!=QAPLET_ERROR_DOMAIN_ERRNO || d.primary_error!=EMFILE ||
    d.control_error!=EMFILE || d.creation_rollback!=QAPLET_ROLLBACK_COMPLETE || d.native_state!=QAPLET_NATIVE_QUIESCENT){
    fprintf(stderr,"M3 controlled socket failure code=%d domain=%u errno=%d rollback=%d native=%d\n",code,d.primary_error_domain,d.primary_error,d.creation_rollback,d.native_state);return 1;
  }
  if(qaplet_create_m3(&c,&r,NULL)!=QAPLET_OK)return 2;
  qaplet_drive_result drive=QAPLET_DRIVE_RESULT_INIT;
  if(qaplet_close(r,NULL)!=QAPLET_OK || qaplet_quiesce(r,1000,&drive,NULL)!=QAPLET_OK || drive.reason!=QAPLET_DRIVE_QUIESCENT || qaplet_destroy(r,NULL)!=QAPLET_OK)return 3;
  puts("M3 controlled socket failure: primary native errno; complete factory rollback; fresh Runtime: pass");return 0;
}
