/* SPDX-License-Identifier: MIT */
/* Controlled native socket boundary, separate from real-OS acceptance. */
#include "qaplet.h"
#include <sys/socket.h>
#include <errno.h>
#include <stdio.h>
#ifdef QAPLET_APP_FINISH_FAULTS
#include <unistd.h>
#include <string.h>
static int reject_close;
int __real_close(int);
int __wrap_close(int fd){
  int type;socklen_t length=sizeof(type);
  if(reject_close && !getsockopt(fd,SOL_SOCKET,SO_TYPE,&type,&length)){
    reject_close=0;__real_close(fd);errno=EIO;return -1;
  }
  return __real_close(fd);
}
/* Report uncertain native ownership even though this controlled probe actually
 * closed the socket. It deliberately cannot destroy the retained Runtime. */
int main(int argc,char **argv){
  if(argc!=2)return 2;
  qaplet_m3_config c=QAPLET_M3_CONFIG_INIT;c.stdio[0]=c.stdio[1]=c.stdio[2]=QAPLET_NODE_STDIO_IGNORE;
  qaplet_runtime *r=NULL;qaplet_progress p=QAPLET_PROGRESS_INIT;
  if(qaplet_create_m3(&c,&r,NULL))return 3;
  char message[256];qaplet_diagnostic diagnostic=QAPLET_DIAGNOSTIC_INIT;diagnostic.message=message;diagnostic.capacity=sizeof(message);
  reject_close=1;qaplet_code code=qaplet_run_entry(r,argv[1],strlen(argv[1]),&p,&diagnostic);
  while(!code && p.phase==QAPLET_PHASE_PENDING)code=qaplet_pump(r,&p,&diagnostic);
  if(code!=QAPLET_JS_EXCEPTION || !strstr(message,"ordinary application failure"))return 4;
  qaplet_m3_snapshot s=QAPLET_M3_SNAPSHOT_INIT;qaplet_m2_diagnostic d=QAPLET_M2_DIAGNOSTIC_INIT;
  if(qaplet_get_m3_snapshot(r,&s,NULL) || qaplet_get_m2_diagnostic(r,&d,NULL) ||
    s.application!=QAPLET_APP_FINISHED || s.application_reason!=QAPLET_APP_REASON_EXCEPTION || s.exit_code!=1 ||
    s.lifecycle!=QAPLET_OPEN || s.termination_reason || d.primary_reason || d.primary_error ||
    d.cleanup_reason!=QAPLET_CONTROL_FAILURE || d.cleanup_error_domain!=QAPLET_ERROR_DOMAIN_ERRNO || d.cleanup_error!=EIO || !d.native_uncertain_handles)return 5;
  qaplet_drive_result drive=QAPLET_DRIVE_RESULT_INIT;
  if(qaplet_close(r,NULL)!=QAPLET_CONTROL_FAILURE || qaplet_quiesce(r,0,&drive,NULL)!=QAPLET_CONTROL_FAILURE ||
    drive.reason==QAPLET_DRIVE_QUIESCENT || qaplet_destroy(r,NULL)!=QAPLET_BUSY)return 6;
  puts("M3 controlled application cleanup failure: original exception and core OPEN preserved; cleanup errno separate; uncertain ownership retained: pass");return 0;
}
#else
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
#endif
