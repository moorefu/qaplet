/* SPDX-License-Identifier: MIT */
#include "qjb_app.h"
#include "qjb_mount.h"
#include "qjb_verify.h"
#include "node_module_store.h"
#include <errno.h>
#include <fcntl.h>
#include <stdio.h>
#include <stdlib.h>
#include <strings.h>
#include <unistd.h>

enum { MAX_IMAGE = 16 << 20 };

struct qjb_app {
  qjb_mount mount;
  qaplet_module_provider provider;
  char entry[QJB_MAX_PATH + 2];
  qjb_digest *digests;
  qjb_digest **blocks;
};

static int member_url(const qjb_mount *mount, const char *path, char *url) {
  if (path[0] != '/') return EINVAL;
  return qjb_mount_url(mount, path + 1, strlen(path + 1), url);
}

static int member_stat(const void *data, const char *path, struct stat *st) {
  char url[QJB_URL_CAPACITY];
  const qjb_app *app = data;
  qjb_info info;
  if (member_url(&app->mount, path, url) || qjb_mount_stat(&app->mount, url, strlen(url), &info)) return -1;
  *st = (struct stat){.st_mode = info.directory ? S_IFDIR : S_IFREG, .st_size = info.length};
  return 0;
}

static int member_read(const void *data, const char *path, char *out, size_t size) {
  char url[QJB_URL_CAPACITY];
  const qjb_app *app = data;
  const qjb_index *index = app->mount.index;
  if (member_url(&app->mount, path, url)) return EINVAL;
  const qjb_member *member = qjb_index_find(index, path + 1);
  if (!member || size != member->length) return EIO;
  int error = qjb_mount_read(&app->mount, url, strlen(url), out, size);
  if (error) return error;
  size_t slot = member - qjb_index_at(index, 0);
  return qjb_digest_matches(&app->digests[slot], out, size) ? 0 : EIO;
}

_Static_assert(QAPLET_RESOURCE_PATH_CAPACITY >= QJB_MAX_PATH + 2, "resource path capacity");
/* Only canonical URLs issued by this mount can address resources. A trailing
 * slash is meaningful for a directory, but never turns a file into one. */
static int resource_stat(const void *data, const char *url, size_t length,
                         char *path, struct stat *status) {
  const qjb_app *app = data;
  int trailing = length && url[length-1] == '/';
  size_t n = length - trailing;
  qjb_info info;
  int error = qjb_mount_stat(&app->mount, url, n, &info);
  if (error && error != ENOENT) return error;
  path[0] = '/';
  if (qjb_mount_path(&app->mount, url, n, path + 1)) return EINVAL;
  if (error == ENOENT) {
    for (char *slash = path + 1; (slash = strchr(slash, '/')); ++slash) {
      *slash = 0;
      if (qjb_index_find(app->mount.index, path + 1)) return ENOTDIR;
      *slash = '/';
    }
    return ENOENT;
  }
  if (trailing && !info.directory) return ENOTDIR;
  *status = (struct stat){.st_mode = info.directory ? S_IFDIR | 0555 : S_IFREG | 0444,
                          .st_size = info.length, .st_nlink = 1};
  return 0;
}

/* The index is sorted by raw name. All descendants of a particular directory
 * share one contiguous prefix, even when punctuation precedes the slash. */
static int resource_each(const void *data, const char *path,
                         qaplet_resource_visitor visit, void *opaque) {
  const qjb_app *app = data;
  const qjb_index *index = app->mount.index;
  size_t n = strlen(++path);
  const char *previous = NULL;
  size_t last = 0;
  for (size_t i = 0; i < qjb_index_count(index); ++i) {
    const char *name = qjb_index_at(index, i)->name;
    if (strncmp(path, name, n) || name[n] != '/') continue;
    const char *child = name + n + 1;
    size_t length = strcspn(child, "/");
    if (previous && last == length && !memcmp(child, previous, length)) continue;
    int error = visit(opaque, child, length, child[length] == '/');
    if (error) return error;
    previous = child;
    last = length;
  }
  return 0;
}

static const void *resource_file(const void *data, const char *path) {
  const qjb_app *app = data;
  return qjb_index_find(app->mount.index, path + 1);
}

/* A worker borrows an immutable record. Verify each touched block before
 * copying any of its bytes, even for a one-byte positional read. */
