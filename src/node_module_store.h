/* SPDX-License-Identifier: MIT */
#ifndef QAPLET_NODE_MODULE_STORE_H
#define QAPLET_NODE_MODULE_STORE_H
#include "runtime_internal.h"
#include <stdio.h>
#include <string.h>
#include <sys/stat.h>
/* Reserve Node source/canonicalization capacity without counting an OS handle.
 * A successful reservation must be completed exactly once after OS open.
 * Legacy readers retain their existing uncounted source behavior. */
qaplet_code qaplet_source_reserve(qaplet_runtime *);
void qaplet_source_open_complete(qaplet_runtime *,int opened);
/* Caller owns one actual open source; Node callers committed one native handle. */
int qaplet_source_close(qaplet_runtime *,int,FILE *);
typedef struct {int error;uint32_t windows_error;} qaplet_node_os_error;
typedef struct { const char *operation; qaplet_node_os_error cause; } qaplet_source_error;
/* A source owns an fd only on the host. Immutable providers use the same
 * path for open and read, with no native handle or filesystem fallback. */
typedef struct { int fd; uint64_t length; } qaplet_module_input;
qaplet_code qaplet_module_open(qaplet_runtime *,const char *,qaplet_module_input *,qaplet_source_error *);
void qaplet_module_discard(qaplet_runtime *,qaplet_module_input);
qaplet_source_error qaplet_module_read(qaplet_runtime *,const char *,qaplet_module_input,char *);
JSValue qaplet_node_module_os_error(qaplet_runtime *,const char *,const char *,qaplet_node_os_error);
typedef enum { QAPLET_NODE_CJS, QAPLET_NODE_ESM, QAPLET_NODE_DETECT, QAPLET_NODE_CJS_MAIN_ESM } qaplet_node_format;
typedef enum { QAPLET_NODE_IMPORT, QAPLET_NODE_REQUIRE, QAPLET_NODE_MAIN, QAPLET_NODE_SCAN_REQUIRE } qaplet_node_request;
/* Immutable accepted/absent configuration snapshots outlive CJS entries;
 * typeless_warning is separate once-per-scope delivery state.
 * Invalid JSON and OS errors do not publish a snapshot. All returned storage
 * remains private to the Runtime; later package resolution shares this owner. */
typedef struct qaplet_package_snapshot {
  struct qaplet_package_snapshot *next;
  size_t storage_size, source_length;
  const char *path, *source;
  qaplet_node_format format;
  int present;
  int typeless_warning;
  unsigned resolver_warnings;
} qaplet_package_snapshot;
const qaplet_package_snapshot *qaplet_node_package_read(qaplet_runtime *,const char *);
/* Owned native pathname (or node: identity for imports redirects). The parent
 * is an absolute native filename. Selection does not create an execution job;
 * ordinary missing targets remain retryable. Release with realpath_release. */
typedef enum {
  QAPLET_PACKAGE_FAILED, QAPLET_PACKAGE_FOUND, QAPLET_PACKAGE_MISSING, QAPLET_PACKAGE_UNHANDLED
} qaplet_package_status;
typedef struct {
  qaplet_package_status status;
  char *path;
  int legacy_search;
} qaplet_package_lookup;
qaplet_package_lookup qaplet_node_package_resolve(qaplet_runtime *,const char *,const char *,int);
qaplet_package_lookup qaplet_node_package_local(qaplet_runtime *,const char *,const char *);
qaplet_package_lookup qaplet_node_package_search(qaplet_runtime *,const char *,const char *);
int qaplet_node_package_warning(qaplet_runtime *,const char *,unsigned,const char *);
typedef enum { QAPLET_CJS_BARE, QAPLET_CJS_RELATIVE, QAPLET_CJS_ABSOLUTE } qaplet_cjs_request_kind;
qaplet_cjs_request_kind qaplet_node_cjs_request(const char *);
JSValue qaplet_node_lookup_paths(qaplet_runtime *,const char *,const char *);
qaplet_code qaplet_node_module_store_init(qaplet_runtime *);
typedef enum {
  QAPLET_URL_RESOLVE, QAPLET_URL_FROM_PATH, QAPLET_URL_CHECK_OBJECT,
  QAPLET_URL_REQUIRE_BASE, QAPLET_URL_LOOKUP_PATH,
  /* Annotate the path quota error for a proven oversized literal component. */
  QAPLET_URL_PATH_LIMIT
} qaplet_module_url_mode;
/* Bound once by the CLI before entry, borrowed until Runtime destruction.
 * Paths are canonical /app/... names, never host filesystem paths. */
