/* SPDX-License-Identifier: MIT */
#define _COSMO_SOURCE 1
#include "libc/dce.h"
#include "qjb_build.h"
#include "qjb_app.h"
#include <errno.h>
#include <fcntl.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <unistd.h>

enum { LOCAL = 30, CENTRAL = 46, END = 22 };

static void put16(unsigned char *p, uint32_t n) {
  p[0] = n;
  p[1] = n >> 8;
}

static void put32(unsigned char *p, uint32_t n) {
  put16(p, n);
  put16(p + 2, n >> 16);
}

/* Both records describe the same STORE member. Keep the original APE
 * directory verbatim, including the UTF-8 flags on ASCII host names. */
static void headers(unsigned char *local, unsigned char *central, const qjb_member *m,
                    uint32_t offset, int embedded) {
  put32(local, 0x04034b50);
  put16(local + 4, 20);
  put16(local + 6, embedded ? 0 : 0x800);
  put16(local + 12, 33);
  put32(local + 14, m->crc);
  put32(local + 18, m->length);
  put32(local + 22, m->length);
  put16(local + 26, strlen(m->name));
  put32(central, 0x02014b50);
  put16(central + 4, 0x314);
  memcpy(central + 6, local + 4, LOCAL - 4);
  put32(central + 38, embedded ? 0x81240000u : 0x81a40000u);
  put32(central + 42, offset);
}

static void footer(unsigned char *end, uint32_t count, uint32_t size, uint32_t start) {
  put32(end, 0x06054b50);
  put16(end + 8, count);
  put16(end + 10, count);
  put32(end + 12, size);
  put32(end + 16, start);
}

static int transfer(int fd, void *data, size_t n, int writing) {
  unsigned char *p = data;
  while (n) {
    ssize_t k = writing ? write(fd, p, n) : read(fd, p, n);
    if (k < 0 && errno == EINTR) continue;
    if (k <= 0) return -1;
    p += k;
    n -= k;
  }
  return 0;
}

unsigned char *qjb_snapshot(const char *path, size_t limit, size_t *length) {
  struct stat st;
  if (lstat(path, &st) || !S_ISREG(st.st_mode)) return NULL;
  int fd = open(path, O_RDONLY | O_NONBLOCK | O_CLOEXEC | O_NOFOLLOW);
  if (fd < 0) return NULL;
  unsigned char *data = NULL, extra;
  if (!fstat(fd, &st) && S_ISREG(st.st_mode) && st.st_size >= 0 && (uint64_t)st.st_size <= limit) {
    *length = st.st_size;
    data = malloc(*length ? *length : 1);
    if (data && (transfer(fd, data, *length, 0) || read(fd, &extra, 1) != 0)) {
      free(data);
      data = NULL;
    }
  }
  if (close(fd)) { free(data); return NULL; }
  return data;
}

/* Only the verified private copy is used for both the CRC and the payload.
 * The output name becomes visible in one no-replace operation. */
/* Reject link components before any realpath or directory traversal.
 * Inputs are required to stay private and stable throughout the operation. */
int qjb_plain_path(const char *path) {
  char *copy = strdup(path);
  if (!copy) return 0;
  int ok = 1;
  for (char *p = copy; *p; ++p) {
    if (*p != '/' && !(IsWindows() && *p == '\\')) continue;
    if (p == copy || (IsWindows() && p - copy == 2 && copy[1] == ':')) continue;
    char saved = *p;
    *p = 0;
    struct stat st;
    ok = !lstat(copy, &st) && S_ISDIR(st.st_mode);
    *p = saved;
    if (!ok) break;
  }
  free(copy);
  return ok;
}

static int stage(const char *output, char **path) {
  if (asprintf(path, "%s.tmp.XXXXXX", output) < 0) return -1;
  int fd = mkstemp(*path);
  if (fd < 0) { free(*path); *path = NULL; }
  return fd;
}

static const char *verify_copy(const char *path) {
  const char *message;
  qjb_app *app;
  if (qjb_app_open(path, 0, &app, &message)) return message;
  qjb_app_close(app);
  return NULL;
}

static int append_app(int fd, const qjb_template *t, unsigned char *host,
                      unsigned char *package, size_t n) {
  qjb_member m = {.length = n, .name = "qaplet/app.qjb"};
  m.crc = ~qjb_crc_update(UINT32_MAX, package, n);
  unsigned char local[LOCAL] = {0}, central[CENTRAL] = {0}, end[END] = {0};
  headers(local, central, &m, t->directory, 1);
  size_t length = strlen(m.name);
  size_t old = t->size - END - t->directory;
  footer(end, t->count + 1, old + CENTRAL + length, t->directory + LOCAL + length + n);
  return transfer(fd, host, t->directory, 1) || transfer(fd, local, LOCAL, 1) ||
         transfer(fd, m.name, length, 1) || transfer(fd, package, n, 1) ||
         transfer(fd, host + t->directory, old, 1) || transfer(fd, central, CENTRAL, 1) ||
         transfer(fd, m.name, length, 1) || transfer(fd, end, END, 1);
}

