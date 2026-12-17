/* SPDX-License-Identifier: MIT */
#include "qjb_mount.h"
#include <errno.h>
#include <string.h>

static const char hex[] = "0123456789ABCDEF";

int qjb_mount_open(qjb_mount *m, int fd, uint64_t serial, size_t limit) {
  if (!m || !serial || !limit) return EINVAL;
  if (m->index) return EBUSY;
  m->index = qjb_index_open(fd);
  if (!m->index) return EIO;
  m->limit = limit;
  memcpy(m->prefix, "qjb://", 6);
  static const char id_digits[] = "0123456789abcdef";
  for (int i = 0; i < 16; ++i) m->prefix[6 + i] = id_digits[(serial >> (60 - i * 4)) & 15];
  m->prefix[22] = '/';
  m->prefix[23] = 0;
  return 0;
}

void qjb_mount_close(qjb_mount *m) {
  if (!m) return;
  qjb_index_close(m->index);
  *m = (qjb_mount){0};
}

static int literal(unsigned char c) {
  return (c >= 'a' && c <= 'z') || (c >= 'A' && c <= 'Z') || (c >= '0' && c <= '9') ||
         c == '-' || c == '_' || c == '.' || c == '~' || c == '/';
}

static int app_path(const char *path, size_t n) {
  return (n == 3 && !memcmp(path, "app", 3)) ||
         (n == 10 && !memcmp(path, "app/assets", 10)) || qjb_index_app_path(path, n);
}

int qjb_mount_url(const qjb_mount *m, const char *path, size_t n, char *url) {
  if (!m || !m->index) return EBADF;
  if (!path || !url || n > QJB_MAX_PATH) return EINVAL;
  char name[QJB_MAX_PATH + 1];
  memcpy(name, path, n);
  name[n] = 0;
  if (!app_path(name, n)) return EINVAL;
  size_t at = strlen(m->prefix);
  memcpy(url, m->prefix, at);
  for (size_t i = 0; i < n; ++i) {
    unsigned char c = name[i];
    if (literal(c)) url[at++] = c;
    else {
      url[at++] = '%';
      url[at++] = hex[c >> 4];
      url[at++] = hex[c & 15];
    }
  }
  url[at] = 0;
  return 0;
}

/* Decode a nonempty path once. Only literal slashes can separate segments.
 * Return zero for invalid input, including embedded or escaped NUL. */
static size_t decode_path(const char *url, size_t len, char *name, int specifier) {
  if (!url || len > 3 * QJB_MAX_PATH) return 0;
  size_t pos = 0, n = 0;
  while (pos < len) {
    if (n == QJB_MAX_PATH) return 0;
    unsigned char c = url[pos++];
    if (c == '%') {
      if (len - pos < 2) return 0;
      const char *hi = memchr(hex, url[pos++], 16);
      const char *lo = memchr(hex, url[pos++], 16);
      if (!hi || !lo) return 0;
      c = (hi - hex) * 16 + (lo - hex);
      if (!c || literal(c)) return 0;
    } else if (!literal(c) && (!specifier || c < 32 || c > 126 || strchr("\\:*?\"<>|#", c))) return 0;
    name[n++] = c;
  }
  name[n] = 0;
  return n;
}

int qjb_mount_path(const qjb_mount *m, const char *url, size_t len, char *name) {
  if (!m || !m->index) return EBADF;
  size_t pos = strlen(m->prefix);
  if (!name || !url || len >= QJB_URL_CAPACITY || len <= pos || memcmp(url, m->prefix, pos)) return EINVAL;
  size_t n = decode_path(url + pos, len - pos, name, 0);
  return n && app_path(name, n) ? 0 : EINVAL;
}

/* Namespace lookup never falls back to a host filesystem. */
static int locate(const qjb_mount *m, const char *url, size_t n, const qjb_member **member) {
  char name[QJB_MAX_PATH + 1];
  int error = qjb_mount_path(m, url, n, name);
  if (error) return error;
  *member = qjb_index_find(m->index, name);
  if (*member) return 0;
  return qjb_index_directory(m->index, name) ? 0 : ENOENT;
}

static int resolve_parts(const qjb_mount *, char *, size_t, char *, char *);

static int relative_url(const qjb_mount *m, const char *base, size_t base_len,
                        const char *relative, size_t relative_len, int specifier, char *url) {
  const qjb_member *member;
  int error = locate(m, base, base_len, &member);
  if (error) return error;
  if (!member) return EISDIR;

  char ref[QJB_MAX_PATH + 1], path[QJB_MAX_PATH + 1];
  if (!url || !decode_path(relative, relative_len, ref, specifier) ||
      (strncmp(ref, "./", 2) && strncmp(ref, "../", 3))) return EINVAL;

  /* Every file is below app/. The root itself has no slash to pop. */
  size_t n = strrchr(member->name, '/') - member->name;
  memcpy(path, member->name, n);
  path[n] = 0;
  return resolve_parts(m, path, n, ref, url);
}

