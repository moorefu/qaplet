/* SPDX-License-Identifier: MIT */
#define _COSMO_SOURCE 1
#include "io_internal.h"
#include "js_io.h"
#include <errno.h>
#include <fcntl.h>
#include <stdbool.h>
#include <string.h>
#include <math.h>
#include <sys/stat.h>
#include <unistd.h>
#include "libc/dce.h"
#include "libc/nt/console.h"
#include "libc/nt/ipc.h"
#include "libc/nt/runtime.h"
#include "libc/nt/nt/file.h"
#include "libc/nt/ntdll.h"
#include "libc/nt/enum/fsinformationclass.h"
#include "libc/nt/struct/fileaccessinformation.h"
#include "libc/nt/struct/filemodeinformation.h"
extern uint32_t GetFileType(int64_t);

/* Read-only native classification. No duplicate, flags, mode or offset change.
 * FILE_MODE_INFORMATION is queried on the real standard HANDLE, never inferred
 * from a private Console/pipe fixture. Unknown/query failures stay unsupported. */
void qaplet_stdio_classify(uint32_t stream,qaplet_stdio_info *info,int *fd,int64_t *handle,uint32_t *quota,int cli,int *sync_pipe) {
  *info=(qaplet_stdio_info)QAPLET_STDIO_INFO_INIT;*fd=-1;*handle=0;*quota=0;*sync_pipe=0;
  if(IsWindows()){
    *handle=GetStdHandle(-10-(int)stream);
    if(!*handle || *handle==-1){info->error_domain=QAPLET_ERROR_DOMAIN_WIN32;info->error=6;return;}
    uint32_t type=GetFileType(*handle),mode=0;
    if(!type){info->error_domain=QAPLET_ERROR_DOMAIN_WIN32;info->error=GetLastError();return;}
    if(type==2 && GetConsoleMode(*handle,&mode)){info->kind=QAPLET_STDIO_CONSOLE;return;}
    info->kind=type==1 ? QAPLET_STDIO_FILE : type==3 ? QAPLET_STDIO_PIPE : QAPLET_STDIO_OTHER;
    if(type!=1 && type!=3 && !(type==2 && stream==0))return;
    struct NtIoStatusBlock status={0};struct NtFileAccessInformation access={0};
    int32_t code=NtQueryInformationFile(*handle,&status,&access,sizeof(access),kNtFileAccessInformation);
    if(code<0){info->error_domain=QAPLET_ERROR_DOMAIN_WIN32;info->error=RtlNtStatusToDosError(code);return;}
    if(!(access.AccessFlags&(stream ? 6u : 1u))){info->error_domain=QAPLET_ERROR_DOMAIN_WIN32;info->error=5;return;}
    struct NtFileModeInformation file_mode={0};
    code=NtQueryInformationFile(*handle,&status,&file_mode,sizeof(file_mode),kNtFileModeInformation);
    if(code<0){info->error_domain=QAPLET_ERROR_DOMAIN_WIN32;info->error=RtlNtStatusToDosError(code);return;}
    int synchronous=(file_mode.Mode&0x30)!=0;
    if(type==2){
      /* A non-console character input can be an arbitrary device. Require
       * readable synchronous NUL on this handle, without consuming a byte. */
      if(!synchronous)return;
      struct {uint32_t device_type,characteristics;} device={0};
      code=NtQueryVolumeInformationFile(*handle,&status,&device,sizeof(device),kNtFileFsDeviceInformation);
      info->supported=code==0 && (uintptr_t)status.Information==sizeof(device) &&
                      device.device_type==0x15u; /* FILE_DEVICE_NULL */
    }else if(type==1)info->supported=synchronous;
    else if(!synchronous || cli){
      /* Only overlapped byte pipes use the completion backend. A write must
       * also have a known quota so one pending IRP never hides a partial chunk. */
      uint32_t flags=0;
      if(!GetNamedPipeInfo(*handle,&flags,quota,NULL,NULL)){
        /* Anonymous inherited write handles can lack FILE_READ_ATTRIBUTES.
         * Query the underlying pipe information directly for the CLI route. */
        if(synchronous){
          uint32_t pipe_local[10]={0};
          code=NtQueryInformationFile(*handle,&status,pipe_local,sizeof(pipe_local),kNtFilePipeLocalInformation);
          if(code>=0)flags=pipe_local[0] ? 4u : 0;
          else {info->error_domain=QAPLET_ERROR_DOMAIN_WIN32;info->error=RtlNtStatusToDosError(code);return;}
        }else{info->error_domain=QAPLET_ERROR_DOMAIN_WIN32;info->error=GetLastError();return;}
      }
      info->supported=!(flags&4) && (synchronous || !stream || *quota);
      *sync_pipe=info->supported && synchronous;
    }
  }else{
    *fd=(int)stream;struct stat status;
    if(fstat(*fd,&status)){info->error_domain=QAPLET_ERROR_DOMAIN_ERRNO;info->error=errno;return;}
    if(S_ISFIFO(status.st_mode)){
      info->kind=QAPLET_STDIO_PIPE;info->supported=1;
    }else if(S_ISREG(status.st_mode)){info->kind=QAPLET_STDIO_FILE;info->supported=1;}
    else if(S_ISCHR(status.st_mode) && isatty(*fd))info->kind=QAPLET_STDIO_TTY;
    else {
      info->kind=QAPLET_STDIO_OTHER;
      /* /dev/null has bounded immediate EOF/discard semantics. Do not grant
       * arbitrary character devices this mapping based only on their type. */
      struct stat null_status;
      if(S_ISCHR(status.st_mode) && !stat("/dev/null",&null_status) &&
         S_ISCHR(null_status.st_mode) && status.st_rdev==null_status.st_rdev)info->supported=1;
    }
    if(info->supported || info->kind==QAPLET_STDIO_TTY){
      int flags=fcntl(*fd,F_GETFL);
      if(flags<0 || (flags&O_ACCMODE)==(stream ? O_RDONLY : O_WRONLY)){
        info->supported=0;info->error_domain=QAPLET_ERROR_DOMAIN_ERRNO;info->error=flags<0 ? errno : EBADF;
      }else if(info->kind==QAPLET_STDIO_PIPE)info->supported=(flags&O_NONBLOCK)!=0;
    }
  }
}
qaplet_code qaplet_stdio_inspect(qaplet_runtime *r,uint32_t stream,qaplet_stdio_info *out,qaplet_diagnostic *d) {
  qaplet_code code=qaplet_check_diagnostic(d);if(code)return code;if(!code)code=qaplet_check_structure(out,sizeof(*out));
  if(!code && (stream>2 || out->reserved))code=QAPLET_INVALID_ARGUMENT;if(!code)code=qaplet_owner(r);if(code)return qaplet_report(d,code);
  if(!r->m2_enabled)return qaplet_report(d,QAPLET_UNSUPPORTED);
  if(qaplet_get_lifecycle(r)!=QAPLET_OPEN)return qaplet_report(d,QAPLET_BAD_STATE);
  qaplet_stdio_info info;int fd,sync_pipe;int64_t handle;uint32_t quota;
  qaplet_stdio_classify(stream,&info,&fd,&handle,&quota,r->node_cli_stdio,&sync_pipe);
  pthread_mutex_lock(&r->mutex);info.attached=qaplet_io_standard_locked(r,stream,NULL,NULL);pthread_mutex_unlock(&r->mutex);
  memcpy((char *)out+8,(char *)&info+8,sizeof(info)-8);return qaplet_report(d,QAPLET_OK);
}
JSValue qaplet_js_terminal_acquire(JSContext *c,const qaplet_io_endpoint *joining,int argc,JSValueConst *argv) {
  qaplet_runtime *r=JS_GetContextOpaque(c);double stream=0;qaplet_tty_options options=QAPLET_TTY_OPTIONS_INIT;qaplet_code code=QAPLET_OK;
  if(argc<1 || argc>2 || !JS_IsNumber(argv[0]) || JS_ToFloat64(c,&stream,argv[0]) || !isfinite(stream) || stream<0 || stream>2 || floor(stream)!=stream)code=QAPLET_INVALID_ARGUMENT;
  if(!code && argc==2){
    if(!JS_IsObject(argv[1]) || JS_IsArray(c,argv[1]))code=QAPLET_INVALID_ARGUMENT;
    else for(int i=0;i<2 && !code;++i){JSValue value=JS_GetPropertyStr(c,argv[1],i ? "vt" : "raw");if(JS_IsException(value))return value;
      if(!JS_IsUndefined(value)){if(!JS_IsBool(value))code=QAPLET_INVALID_ARGUMENT;else if(JS_ToBool(c,value))options.flags|=i ? QAPLET_TTY_VT : QAPLET_TTY_RAW;}JS_FreeValue(c,value);}
  }
  qaplet_io_endpoint endpoint=QAPLET_IO_ENDPOINT_INIT;qaplet_tty_status status=QAPLET_TTY_STATUS_INIT;
  if(!code){r->bridge_active=1;code=joining ? qaplet_tty_join(r,joining,(uint32_t)stream,&options,&endpoint,&status,NULL) : qaplet_tty_acquire(r,(uint32_t)stream,&options,&endpoint,&status,NULL);r->bridge_active=0;}
  if(code){JSValue error=JS_NewError(c);if(JS_IsException(error))return error;JS_DefinePropertyValueStr(c,error,"code",JS_NewInt32(c,code),JS_PROP_C_W_E);JS_DefinePropertyValueStr(c,error,"errorDomain",JS_NewUint32(c,status.error_domain),JS_PROP_C_W_E);JS_DefinePropertyValueStr(c,error,"error",JS_NewInt32(c,status.error),JS_PROP_C_W_E);return JS_Throw(c,error);}
  JSValue value=qaplet_js_io_endpoint(r,&endpoint,stream!=0);
  if(JS_IsException(value)){r->bridge_active=1;qaplet_io_close(r,&endpoint,NULL);r->bridge_active=0;}
  return value;
}
static JSValue acquire_terminal(JSContext *c,JSValueConst self,int argc,JSValueConst *argv){(void)self;return qaplet_js_terminal_acquire(c,NULL,argc,argv);}
static const char *const standard_names[]={"stdin","stdout","stderr"};

