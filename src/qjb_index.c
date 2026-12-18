/* SPDX-License-Identifier: MIT */
#include "qjb_index.h"
#include <errno.h>
#include <fcntl.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <unistd.h>

enum {
  MAX_COUNT = 8192, MAX_CONTENT = 256 << 20, MAX_FILE = 16 << 20,
  LOCAL = 30, CENTRAL = 46, END = 22, MAX_NAME = QJB_MAX_PATH,
  MAX_ARCHIVE = MAX_CONTENT + MAX_COUNT * (LOCAL + CENTRAL + 2 * MAX_NAME) + END
};

struct qjb_index {
  int fd;
  size_t count;
  qjb_member members[];
};

static uint32_t u16(const unsigned char *p) {
  return (uint32_t)p[0] | (uint32_t)p[1] << 8;
}

static uint32_t u32(const unsigned char *p) {
  return u16(p) | u16(p + 2) << 16;
}

/* Callers establish the bounds in uint64_t before reading. */
static int read_at(int fd, uint64_t pos, void *buffer, size_t n) {
  unsigned char *dst = buffer;
  while (n) {
    ssize_t got = pread(fd, dst, n, (off_t)pos);
    if (got < 0 && errno == EINTR) continue;
    if (got <= 0) return -1;
    n -= got;
    dst += got;
    pos += got;
  }
  return 0;
}

static int fold(int c) {
  return c >= 'A' && c <= 'Z' ? c + 'a' - 'A' : c;
}

static int device(const char *p, size_t n) {
  size_t len = 0;
  while (len < n && p[len] != '.') ++len;
  while (len && p[len - 1] == ' ') --len;
  if (len < 3 || len > 7) return 0;
  char key[8];
  for (size_t i = 0; i < len; ++i) key[i] = fold(p[i]);
  key[len] = 0;
  return !strcmp(key, "con") || !strcmp(key, "prn") || !strcmp(key, "aux") ||
         !strcmp(key, "nul") || !strcmp(key, "conin$") || !strcmp(key, "conout$") ||
         (len == 4 && key[3] >= '0' && key[3] <= '9' &&
          (!memcmp(key, "com", 3) || !memcmp(key, "lpt", 3)));
}

static int valid_name(const char *p, size_t length, size_t i) {
  static const char *const metadata[] = {
    ".qaplet/app.json", ".qaplet/build-info.json", ".qaplet/resources.json"
  };
  for (size_t j = 0; j < length; ++j)
    if (p[j] < 32 || p[j] > 126 || strchr("\\:*?\"<>|#%", p[j])) return 0;
  if (i < 3) return !strcmp(p, metadata[i]);
  if (strncmp(p, "app/", 4)) return 0;
  p += 4;
  for (int part = 2; part <= 32; ++part) {
    size_t n = strcspn(p, "/");
    if (!n || p[n - 1] == '.' || p[n - 1] == ' ' || device(p, n)) return 0;
    if (part == 2 && n == 6) {
      size_t j = 0;
      while (j < n && fold(p[j]) == "assets"[j]) ++j;
      if (j == n && (!p[n] || memcmp(p, "assets", n))) return 0;
    }
    if (!p[n]) return 1;
    p += n + 1;
  }
  return 0;
}

int qjb_index_app_path(const char *path, size_t length) {
  return path && length <= MAX_NAME && !path[length] && valid_name(path, length, 3);
}

/* Sort an auxiliary array by folded components. Slashes precede all valid
 * name bytes, so unrelated siblings like "a-" cannot split "a" and "a/b". */
static int component_order(const void *lhs, const void *rhs) {
  const char *a = *(const char *const *)lhs, *b = *(const char *const *)rhs;
  for (;; ++a, ++b) {
    int x = *a == '/' ? 1 : fold(*a);
    int y = *b == '/' ? 1 : fold(*b);
    if (x != y || !x) return x - y;
  }
}

