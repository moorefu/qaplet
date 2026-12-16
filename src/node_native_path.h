/* SPDX-License-Identifier: MIT */
#ifndef QAPLET_NODE_NATIVE_PATH_H
#define QAPLET_NODE_NATIVE_PATH_H
#include <ctype.h>
#include <stdbool.h>
#include <string.h>
#include "libc/dce.h"
#include "libc/calls/syscall_support-nt.internal.h"

/* Cosmopolitan 5.1 may return /Users/... rather than /C/Users/... from
 * getcwd and relative realpath. Use libc's own drive selection. Neither
 * the current drive nor a Node application's env determines that prefix. */
static inline int node_implicit_drive(const char *path) {
  return IsWindows() && path[0]=='/' && path[1]!='/' &&
         !(isalpha((unsigned char)path[1]) && (!path[2] || path[2]=='/'));
}

/* Size includes the terminator and the separator for a bare /X root. */
static inline size_t node_display_size(const char *path) {
  size_t n=strlen(path);
  if(node_implicit_drive(path))return n+3;
  return n+1+(IsWindows() && n==2 && path[0]=='/' && isalpha((unsigned char)path[1]));
}

static inline void node_display_copy(char *out,const char *path) {
  if(IsWindows() && path[0]=='/' && path[1]!='/') {
    int implicit=node_implicit_drive(path);
    *out++=toupper((unsigned char)(implicit ? __getcosmosdrive() : path[1]));
    *out++=':';
    if(!implicit)path+=2;
    if(!*path)*out++='\\';
  }
  while(*path) {
    *out++=IsWindows() && *path=='/' ? '\\' : *path;
    ++path;
  }
  *out=0;
}
#endif