static int resource_range(const void *data, const void *file, size_t pos, void *out, size_t n) {
  const qjb_app *app = data;
  const qjb_index *idx = app->mount.index;
  const qjb_member *m = file;
  if (pos > m->length || n > m->length - pos) return EINVAL;
  size_t slot = m - qjb_index_at(idx, 0);
  unsigned char block[QJB_FRAGMENT];
  while (n) {
    size_t start = pos - pos % QJB_FRAGMENT;
    size_t length = m->length - start;
    if (length > QJB_FRAGMENT) length = QJB_FRAGMENT;
    const qjb_digest *digest = app->blocks[slot] ?
        app->blocks[slot] + start / QJB_FRAGMENT : app->digests + slot;
    if (qjb_index_fragment(idx, m, start, block, length) ||
        !qjb_digest_matches(digest, block, length)) return EIO;
    size_t take = length - (pos - start);
    if (take > n) take = n;
    memcpy(out, block + (pos - start), take);
    out = (unsigned char *)out + take;
    pos += take;
    n -= take;
  }
  return 0;
}

static JSValue module_url(const void *data, JSContext *c, const char *input,
                          const char *base, qaplet_module_url_mode mode) {
  const qjb_app *app = data;
  const qjb_mount *mount = &app->mount;
  const char *scheme = app->provider.scheme;
  char url[QJB_URL_CAPACITY], path[QJB_MAX_PATH + 2] = "/";
  int error = EINVAL;
  if (mode == QAPLET_URL_FROM_PATH) error = member_url(mount, input, url);
  else if (mode == QAPLET_URL_LOOKUP_PATH && input[0] == '/')
    error = qjb_mount_lookup(mount, input + 1, url);
  else if (mode == QAPLET_URL_RESOLVE) {
    if (base && strncmp(input, scheme, strlen(scheme)))
      error = qjb_mount_import(mount, base, input, url);
    else if (strlen(input) < sizeof(url)) {
      strcpy(url, input);
      error = 0;
    }
  }
  if (error || qjb_mount_path(mount, url, strlen(url), path + 1))
    return JS_ThrowTypeError(c, "Invalid QJB module reference");
  JSValue obj = JS_NewObjectProto(c, JS_NULL);
  if (JS_IsException(obj)) return obj;
  if (JS_SetPropertyStr(c, obj, "href", JS_NewString(c, url)) < 0 ||
      JS_SetPropertyStr(c, obj, "path", JS_NewString(c, path)) < 0 ||
      JS_SetPropertyStr(c, obj, "protocol", JS_NewString(c, scheme)) < 0 ||
      JS_SetPropertyStr(c, obj, "suffix", JS_NewString(c, "")) < 0 ||
      JS_SetPropertyStr(c, obj, "invalid", JS_FALSE) < 0) {
    JS_FreeValue(c, obj);
    return JS_EXCEPTION;
  }
  return obj;
}

void qjb_app_close(qjb_app *app) {
  if (!app) return;
  qjb_mount_close(&app->mount);
  free(app->blocks);
  free(app->digests);
  free(app);
}

static qaplet_code open_mount(int fd, qjb_app *app, const char **message) {
  struct stat st;
  if (fstat(fd, &st) || !S_ISREG(st.st_mode) || st.st_size <= 0) return QAPLET_IO_ERROR;
  if (st.st_size > MAX_IMAGE) {
    *message = "QJB exceeds the 16 MiB preview limit";
    return QAPLET_RESOURCE_LIMIT;
  }
  if (qjb_mount_open(&app->mount, fd, 1, MAX_IMAGE)) {
    *message = "Invalid or unsupported QJB index";
    return QAPLET_MODULE_LOAD;
  }
  return QAPLET_OK;
}

