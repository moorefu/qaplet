/* SPDX-License-Identifier: MIT */
#include "qjb_build.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <third_party/zlib/zlib.h>

typedef struct {
  const char *path;
  size_t offset, length;
  qjb_digest hash;
} pinned_file;
typedef struct {
  const char *name, *version, *archive;
  size_t length, expanded, first, count;
  unsigned dependencies, directories;
  qjb_digest hash;
} pinned_package;
#include "qjb_npm.h"

/* Only authenticate and expand a known locked tarball. The trusted build
 * recorded its member boundaries; no runtime tar path becomes a host path. */
static const char *materialize(const pinned_package *pkg, const char *path, qjb_source *s) {
  size_t n;
  struct stat st;
  if (!qjb_plain_path(path) || lstat(path, &st) || !S_ISREG(st.st_mode) || st.st_nlink != 1)
    return "missing or non-regular single-link archive";
  unsigned char *bytes = qjb_snapshot(path, pkg->length, &n);
  if (!bytes) return "missing, oversized or unreadable offline archive";
  const char *error = "archive size or SHA-256 mismatch";
  unsigned char *tar = NULL;
  if (n != pkg->length || !qjb_digest_matches(&pkg->hash, bytes, n)) goto done;
  error = "invalid gzip input";
  tar = malloc(pkg->expanded);
  if (!tar) { error = "tar allocation failed"; goto done; }
  z_stream stream = {0};
  stream.next_in = bytes;
  stream.avail_in = n;
  stream.next_out = tar;
  stream.avail_out = pkg->expanded;
  if (inflateInit2(&stream, 15 + 16) != Z_OK) goto done;
  int result = inflate(&stream, Z_FINISH);
  if (inflateEnd(&stream) != Z_OK || result != Z_STREAM_END || stream.avail_in || stream.avail_out)
    goto done;
  for (size_t i = pkg->first; i < pkg->first + pkg->count; ++i) {
    const pinned_file *f = &files[i];
    error = "invalid tar member or file hash";
    if (f->offset > pkg->expanded || f->length > pkg->expanded - f->offset ||
        !qjb_index_app_path(f->path, strlen(f->path)) ||
        !qjb_digest_matches(&f->hash, tar + f->offset, f->length)) goto done;
    error = "package limit exceeded";
    if (s->count >= MAX_ITEMS || f->length > s->remaining) goto done;
    qjb_input *item = &s->files[s->count];
    item->bytes = malloc(f->length ? f->length : 1);
    if (!item->bytes) goto done;
    memcpy(item->bytes, tar + f->offset, f->length);
    strcpy(item->member.name, f->path);
    item->member.length = f->length;
    s->remaining -= f->length;
    ++s->count;
  }
  error = NULL;
done:
  free(tar);
  free(bytes);
  return error;
}

const char *qjb_collect(qjb_source *s, qjb_options *opts) {
  const size_t count = sizeof(packages) / sizeof(*packages);
  size_t root = 0;
  while (root < count && strcmp(packages[root].name, opts->npm)) ++root;
  if (root == count) return "ERR_QJB_DEPENDENCY: unknown package (not in the M3 input lock)";
  if (packages[root].directories > MAX_ITEMS - s->directories)
    return "ERR_QJB_LIMIT: too many source and dependency directories";
  unsigned pending = 1u << root, seen = 0;
  while (pending) {
    unsigned i = __builtin_ctz(pending);
    const pinned_package *p = &packages[i];
    char *file = NULL;
    if (i == root && opts->tgz) file = strdup(opts->tgz);
    else if (!opts->cache) {
      snprintf(opts->error, sizeof(opts->error), "ERR_QJB_DEPENDENCY: %s@%s requires --npm-cache", p->name, p->version);
      return opts->error;
    } else if (asprintf(&file, "%s/%s", opts->cache, p->archive) < 0) file = NULL;
    if (!file) return "ERR_QJB_LIMIT: path allocation";
    const char *error = materialize(p, file, s);
    free(file);
    if (error) {
      snprintf(opts->error, sizeof(opts->error), "ERR_QJB_DEPENDENCY: %s@%s (%s): %s",
               p->name, p->version, p->archive, error);
      return opts->error;
    }
    seen |= 1u << i;
    pending = (pending | p->dependencies) & ~seen;
  }
  return NULL;
}