int qjb_mount_relative(const qjb_mount *m, const char *base, size_t base_len,
                       const char *relative, size_t relative_len, char *url) {
  return relative_url(m, base, base_len, relative, relative_len, 0, url);
}

/* ESM specifiers can contain raw ASCII punctuation. Always publish a
 * canonical encoded URL, keeping the strict URL reader unchanged. */
int qjb_mount_import(const qjb_mount *m, const char *base, const char *input, char *url) {
  if (!base || !input) return EINVAL;
  return relative_url(m, base, strlen(base), input, strlen(input), 1, url);
}

/* CommonJS passes a joined logical path before extension probing. */
int qjb_mount_lookup(const qjb_mount *m, const char *name, char *url) {
  if (!name || strncmp(name, "app/", 4) || strlen(name) > QJB_MAX_PATH) return EINVAL;
  char ref[QJB_MAX_PATH + 1], path[QJB_MAX_PATH + 1] = "app";
  strcpy(ref, name + 4);
  /* M3 has already recorded whether the request requires a directory. */
  size_t n = strlen(ref);
  if (n && ref[n - 1] == '/') ref[--n] = 0;
  if (!n) return qjb_mount_url(m, path, 3, url);
  return resolve_parts(m, path, 3, ref, url);
}

static int resolve_parts(const qjb_mount *m, char *path, size_t n, char *ref, char *url) {
  /* Count input segments separately from the validated app path. */
  enum { MAX_SEGMENTS = 32 };
  char *part = ref;
  for (int i = 0; i < MAX_SEGMENTS; ++i) {
    char *next = strchr(part, '/');
    if (next) *next++ = 0;
    if (!*part) return EINVAL;
    if (!strcmp(part, "..")) {
      char *slash = strrchr(path, '/');
      if (!slash) return EINVAL;
      n = slash - path;
      path[n] = 0;
    } else if (strcmp(part, ".")) {
      size_t len = strlen(part);
      if (n + 1 + len > QJB_MAX_PATH) return EINVAL;
      path[n++] = '/';
      memcpy(path + n, part, len + 1);
      n += len;
      /* Validate before a later ".." can hide an illegal component. */
      if (!app_path(path, n)) return EINVAL;
    }
    if (!next) return qjb_mount_url(m, path, n, url);
    part = next;
  }
  return EINVAL;
}

int qjb_mount_stat(const qjb_mount *m, const char *url, size_t n, qjb_info *out) {
  if (!out) return EINVAL;
  *out = (qjb_info){0};
  const qjb_member *member;
  int error = locate(m, url, n, &member);
  if (error) return error;
  out->directory = !member;
  out->length = member ? member->length : 0;
  return 0;
}

static int readable_member(const qjb_mount *m, const char *url, size_t n,
                           const qjb_member **member) {
  int error = locate(m, url, n, member);
  if (error) return error;
  if (!*member) return EISDIR;
  return (*member)->length > m->limit ? EFBIG : 0;
}

int qjb_mount_read(const qjb_mount *m, const char *url, size_t n, void *bytes, size_t capacity) {
  const qjb_member *member;
  int error = readable_member(m, url, n, &member);
  if (error) return error;
  if (member->length > capacity) return ENOBUFS;
  if (!bytes) return EINVAL;
  return qjb_index_read(m->index, member, bytes, capacity) ? EIO : 0;
}

/* Keep scanning after the last requested byte. Only a complete CRC check
 * can make the bytes in the caller's buffer usable. */
typedef struct {
  unsigned char *next;
  size_t skip, left;
} qjb_range;

static int copy_range(void *context, const unsigned char *block, size_t n) {
  qjb_range *range = context;
  if (!range->left) return 0;
  if (range->skip >= n) {
    range->skip -= n;
    return 0;
  }
  size_t take = n - range->skip;
  if (take > range->left) take = range->left;
  memcpy(range->next, block + range->skip, take);
  range->next += take;
  range->left -= take;
  range->skip = 0;
  return 0;
}

int qjb_mount_read_range(const qjb_mount *m, const char *url, size_t n,
                         uint64_t offset, void *bytes, size_t length) {
  const qjb_member *member;
  int error = readable_member(m, url, n, &member);
  if (error) return error;
  if (offset > member->length || length > member->length - offset) return ERANGE;
  if (!bytes) return EINVAL;

  unsigned char block[4096];
  qjb_range range = {bytes, (size_t)offset, length};
  if (qjb_index_stream(m->index, member, block, sizeof(block), copy_range, &range) ||
      range.left) {
    memset(bytes, 0, length);
    return EIO;
  }
  return 0;
}

int qjb_mount_write(const qjb_mount *m, const char *url, size_t n) {
  char name[QJB_MAX_PATH + 1];
  int error = qjb_mount_path(m, url, n, name);
  return error ? error : EROFS;
}