static JSValue node_isatty(JSContext *c,JSValueConst self,int argc,JSValueConst *argv) {
  (void)self;
  double stream;
  if(!argc || !JS_IsNumber(argv[0]) || JS_ToFloat64(c,&stream,argv[0]) ||
     !(stream>=0 && stream<=2) || floor(stream)!=stream)return JS_FALSE;
  qaplet_runtime *r=JS_GetContextOpaque(c);
  qaplet_stdio_info info=QAPLET_STDIO_INFO_INIT;
  pthread_mutex_lock(&r->mutex);
  int attached=qaplet_io_standard_locked(r,(uint32_t)stream,NULL,&info);
  pthread_mutex_unlock(&r->mutex);
  return JS_NewBool(c,attached && (info.kind==QAPLET_STDIO_TTY || info.kind==QAPLET_STDIO_CONSOLE));
}

static JSValue node_standard_endpoint(JSContext *c,JSValueConst self,int argc,JSValueConst *argv,int stream) {
  (void)self;(void)argc;(void)argv;
  qaplet_runtime *r=JS_GetContextOpaque(c);
  qaplet_io_endpoint token=QAPLET_IO_ENDPOINT_INIT;
  pthread_mutex_lock(&r->mutex);
  int attached=qaplet_io_standard_locked(r,stream,&token,NULL);
  pthread_mutex_unlock(&r->mutex);
  return attached ? qaplet_js_io_node_endpoint(r,&token,stream!=0) : JS_ThrowInternalError(c,"standard stream unavailable");
}

