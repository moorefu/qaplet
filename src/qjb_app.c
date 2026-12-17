/* SPDX-License-Identifier: MIT */
#include "qjb_app.h"
#include "qjb_mount.h"
#include "qjb_verify.h"
#include "node_module_store.h"
#include <errno.h>
#include <fcntl.h>
#include <stdlib.h>
#include <strings.h>
#include <unistd.h>

enum { MAX_IMAGE = 16 << 20 };

struct qjb_app {
  qjb_mount mount;
  qaplet_module_provider provider;
  char entry[QJB_MAX_PATH + 2];
  qjb_digest *digests;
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
  app->digests = calloc(count, sizeof(*app->digests));
  if (!app->digests) {
    code = QAPLET_MEMORY_LIMIT;
    *message = "QJB digest allocation failed";
    goto fail;
  }
  const qjb_member *entry = qjb_verify_record(app->mount.index, app->digests, count);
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
    app, embedded ? "qaplet:" : "qjb:", member_stat, member_read, module_url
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
