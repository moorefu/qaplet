/* SPDX-License-Identifier: MIT */
#include "qjb_build.h"
#include <dirent.h>
#include <errno.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <strings.h>
#include <sys/stat.h>

static int by_path(const void *a, const void *b) {
  return strcmp(((const qjb_input *)a)->member.name, ((const qjb_input *)b)->member.name);
}

/* The app is an offline directory, with its dependency closure already in
 * node_modules. Do not resolve from parents, download or run install hooks. */
static const char *scan(qjb_source *s, const char *folder, const char *prefix) {
  if (strcmp(prefix, "app") && ++s->directories > MAX_ITEMS) return "ERR_QJB_LIMIT: too many directories";
  DIR *dir = opendir(folder);
  if (!dir) return "ERR_QJB_IO: cannot open source directory";
  const char *error = NULL;
  while (!error) {
    errno = 0;
    struct dirent *e = readdir(dir);
    if (!e) {
      if (errno) error = "ERR_QJB_IO: cannot list source";
      break;
    }
    if (s->locked && !strcasecmp(e->d_name, "node_modules")) {
      error = "ERR_QJB_PATH: use a clean source with --npm";
      break;
    }
    if (!strcmp(e->d_name, ".") || !strcmp(e->d_name, "..")) continue;
    char name[QJB_MAX_PATH + 1];
    int length = snprintf(name, sizeof(name), "%s/%s", prefix, e->d_name);
    if (length < 0 || (size_t)length >= sizeof(name) || !strcasecmp(e->d_name, ".git") ||
        !strcasecmp(e->d_name, ".qaplet") ||
        (strcmp(name, "app/assets") && !qjb_index_app_path(name, length))) {
      error = "ERR_QJB_PATH: unsupported member or control directory";
      break;
    }
    char *path;
    if (asprintf(&path, "%s/%s", folder, e->d_name) < 0) {
      error = "ERR_QJB_LIMIT: path allocation";
      break;
    }
    struct stat st;
    if (lstat(path, &st)) error = "ERR_QJB_IO: cannot stat source";
    else if (s->locked && ((st.st_dev == s->cache_dev && st.st_ino == s->cache_ino) ||
             (s->archive.st_mode && st.st_dev == s->archive.st_dev && st.st_ino == s->archive.st_ino)))
      error = "ERR_QJB_PATH: cache inside source";
    else if (S_ISDIR(st.st_mode)) error = scan(s, path, name);
    else if (!S_ISREG(st.st_mode) || st.st_nlink != 1 || !strcmp(name, "app/assets"))
      error = "ERR_QJB_PATH: expected a regular single-link file";
    else if (st.st_dev == s->stage.st_dev && st.st_ino == s->stage.st_ino)
      error = "ERR_QJB_PATH: output inside source";
    else if (s->count == MAX_ITEMS || (uint64_t)st.st_size > s->remaining)
      error = "ERR_QJB_LIMIT: archive capacity exceeded";
    else {
      size_t n = 0;
      unsigned char *bytes = qjb_snapshot(path, s->remaining, &n);
      if (!bytes || n != (size_t)st.st_size) {
        free(bytes);
        error = "ERR_QJB_IO: cannot snapshot source";
      } else {
        qjb_input *item = &s->files[s->count++];
        strcpy(item->member.name, name);
        item->member.length = n;
        item->bytes = bytes;
        s->remaining -= n;
      }
    }
    free(path);
  }
  if (closedir(dir) && !error) error = "ERR_QJB_IO: cannot close directory";
  return error;
}

static const char *entry_name(const qjb_source *s, const char *entry) {
  const char *only = NULL, *main = NULL;
  if (entry && !strncmp(entry, "app/", 4)) return NULL;
  int choices = 0;
  for (size_t i = 3; i < s->count; ++i) {
    const char *name = s->files[i].member.name;
    const char *file = name + 4;
    const char *ext = strrchr(file, '.');
    if (!ext || (strcmp(ext, ".cjs") && strcmp(ext, ".mjs"))) continue;
    if (!strncmp(file, "node_modules/", 13)) continue;
    if (entry) {
      if (!strcmp(file, entry)) return name;
    } else if (!strchr(file, '/')) {
      only = name;
      ++choices;
      if (!strcmp(file, "main.mjs")) return name;
      if (!strcmp(file, "main.cjs")) main = name;
    }
  }
  return main ? main : choices == 1 ? only : NULL;
}