qaplet_code qjb_app_open(const char *path, int embedded, qjb_app **out, const char **message) {
  *out = NULL;
  *message = "Cannot read QJB file";
  if (getenv("COSMOPOLITAN_INIT_ZIPOS") || getenv("COSMOPOLITAN_DISABLE_ZIPOS")) {
    *message = "QJB launch refuses ZipOS overrides";
    return QAPLET_UNSUPPORTED;
  }
  int fd = open(path, embedded ? O_RDONLY : (O_RDONLY | O_CLOEXEC | O_NONBLOCK));
  if (fd < 0) return QAPLET_IO_ERROR;
  qjb_app *app = calloc(1, sizeof(*app));
  qaplet_code code = app ? open_mount(fd, app, message) : QAPLET_MEMORY_LIMIT;
  if (!app) *message = "QJB mount allocation failed";
  if (close(fd) && !code) code = QAPLET_IO_ERROR;
  if (code) goto fail;
  *message = "Invalid or unsupported QJB package";
  code = QAPLET_MODULE_LOAD;
  size_t count = qjb_index_count(app->mount.index);
  size_t capacity = count;
  for (size_t i = 3; i < count; ++i) {
    size_t n = qjb_index_at(app->mount.index, i)->length;
    if (n > QJB_FRAGMENT) capacity += (n + QJB_FRAGMENT - 1) / QJB_FRAGMENT;
  }
  app->blocks = calloc(count, sizeof(*app->blocks));
  app->digests = calloc(capacity, sizeof(*app->digests));
  if (!app->blocks || !app->digests) {
    code = QAPLET_MEMORY_LIMIT;
    *message = "QJB digest allocation failed";
    goto fail;
  }
  qjb_digest *next = app->digests + count;
  for (size_t i = 3; i < count; ++i) {
    size_t n = qjb_index_at(app->mount.index, i)->length;
    if (n <= QJB_FRAGMENT) continue;
    app->blocks[i] = next;
    next += (n + QJB_FRAGMENT - 1) / QJB_FRAGMENT;
  }
  const qjb_member *entry = qjb_verify_blocks(app->mount.index, app->digests, count, app->blocks);
  if (!entry) goto fail;
  code = QAPLET_UNSUPPORTED;
  *message = "QJB preview requires an .mjs or .cjs entry";
  const char *ext = strrchr(entry->name, '.');
  if (!ext || (strcmp(ext, ".mjs") && strcmp(ext, ".cjs"))) goto fail;
  *message = "QJB preview does not support native addons";
  for (size_t i = 0; i < qjb_index_count(app->mount.index); ++i) {
    ext = strrchr(qjb_index_at(app->mount.index, i)->name, '.');
    if (ext && !strcasecmp(ext, ".node")) goto fail;
  }
  if (embedded) strcpy(app->mount.prefix, "qaplet://");
  app->provider = (qaplet_module_provider){
    app, embedded ? "qaplet:" : "qjb:", member_stat, member_read, module_url, resource_stat, resource_each,
    resource_file, resource_range
  };
  app->entry[0] = '/';
  strcpy(app->entry + 1, entry->name);
  *out = app;
  return QAPLET_OK;
fail:
  qjb_app_close(app);
  return code;
}

const char *qjb_app_bind(qjb_app *app, qaplet_runtime *runtime) {
  runtime->module_provider = &app->provider;
  return app->entry;
}

/* Descriptions consume the same verified index as run. Check metadata bytes
 * again before inserting the canonical JSON objects into machine output. */
int qjb_app_describe(const qjb_app *app, int inspect, int json, qjb_print emit) {
  const qjb_index *index = app->mount.index;
  size_t count = qjb_index_count(index);
  char line[QJB_MAX_PATH + 128];
  if (!inspect) {
    snprintf(line, sizeof(line), "verified '%s' (%zu members, unsigned); static checks only, application not executed\n",
             app->entry + 1, count);
    return emit(line);
  }
  if (json) {
    static const char *const keys[] = {"{\"manifest\":", ",\"buildInfo\":", ",\"resources\":"};
    for (size_t i = 0; i < 3; ++i) {
      const qjb_member *member = qjb_index_at(index, i);
      char *data = malloc((size_t)member->length + 1);
      if (!data) return -1;
      data[member->length] = 0;
      int failed = qjb_index_read(index, member, data, member->length) ||
                   !qjb_digest_matches(&app->digests[i], data, member->length) ||
                   emit(keys[i]) || emit(data);
      free(data);
      if (failed) return -1;
    }
    if (emit(",\"integrity\":\"verified\",\"signature\":\"unsigned\",\"members\":[")) return -1;
  } else {
    snprintf(line, sizeof(line), "entry '%s' (verified, unsigned)\n", app->entry + 1);
    if (emit(line)) return -1;
  }
  for (size_t i = 0; i < count; ++i) {
    const qjb_member *m = qjb_index_at(index, i);
    /* INDEX validation excludes quotes, backslashes and non-printable bytes. */
    int n = json ? snprintf(line, sizeof(line),
                            "%s{\"path\":\"%s\",\"size\":%u,\"dataOffset\":%u,\"crc32\":%u}",
                            i ? "," : "", m->name, m->length, m->offset, m->crc)
                 : snprintf(line, sizeof(line), "%9u bytes at %9u  '%s'\n", m->length, m->offset, m->name);
    if (n < 0 || (size_t)n >= sizeof(line) || emit(line)) return -1;
  }
  return json ? emit("]}\n") : 0;
}
