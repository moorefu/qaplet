/* SPDX-License-Identifier: MIT */
#ifndef QAPLET_NODE_FILES_H
#define QAPLET_NODE_FILES_H
#include "runtime_internal.h"
qaplet_code qaplet_node_files_init(qaplet_runtime *);
void qaplet_node_files_shutdown(qaplet_runtime *);
void qaplet_node_files_issue_closes(qaplet_runtime *);
int qaplet_node_files_waiting_closes(qaplet_runtime *);
void qaplet_node_files_release(qaplet_runtime *);
JSValue qaplet_node_files_value(qaplet_runtime *,const char *);
JSModuleDef *qaplet_node_files_load(qaplet_runtime *,const char *);
#ifdef QAPLET_M4_TLS
JSValue qaplet_node_temporary_directory(JSContext *, JSValueConst, int, JSValueConst *);
qaplet_code qaplet_node_retire_directories(qaplet_runtime *);
#endif
static inline int temporary_file_reserve(qaplet_runtime *runtime) {
  pthread_mutex_lock(&runtime->mutex);
  int room = runtime->node_files_current < runtime->node_resource_limits.file_descriptors &&
             qaplet_native_handles_room_locked(runtime, 1);
  if (room) {
    ++runtime->native_reserved_handles;
    ++runtime->node_files_current;
  }
  pthread_mutex_unlock(&runtime->mutex);
  return room;
}

static inline void temporary_file_open_complete(qaplet_runtime *runtime, int opened) {
  pthread_mutex_lock(&runtime->mutex);
  --runtime->native_reserved_handles;
  if (opened) {
    ++runtime->native_handles;
    if (runtime->native_handles > runtime->native_handles_peak) runtime->native_handles_peak = runtime->native_handles;
    if (runtime->node_files_current > runtime->node_files_peak) runtime->node_files_peak = runtime->node_files_current;
  } else --runtime->node_files_current;
  pthread_mutex_unlock(&runtime->mutex);
}

static inline void temporary_file_close_complete(qaplet_runtime *runtime, int error, uint32_t domain) {
  pthread_mutex_lock(&runtime->mutex);
  --runtime->native_handles;
  if (error) {
    ++runtime->native_uncertain_handles;
    if (!runtime->cleanup_reason) {
      runtime->cleanup_reason = QAPLET_IO_ERROR;
      runtime->cleanup_error = error;
      runtime->process_cleanup_error_domain = domain;
    }
  } else --runtime->node_files_current;
  pthread_mutex_unlock(&runtime->mutex);
}
#endif