static void meta(qjb_input *item, const char *name, unsigned char *bytes, size_t n) {
  strcpy(item->member.name, name);
  item->member.length = n;
  item->bytes = bytes;
}

static const char *encode(qjb_source *s, int fd, const char *entry) {
  const char *name = entry_name(s, entry);
  if (!name) return "ERR_QJB_MANIFEST: specify one source-relative .mjs or .cjs with --entry";
  const char *kind = !strcmp(strrchr(name, '.'), ".cjs") ? "commonjs" : "module";
  char app[QJB_MAX_PATH + 384];
  int n = qjb_format_manifest(app, sizeof(app), name, kind);
  if (n < 0 || (size_t)n >= sizeof(app)) return "ERR_QJB_MANIFEST: invalid entry";
  meta(&s->files[0], ".qaplet/app.json", (unsigned char *)app, n);
  meta(&s->files[1], ".qaplet/build-info.json", (unsigned char *)qjb_build_info, strlen(qjb_build_info));
  size_t cap = s->count * (QJB_MAX_PATH + 192) + 128;
  if (cap > s->remaining) cap = s->remaining;
  const char *limit = "ERR_QJB_LIMIT: QJB exceeds 16 MiB";
  if (cap < 128) return limit;
  char *resources = malloc(cap);
  if (!resources) return "ERR_QJB_LIMIT: resource table allocation";
  const char *error = limit;
  strcpy(resources, qjb_resources_prefix);
  size_t used = strlen(resources);
  for (size_t i = 0; i < s->count; ++i) {
    if (i == 2) continue;
    qjb_input *item = &s->files[i];
    qjb_digest hash;
    if (qjb_hash_bytes(item->bytes, item->member.length, &hash)) {
      error = "ERR_QJB_INTEGRITY: SHA-256 failure";
      goto done;
    }
    n = qjb_format_row(resources + used, cap - used, &item->member, hash.bytes, i == 0);
    if (n < 0 || (size_t)n >= cap - used) goto done;
    used += n;
  }
  if (strlen(qjb_resources_suffix) >= cap - used) goto done;
  strcpy(resources + used, qjb_resources_suffix);
  meta(&s->files[2], ".qaplet/resources.json", (unsigned char *)resources, used + strlen(qjb_resources_suffix));
  error = qjb_write_store(fd, s->files, s->count);
done:
  free(resources);
  return error;
}

const char *qjb_pack_directory(int fd, const char *path, qjb_options *opts) {
  qjb_source *s = calloc(1, sizeof(*s));
  if (!s) return "ERR_QJB_LIMIT: index allocation";
  struct stat cache;
  if (opts->tgz) lstat(opts->tgz, &s->archive);
  if (opts->cache && !stat(opts->cache, &cache)) {
    if (qjb_in_cache(path, &cache)) {
      free(s);
      return "ERR_QJB_PATH: source inside cache";
    }
    s->cache_dev = cache.st_dev;
    s->cache_ino = cache.st_ino;
  }
  s->locked = opts->npm != NULL;
  s->remaining = QJB_LIMIT;
  s->count = 3;
  const char *error = fstat(fd, &s->stage) ? "ERR_QJB_IO: cannot stat staging file" : scan(s, path, "app");
  if (!error && opts->npm) error = qjb_collect(s, opts);
  if (!error) {
    qsort(s->files + 3, s->count - 3, sizeof(qjb_input), by_path);
    error = qjb_dependencies(s, opts);
  }
  if (!error) error = encode(s, fd, opts->entry);
  for (size_t i = 3; i < s->count; ++i) free(s->files[i].bytes);
  free(s);
  return error;
}