static JSValue node_standard_stream(JSContext *c,JSValueConst self,int argc,JSValueConst *argv,int stream,JSValue *data) {
  (void)self;(void)argc;(void)argv;
  JSValue previous=JS_GetPropertyUint32(c,data[1],stream);
  if(!JS_IsUndefined(previous))return previous;
  qaplet_runtime *r=JS_GetContextOpaque(c);
  JSValue endpoint=JS_NULL;
  qaplet_stdio_info info=QAPLET_STDIO_INFO_INIT;
  if(r->node.stdio[stream]==QAPLET_NODE_STDIO_ATTACH){
    pthread_mutex_lock(&r->mutex);
    int attached=qaplet_io_standard_locked(r,stream,NULL,&info);
    pthread_mutex_unlock(&r->mutex);
    if(!attached)return JS_ThrowInternalError(c,"standard stream unavailable");
    endpoint=JS_NewCFunctionMagic(c,node_standard_endpoint,"",0,JS_CFUNC_generic_magic,stream);
    if(JS_IsException(endpoint))return endpoint;
  }
  JSValue args[]={JS_NewInt32(c,stream),endpoint,JS_NewBool(c,info.kind==QAPLET_STDIO_TTY || info.kind==QAPLET_STDIO_CONSOLE)};
  JSValue value=JS_Call(c,data[0],JS_UNDEFINED,3,args);
  JS_FreeValue(c,endpoint);
  if(!JS_IsException(value) && JS_DefinePropertyValueUint32(c,data[1],stream,JS_DupValue(c,value),0)<0){JS_FreeValue(c,value);return JS_EXCEPTION;}
  return value;
}

