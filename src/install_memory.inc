/* SPDX-License-Identifier: MIT */
#include <errno.h>
#include <setjmp.h>
#include <stddef.h>
#include <stdint.h>
#include <string.h>
#include <third_party/zlib/zlib.h>

/* Only the private libarchive objects reference qaplet_archive_*. The reader
 * owns no external handles: its input, decoder and output belong to the walk.
 * Keep the list independent of parser state so even a partial parse can die. */
typedef struct install_block {
  struct install_block *prev, *next;
  void *base;
  size_t charge;
} install_block;

enum {
  INSTALL_MEMORY_LIMIT = 16 << 20,
  INSTALL_ALIGNMENT = _Alignof(max_align_t),
  INSTALL_OVERHEAD = sizeof(install_block) + INSTALL_ALIGNMENT - 1
};

static _Thread_local struct {
  JSRuntime *engine;
  install_block *head;
  size_t used;
  int failed, guarded;
  jmp_buf recovery;
} install_memory;

static int install_memory_enter(qaplet_runtime *r) {
  if (install_memory.engine || !r->engine) return -1;
  install_memory.engine = r->engine;
  return 0;
}

static void *install_memory_failure(void) {
  if (install_memory.engine) install_memory.failed = 1;
  errno = ENOMEM;
  if (install_memory.guarded) longjmp(install_memory.recovery, 1);
  return NULL;
}

void qaplet_archive_free(void *ptr) {
  if (!ptr) return;
  install_block *block = (install_block *)ptr - 1;
  if (block->prev) block->prev->next = block->next;
  else install_memory.head = block->next;
  if (block->next) block->next->prev = block->prev;
  install_memory.used -= block->charge;
  js_free_rt(install_memory.engine, block->base);
}

static int install_memory_leave(void) {
  int failed = install_memory.failed || install_memory.head || !install_memory.engine;
  while (install_memory.head) qaplet_archive_free(install_memory.head + 1);
  install_memory.engine = NULL;
  install_memory.failed = 0;
  return failed ? -1 : 0;
}

/* QuickJS arenas guarantee only 8-byte alignment. Keep the original engine
 * pointer and charge all padding. A shrink may retain its backing allocation,
 * so keep its full charge until free. */
void *qaplet_archive_realloc(void *ptr, size_t size) {
  if (!install_memory.engine || install_memory.failed) return NULL;
  if (ptr && !size) {
    qaplet_archive_free(ptr);
    return NULL;
  }
  install_block *old = ptr ? (install_block *)ptr - 1 : NULL;
  size_t previous = old ? old->charge : 0;
  if (old && size <= previous - INSTALL_OVERHEAD) return ptr;
  size_t retained = install_memory.used - previous;
  if (size > INSTALL_MEMORY_LIMIT - INSTALL_OVERHEAD ||
      retained > INSTALL_MEMORY_LIMIT - INSTALL_OVERHEAD - size)
    return install_memory_failure();

  size_t charge = INSTALL_OVERHEAD + size;
  size_t offset = old ? (char *)old - (char *)old->base : 0;
  void *base = old ? js_realloc_rt(install_memory.engine, old->base, charge)
                   : js_malloc_rt(install_memory.engine, charge);
  if (!base) return install_memory_failure();
  uintptr_t start = (uintptr_t)base + sizeof(install_block);
  install_block *block = (install_block *)((start + INSTALL_ALIGNMENT - 1) &
                                          ~(uintptr_t)(INSTALL_ALIGNMENT - 1)) - 1;
  if (previous) {
    memmove(block, (char *)base + offset, sizeof(*block) + previous - INSTALL_OVERHEAD);
  } else {
    block->prev = NULL;
    block->next = install_memory.head;
  }
  block->base = base;
  block->charge = charge;
  if (block->prev) block->prev->next = block;
  else install_memory.head = block;
  if (block->next) block->next->prev = block;
  install_memory.used = retained + charge;
  return block + 1;
}

void *qaplet_archive_malloc(size_t size) {
  return qaplet_archive_realloc(NULL, size ? size : 1);
}