static int collision(const char *a, const char *b) {
  int alias = 0;
  while (*a && *b && fold(*a) == fold(*b)) {
    if (*a != *b) alias = 1;
    if (*a == '/' && alias) return 1;
    ++a;
    ++b;
  }
  return (!*a && (!*b || *b == '/')) || (!*b && *a == '/');
}

static int unique_paths(const qjb_index *idx) {
  const char **names = malloc(idx->count * sizeof(*names));
  if (!names) return 0;
  for (size_t i = 0; i < idx->count; ++i) names[i] = idx->members[i].name;
  qsort(names, idx->count, sizeof(*names), component_order);
  int ok = 1;
  for (size_t i = 1; i < idx->count; ++i) {
    if (collision(names[i - 1], names[i])) {
      ok = 0;
      break;
    }
  }
  free(names);
  return ok;
}

static int read_directory(qjb_index *idx, uint64_t dir, uint64_t end) {
  uint64_t pos = dir, next = 0, total = 0;
  unsigned char c[CENTRAL], h[LOCAL], name[MAX_NAME];
  for (size_t i = 0; i < idx->count; ++i) {
    qjb_member *m = &idx->members[i];
    if (pos + CENTRAL > end || read_at(idx->fd, pos, c, CENTRAL)) return -1;
    size_t n = u16(c + 28);
    m->crc = u32(c + 16);
    m->length = u32(c + 24);
    if (u32(c) != 0x02014b50 || u16(c + 4) != 0x0314 || u16(c + 6) != 20 ||
        u16(c + 8) != 0x0800 || u16(c + 10) || u16(c + 12) || u16(c + 14) != 33 ||
        u32(c + 20) != m->length || !n || n > MAX_NAME || u32(c + 30) ||
        u32(c + 34) || u32(c + 38) != 0x81a40000u || u32(c + 42) != next) return -1;
    total += m->length;
    uint64_t start = next + LOCAL + n;
    if (m->length > (i ? MAX_FILE : 65536) || total > MAX_CONTENT ||
        pos + CENTRAL + n > end || start + m->length > dir) return -1;
    if (read_at(idx->fd, pos + CENTRAL, m->name, n)) return -1;
    m->name[n] = 0;
    if (!valid_name(m->name, n, i) ||
        (i && strcmp(idx->members[i - 1].name, m->name) >= 0)) return -1;
    /* version through extra-length are identical in the two wire layouts. */
    if (read_at(idx->fd, next, h, LOCAL) || u32(h) != 0x04034b50 ||
        memcmp(h + 4, c + 6, LOCAL - 4) || read_at(idx->fd, next + LOCAL, name, n) ||
        memcmp(name, m->name, n)) return -1;
    m->offset = (uint32_t)start;
    next = start + m->length;
    pos += CENTRAL + n;
  }
  return pos == end && next == dir && unique_paths(idx) ? 0 : -1;
}

qjb_index *qjb_index_open(int fd) {
  struct stat st;
  unsigned char e[END];
  if (fstat(fd, &st) || !S_ISREG(st.st_mode) || st.st_size < END ||
      st.st_size > MAX_ARCHIVE) return NULL;
  uint64_t end = st.st_size - END;
  if (read_at(fd, end, e, END)) return NULL;
  size_t count = u16(e + 10);
  uint64_t dir = u32(e + 16);
  if (u32(e) != 0x06054b50 || u32(e + 4) || u16(e + 8) != count ||
      count < 4 || count > MAX_COUNT || u16(e + 20) || dir + u32(e + 12) != end ||
      dir < count * (LOCAL + 1) || end - dir < count * (CENTRAL + 1)) return NULL;
  qjb_index *idx = calloc(1, sizeof(*idx) + count * sizeof(qjb_member));
  if (!idx) return NULL;
  idx->fd = fcntl(fd, F_DUPFD_CLOEXEC, 0);
  idx->count = count;
  if (idx->fd < 0 || read_directory(idx, dir, end)) {
    qjb_index_close(idx);
    return NULL;
  }
  return idx;
}

void qjb_index_close(qjb_index *idx) {
  if (!idx) return;
  if (idx->fd >= 0) close(idx->fd);
  free(idx);
}