const char *qjb_write_store(int fd, qjb_input *files, size_t count) {
  size_t local_size = 0, central_size = 0;
  for (size_t i = 0; i < count; ++i) {
    const qjb_member *m = &files[i].member;
    local_size += LOCAL + strlen(m->name) + m->length;
    central_size += CENTRAL + strlen(m->name);
  }
  if (local_size + central_size + END > QJB_LIMIT) return "ERR_QJB_LIMIT: QJB exceeds 16 MiB";
  unsigned char *directory = calloc(1, central_size + END);
  if (!directory) return "ERR_QJB_LIMIT: ZIP directory allocation";
  const char *error = "ERR_QJB_IO: cannot write package";
  uint32_t pos = 0, offset = 0;
  for (size_t i = 0; i < count; ++i) {
    qjb_member *m = &files[i].member;
    m->crc = ~qjb_crc_update(UINT32_MAX, files[i].bytes, m->length);
    unsigned char local[LOCAL] = {0};
    headers(local, directory + pos, m, offset, 0);
    size_t n = strlen(m->name);
    memcpy(directory + pos + CENTRAL, m->name, n);
    if (transfer(fd, local, LOCAL, 1) || transfer(fd, m->name, n, 1) ||
        transfer(fd, files[i].bytes, m->length, 1)) goto done;
    offset += LOCAL + n + m->length;
    pos += CENTRAL + n;
  }
  footer(directory + pos, count, pos, offset);
  if (!transfer(fd, directory, pos + END, 1)) error = NULL;
done:
  free(directory);
  return error;
}

int qjb_in_cache(const char *path, const struct stat *cache) {
  /* realpath needs Cosmopolitan's /C/... form for Windows drive roots. */
  char *physical = strdup(path);
  if (!physical) return 1;
  if (IsWindows()) {
    for (char *p = physical; *p; ++p) if (*p == '\\') *p = '/';
    if (physical[0] && physical[1] == ':' && physical[2] == '/') {
      physical[1] = physical[0];
      physical[0] = '/';
    }
  }
  char *full = realpath(physical, NULL);
  free(physical);
  if (!full) return 1;
  int inside = 1;
  for (;;) {
    struct stat st;
    if (stat(full, &st) || (st.st_dev == cache->st_dev && st.st_ino == cache->st_ino)) break;
    char *slash = strrchr(full, '/');
    if (!slash || slash == full) { inside = 0; break; }
    *slash = 0;
  }
  free(full);
  return inside;
}

const char *qjb_build(const char *source, const char *output, qjb_options *opts,
                      const char *template_path, const qjb_template *t) {
  struct stat st;
  if (!qjb_plain_path(source)) return "ERR_QJB_PATH: invalid source component";
  if (lstat(source, &st)) return "ERR_QJB_IO: cannot open input";
  int directory = S_ISDIR(st.st_mode);
  if (!directory && (!t || opts->entry || opts->npm || !S_ISREG(st.st_mode))) return "ERR_QJB_PATH: expected source directory";
  size_t n = 0, size = 0;
  unsigned char *data = NULL, *host = NULL;
  char *copy = NULL, *image = NULL;
  const char *error = "Cannot stage package beside output";
  int fd = stage(output, &copy);
  if (fd < 0) goto done;
  if (opts->cache && !stat(opts->cache, &st) && qjb_in_cache(copy, &st)) {
    error = "ERR_QJB_PATH: output inside cache";
  } else if (directory) {
    error = qjb_pack_directory(fd, source, opts);
  } else {
    data = qjb_snapshot(source, QJB_LIMIT, &n);
    if (!data) error = "Expected a regular QJB up to 16 MiB";
    else if (!transfer(fd, data, n, 1)) error = NULL;
  }
  if (close(fd) && !error) error = "Cannot close package";
  if (error) goto done;
  error = verify_copy(copy);
  if (error) goto done;
  if (!t) {
    if (link(copy, output)) error = "Cannot publish QJB (use a new name on a hard-link capable filesystem)";
    goto done;
  }
  if (directory) {
    data = qjb_snapshot(copy, QJB_LIMIT, &n);
    if (!data) { error = "Cannot read staged package"; goto done; }
  }
  error = "Missing or mismatched app-host.com";
  /* The optional one-file tool supplies the very same template via ZipOS.
   * No host lookup through PATH, environment or the working directory. */
  const char *builtin = "/zip/qaplet/app-host.com";
  if (!lstat(builtin, &st)) template_path = builtin;
  host = qjb_snapshot(template_path, t->size, &size);
  if (!host || size != t->size || !qjb_digest_matches(&t->digest, host, size)) goto done;
#ifdef QAPLET_APP_MODES
  /* Only a private snapshot of the digest-bound template can be adjusted.
   * The offset comes from the trusted Ubuntu producer, never from the QJB. */
  if (opts->gui_offset) {
    size_t pos = opts->gui_offset;
    if (pos >= size || size - pos < 2 || pos + 2 > t->directory ||
        host[pos] != 3 || host[pos + 1]) goto done;
    host[pos] = 2;
  }
#endif
  error = "Cannot write application";
  fd = stage(output, &image);
  if (fd < 0) goto done;
  int failed = append_app(fd, t, host, data, n);
  if (close(fd) || failed || chmod(image, 0755)) goto done;
  error = "Cannot publish application (use a new output name on a hard-link capable filesystem)";
  if (!link(image, output)) error = NULL;
done:
  if (image) unlink(image);
  if (copy) unlink(copy);
  free(image);
  free(copy);
  free(host);
  free(data);
  return error;
}