void *qaplet_archive_calloc(size_t n, size_t size) {
  if (size && n > SIZE_MAX / size) return install_memory_failure();
  void *p = qaplet_archive_malloc(n * size);
  return p ? memset(p, 0, n * size) : NULL;
}

char *qaplet_archive_strdup(const char *s) {
  size_t n = strlen(s) + 1;
  char *p = qaplet_archive_malloc(n);
  return p ? memcpy(p, s, n) : NULL;
}

static void *install_zalloc(void *opaque, unsigned count, unsigned size) {
  return qaplet_archive_calloc(count, size);
}

static void install_zfree(void *opaque, void *ptr) {
  qaplet_archive_free(ptr);
}

static void install_zallocator(z_streamp stream) {
  stream->opaque = NULL;
  stream->zalloc = install_zalloc;
  stream->zfree = install_zfree;
}

int qaplet_archive_inflateInit2(z_streamp stream, int window) {
  install_zallocator(stream);
  return inflateInit2(stream, window);
}

int qaplet_archive_deflateInit2(z_streamp stream, int level, int method,
                                int window, int memory, int strategy) {
  install_zallocator(stream);
  return deflateInit2(stream, level, method, window, memory, strategy);
}

/* Some libarchive string and entry helpers call __archive_errx (exit) on
 * OOM. Stop at the allocating reader call instead. Never jump over JS, file
 * cleanup or a live engine allocation call. Once interrupted, do not enter
 * the partial parser again, even to close it. leave() releases every block. */
#define INSTALL_READER(type, name, params, args, failure)              \
  static type install_##name params {                                  \
    if (!install_memory.engine || install_memory.failed) return failure; \
    if (setjmp(install_memory.recovery)) {                              \
      install_memory.guarded = 0;                                      \
      return failure;                                                  \
    }                                                                  \
    install_memory.guarded = 1;                                        \
    type result = name args;                                           \
    install_memory.guarded = 0;                                        \
    return result;                                                     \
  }

INSTALL_READER(struct archive *, archive_read_new, (void), (), NULL)
INSTALL_READER(int, archive_read_support_format_tar, (struct archive *a), (a), ARCHIVE_FATAL)
INSTALL_READER(int, archive_read_support_format_zip_streamable,
               (struct archive *a), (a), ARCHIVE_FATAL)
INSTALL_READER(int, archive_read_open,
               (struct archive *a, void *data, archive_open_callback *open_cb,
                archive_read_callback *read_cb, archive_close_callback *close_cb),
               (a, data, open_cb, read_cb, close_cb), ARCHIVE_FATAL)
INSTALL_READER(int, archive_read_next_header, (struct archive *a, struct archive_entry **e),
               (a, e), ARCHIVE_FATAL)
INSTALL_READER(const char *, archive_entry_pathname, (struct archive_entry *e), (e), NULL)
INSTALL_READER(const char *, archive_entry_symlink, (struct archive_entry *e), (e), NULL)
/* A non-NULL hardlink forces rejection before the visitor or file creation. */
INSTALL_READER(const char *, archive_entry_hardlink, (struct archive_entry *e), (e), "")
INSTALL_READER(la_ssize_t, archive_read_data, (struct archive *a, void *p, size_t n),
               (a, p, n), ARCHIVE_FATAL)
INSTALL_READER(int, archive_read_free, (struct archive *a), (a), ARCHIVE_FATAL)
#undef INSTALL_READER

#define archive_read_new install_archive_read_new
#define archive_read_support_format_tar install_archive_read_support_format_tar
#define archive_read_support_format_zip_streamable install_archive_read_support_format_zip_streamable
#define archive_read_open install_archive_read_open
#define archive_read_next_header install_archive_read_next_header
#define archive_entry_pathname install_archive_entry_pathname
#define archive_entry_symlink install_archive_entry_symlink
#define archive_entry_hardlink install_archive_entry_hardlink
#define archive_read_data install_archive_read_data
#define archive_read_free install_archive_read_free