size_t qjb_index_count(const qjb_index *idx) {
  return idx->count;
}

const qjb_member *qjb_index_at(const qjb_index *idx, size_t i) {
  return i < idx->count ? &idx->members[i] : NULL;
}

const qjb_member *qjb_index_find(const qjb_index *idx, const char *name) {
  size_t lo = 0, hi = idx->count;
  while (lo < hi) {
    size_t mid = lo + (hi - lo) / 2;
    int order = strcmp(name, idx->members[mid].name);
    if (!order) return &idx->members[mid];
    if (order < 0) hi = mid;
    else lo = mid + 1;
  }
  return NULL;
}

/* Locate either the exact member or the first child under its component
 * boundary. Binary search for "x/" separately: "x-" can precede "x/y". */
int qjb_index_directory(const qjb_index *idx, const char *path) {
  size_t length = strlen(path);
  if (!length || length > MAX_NAME) return 0;
  char name[MAX_NAME + 2];
  memcpy(name, path, length);
  size_t size = length;
  name[size++] = '/';
  name[size] = 0;
  size_t low = 0, high = qjb_index_count(idx);
  while (low < high) {
    size_t mid = low + (high - low) / 2;
    const qjb_member *item = qjb_index_at(idx, mid);
    int order = strncmp(item->name, name, size);
    if (!order) return 1;
    if (order < 0) low = mid + 1;
    else high = mid;
  }
  return 0;
}

uint32_t qjb_crc_update(uint32_t crc, const unsigned char *p, size_t n) {
  /* ZIP CRC-32, reflected polynomial 0xedb88320. Each entry advances
   * its four-bit index by four reflected shifts. No runtime setup. */
  static const uint32_t step[16] = {
    0x00000000u, 0x1db71064u, 0x3b6e20c8u, 0x26d930acu,
    0x76dc4190u, 0x6b6b51f4u, 0x4db26158u, 0x5005713cu,
    0xedb88320u, 0xf00f9344u, 0xd6d6a3e8u, 0xcb61b38cu,
    0x9b64c2b0u, 0x86d3d2d4u, 0xa00ae278u, 0xbdbdf21cu,
  };
  while (n--) {
    crc ^= *p++;
    crc = (crc >> 4) ^ step[crc & 15];
    crc = (crc >> 4) ^ step[crc & 15];
  }
  return crc;
}

int qjb_index_stream(const qjb_index *idx, const qjb_member *m, void *buffer, size_t capacity,
                     qjb_chunk_fn consume, void *context) {
  if (!idx || !m || !buffer) return -1;
  uintptr_t delta = (uintptr_t)m - (uintptr_t)idx->members;
  if (delta % sizeof(*m) || delta / sizeof(*m) >= idx->count) return -1;
  if (consume ? !capacity : capacity < m->length) return -1;

  uint32_t crc = UINT32_MAX;
  for (size_t pos = 0; pos < m->length;) {
    size_t n = m->length - pos;
    if (n > capacity) n = capacity;
    if (read_at(idx->fd, m->offset + pos, buffer, n)) goto fail;
    crc = qjb_crc_update(crc, buffer, n);
    if (consume && consume(context, buffer, n)) goto fail;
    pos += n;
  }
  if (~crc == m->crc) return 0;
fail:
  memset(buffer, 0, m->length < capacity ? m->length : capacity);
  return -1;
}

int qjb_index_fragment(const qjb_index *idx, const qjb_member *m, size_t pos,
                       void *dst, size_t length) {
  if (!idx || !m || !dst) return -1;
  uintptr_t delta = (uintptr_t)m - (uintptr_t)idx->members;
  if (delta % sizeof(*m) || delta / sizeof(*m) >= idx->count ||
      pos > m->length || length > m->length - pos) return -1;
  return read_at(idx->fd, m->offset + pos, dst, length);
}

int qjb_index_read(const qjb_index *idx, const qjb_member *m, void *dst, size_t capacity) {
  return qjb_index_stream(idx, m, dst, capacity, NULL, NULL);
}