JSValue qaplet_node_stdio_install(JSContext *c,JSValueConst self,int argc,JSValueConst *argv) {
  (void)self;(void)argc;
  qaplet_runtime *r=JS_GetContextOpaque(c);
  JSValue cache=JS_NewObjectProto(c,JS_NULL);
  if(JS_IsException(cache))return cache;
  JSValue data[]={argv[0],cache};
  int installed=1;
  for(int stream=0;stream<3 && installed;++stream){
    JSAtom name=JS_NewAtom(c,standard_names[stream]);
    if(!name){installed=0;break;}
    JSValue getter=JS_NewCFunctionData(c,node_standard_stream,0,stream,2,data);
    if(JS_IsException(getter))installed=0;
    else installed=JS_DefinePropertyGetSet(c,r->node_process_value,name,getter,JS_UNDEFINED,JS_PROP_CONFIGURABLE|JS_PROP_ENUMERABLE)>=0;
    JS_FreeAtom(c,name);
  }
  JS_FreeValue(c,cache);
  if(!installed)return JS_EXCEPTION;
  r->node_stream_stdio=JS_DupValue(c,argv[0]);
  return JS_NewCFunction(c,node_isatty,"isatty",1);
}

static int initialize_stdio(JSContext *context,JSModuleDef *module) {
  qaplet_runtime *r=JS_GetContextOpaque(context);
  static const char *kinds[]={"invalid","pipe","file","tty","console","other"};
  for(uint32_t stream=0;stream<3;++stream){
    qaplet_io_endpoint endpoint=QAPLET_IO_ENDPOINT_INIT;qaplet_stdio_info info=QAPLET_STDIO_INFO_INIT;
    r->bridge_active=1;qaplet_code code=qaplet_stdio_get(r,stream,&endpoint,&info,NULL);r->bridge_active=0;
    JSValue value;
    if(code==QAPLET_UNSUPPORTED)value=JS_NULL;
    else if(code){JS_ThrowInternalError(context,"standard stream unavailable");return -1;}
    else{
      value=qaplet_js_io_endpoint(r,&endpoint,stream!=0);
      if(!JS_IsException(value) && JS_DefinePropertyValueStr(context,value,"kind",JS_NewString(context,kinds[info.kind]),JS_PROP_ENUMERABLE)<0){JS_FreeValue(context,value);value=JS_EXCEPTION;}
    }
    if(JS_IsException(value))return -1;
    if(JS_SetModuleExport(context,module,standard_names[stream],value)<0)return -1;
  }
  return JS_SetModuleExport(context,module,"acquireTerminal",JS_NewCFunction(context,acquire_terminal,"acquireTerminal",2));
}
JSModuleDef *qaplet_stdio_load(qaplet_runtime *r) {
  JSModuleDef *module=JS_NewCModule(r->context,"qaplet:stdio",initialize_stdio);
  if(module && (JS_AddModuleExport(r->context,module,"stdin")<0 || JS_AddModuleExport(r->context,module,"stdout")<0 || JS_AddModuleExport(r->context,module,"stderr")<0 || JS_AddModuleExport(r->context,module,"acquireTerminal")<0))return NULL;
  return module;
}