enum { QAPLET_RESOURCE_PATH_CAPACITY = 514 };
typedef int (*qaplet_resource_visitor)(void *,const char *,size_t,int);
typedef struct qaplet_module_provider {
  const void *data;
  const char *scheme;
  int (*stat_path)(const void *,const char *,struct stat *);
  int (*read)(const void *,const char *,char *,size_t);
  JSValue (*url)(const void *,JSContext *,const char *,const char *,qaplet_module_url_mode);
  int (*resource_stat)(const void *,const char *,size_t,char *,struct stat *);
  int (*resource_each)(const void *,const char *,qaplet_resource_visitor,void *);
  const void *(*resource_file)(const void *, const char *);
  int (*resource_range)(const void *, const void *, size_t, void *, size_t);
} qaplet_module_provider;
static inline int qaplet_module_stat(qaplet_runtime *r,const char *path,struct stat *st) {
  const qaplet_module_provider *p=r->module_provider;
  return p?p->stat_path(p->data,path,st):stat(path,st);
}
static inline const char *qaplet_module_scheme(qaplet_runtime *r) {
  return r->module_provider?r->module_provider->scheme:"file:";
}
static inline int qaplet_module_is_url(qaplet_runtime *r,const char *name) {
  const char *scheme=qaplet_module_scheme(r);
  return !strncmp(name,scheme,strlen(scheme));
}
JSValue qaplet_node_module_url(qaplet_runtime *,const char *,const char *,qaplet_module_url_mode);
char *qaplet_node_create_require_base(qaplet_runtime *,JSValueConst,JSValue *);
int qaplet_node_url_can_parse(qaplet_runtime *,const char *);
char *qaplet_node_url_path(qaplet_runtime *,const char *);
/* Convert host spelling in place; lexical lookup normalization precedes all
 * filesystem probes and realpath, without changing the old-mode resolver. */
void qaplet_node_native_path(char *);
/* The first entry takes runtime path spelling; the second takes host input. */
char *qaplet_node_normalize_lookup(qaplet_runtime *,const char *);
char *qaplet_node_normalize_native_lookup(qaplet_runtime *,const char *);
void qaplet_node_resolver_snapshot_locked(qaplet_runtime *);
/* Native-ledger-owned physical pathname; ordinary filesystem errors are returned in
 * os_error. Resource/termination failures return a typed code with exception. */
qaplet_code qaplet_node_realpath(qaplet_runtime *,const char *,char **,int *);
void qaplet_node_realpath_release(qaplet_runtime *,char *);
void qaplet_node_package_release(qaplet_runtime *);
JSValue qaplet_node_source_string(qaplet_runtime *,const char *,size_t);
JSValue qaplet_node_json_parse(qaplet_runtime *,const char *,size_t,const char *,int esm);
JSValue qaplet_node_filename(qaplet_runtime *,const char *);
/* Canonical physical target basename; a sole leading dot is not an extension. */
const char *qaplet_node_file_extension(const char *);
int qaplet_node_deferred_extension(const char *);
/* Filename is the canonical physical target, never the request alias. */
int qaplet_node_check_esm_extension(qaplet_runtime *,const char *);
int qaplet_node_select_format(qaplet_runtime *,const char *,const char *,size_t,qaplet_node_request,qaplet_node_format *,JSValue *);
int qaplet_node_classify_require(qaplet_runtime *,const char *,qaplet_node_format *);
/* Typed selection result: preserve the pending compile exception; CJS must
 * publish its provisional cache entry before synchronous warning listeners. */
enum {QAPLET_NODE_CJS_SYNTAX_WARNING=-2};
int qaplet_node_cjs_syntax_warning(qaplet_runtime *);
/* Consumes already reserved raw source bytes on every return path. */
JSValue qaplet_node_esm_entry(qaplet_runtime *,const char *,char *,size_t,int);
JSValue qaplet_node_esm_require(qaplet_runtime *,const char *,char *,size_t);
int qaplet_node_esm_require_cached(qaplet_runtime *,const char *,JSValue *);
#endif
